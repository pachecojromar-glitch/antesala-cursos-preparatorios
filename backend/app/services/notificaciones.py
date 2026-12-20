"""Correos y alertas automáticas.

Funciona en dos pasos:
 1. encolar(): guarda el correo en la tabla notificaciones, en la misma transacción que la acción.
 2. enviar_pendientes(): lo envía después. Si el servidor de correo falla, se reintenta.
"""
import logging
import smtplib
import threading
from datetime import date, timedelta
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config
from ..database import SessionLocal
from ..fechas import ahora
from ..fechas import hoy as fecha_hoy
from ..models import Inscripcion, Notificacion, Usuario
from ..permisos import consulta_inscripciones
from .auditoria import registrar
from .avance import SIN_ENTREGAR, detalle_actividades, resumir
from .parametros import leer_parametros

log = logging.getLogger("notificaciones")
MAX_INTENTOS = 5
RIESGO_TEXTO = {None: "sin clasificar", "ALTO": "alto", "MEDIO": "medio", "BAJO": "bajo", "NO_APLICA": "no aplica"}
_turno = threading.Lock()       # evita que dos hilos envíen el mismo correo a la vez
_sistema = Usuario(rol="ADMINISTRADOR")  # alcance total para las tareas automáticas


def encolar(db: Session, usuario: Usuario, tipo: str, clave: str, asunto: str, mensaje: str,
            inscripcion_id: int | None = None) -> bool:
    """Guarda la notificación. Devuelve False si ya existía una con la misma clave."""
    if db.scalar(select(Notificacion.id).where(Notificacion.clave == clave)):
        return False
    cuerpo = (f"Hola, {usuario.nombres}:\n\n{mensaje}\n\n"
              f"Ingresa a la plataforma: {config.URL_APP}\n\n"
              "Antesala, cursos preparatorios de maestría.\nEste es un mensaje automático.")
    try:
        with db.begin_nested():     # si otro proceso la creó justo antes, solo se deshace esto
            db.add(Notificacion(clave=clave, tipo=tipo, usuario_id=usuario.id, asunto=asunto,
                                cuerpo=cuerpo, inscripcion_id=inscripcion_id))
    except IntegrityError:
        return False
    return True


def _enviar(n: Notificacion) -> str:
    correo = EmailMessage()
    correo["From"] = config.CORREO_REMITENTE
    correo["To"] = n.usuario.email
    correo["Subject"] = n.asunto
    correo.set_content(n.cuerpo)
    if config.MODO_CORREO != "smtp":
        (config.CARPETA_CORREOS / f"{n.id:06d}_{n.tipo}.eml").write_bytes(bytes(correo))
        return "SIMULADA"
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PUERTO, timeout=15) as smtp:
        if config.SMTP_TLS:
            smtp.starttls()
        if config.SMTP_USUARIO:
            smtp.login(config.SMTP_USUARIO, config.SMTP_CLAVE)
        smtp.send_message(correo)
    return "ENVIADA"


def enviar_pendientes() -> int:
    """Envía lo que está en cola y deja constancia en la bitácora."""
    enviados = 0
    with _turno, SessionLocal() as db:
        cola = db.scalars(select(Notificacion)
                          .where(Notificacion.estado.in_(("PENDIENTE", "ERROR")),
                                 Notificacion.intentos < MAX_INTENTOS)
                          .order_by(Notificacion.id)).all()
        for n in cola:
            n.intentos += 1
            try:
                n.estado = _enviar(n)
                n.enviada_en = ahora()
                n.error = None
                enviados += 1
                como = "Correo enviado" if n.estado == "ENVIADA" else "Correo simulado (guardado en archivo)"
                registrar(db, None, "NOTIFICACION", "notificaciones", n.id,
                          f"{como} a {n.usuario.email}: {n.asunto}", n.inscripcion_id)
            except (OSError, smtplib.SMTPException) as e:
                n.estado = "ERROR"
                n.error = str(e)[:500]
                log.warning("No se pudo enviar la notificación %s: %s", n.id, e)
            db.commit()
    return enviados


def umbral_de_alerta(dias: int, umbrales: list[int]) -> int | None:
    """Aviso que corresponde a los días que faltan: con 4 días toca el aviso de 5."""
    if dias < 0:
        return None
    return min((u for u in umbrales if u >= dias), default=None)


def generar_alertas(db: Session, hoy: date | None = None) -> int:
    """Crea las alertas de vencimiento que correspondan al día de hoy.

    Regla contra duplicados: la clave incluye inscripción, actividad, fecha límite y aviso
    (15, 10, 5, 3 o 1). Como la columna es única, ejecutar esto mil veces crea una sola alerta.
    Si el servidor estuvo apagado el día exacto, el aviso sale al volver a encender.
    """
    hoy = hoy or fecha_hoy()
    umbrales = leer_parametros(db)["ALERTA_DIAS"]
    creadas = 0
    q = consulta_inscripciones(_sistema).where(Inscripcion.estado == "EN_PROCESO")
    for insc in db.scalars(q).unique().all():
        for fila in detalle_actividades(insc, hoy):
            umbral = umbral_de_alerta(fila["dias"], umbrales)
            if fila["estado"] not in SIN_ENTREGAR or umbral is None:
                continue
            act = fila["actividad"]
            # Solo si el postulante y la actividad ya existían el día en que tocaba el aviso.
            dia_del_aviso = act.fecha_limite - timedelta(days=umbral)
            if max(insc.fecha_inscripcion.date(), act.creado_en.date()) > dia_del_aviso:
                continue
            dias = fila["dias"]
            cuando = "Hoy vence" if dias == 0 else "Mañana vence" if dias == 1 else f"En {dias} días vence"
            creadas += encolar(
                db, insc.postulante.usuario, "ALERTA_PLAZO",
                f"ALERTA:{insc.id}:{act.id}:{act.fecha_limite}:{umbral}",
                f"{cuando} «{act.nombre}»",
                f"{cuando} la actividad «{act.nombre}» del curso {fila['curso'].nombre}.\n"
                f"Fecha límite: {act.fecha_limite:%d/%m/%Y}. Todavía no tienes una entrega válida.",
                insc.id)
    db.commit()
    return creadas


def actualizar_riesgo(db: Session, insc: Inscripcion, p: dict, hoy: date | None = None) -> str:
    """Si el nivel cambió lo anota en el historial y, si subió a ALTO, avisa al tutor."""
    nivel = resumir(insc, p, hoy)
    if insc.ultimo_riesgo != nivel["riesgo"]:
        anterior = insc.ultimo_riesgo
        insc.ultimo_riesgo = nivel["riesgo"]
        registrar(db, None, "CAMBIO_RIESGO", "inscripciones", insc.id,
                  f"Riesgo: {RIESGO_TEXTO[anterior]} → {RIESGO_TEXTO[nivel['riesgo']]}. "
                  + "; ".join(nivel["motivos"]), insc.id)
        if nivel["riesgo"] == "ALTO" and insc.tutor:
            nombre = insc.postulante.usuario.nombre_completo
            encolar(db, insc.tutor, "RIESGO_ALTO", f"RIESGO:{insc.id}:{hoy or fecha_hoy()}",
                    f"{nombre} pasó a riesgo alto",
                    f"{nombre} pasó a riesgo alto.\nMotivos: {'; '.join(nivel['motivos'])}.\n"
                    "Revisa su ficha y registra un seguimiento.", insc.id)
    return nivel["riesgo"]


def tarea_diaria() -> dict:
    """La ejecuta el programador cada día y también el botón «Revisar plazos ahora»."""
    with SessionLocal() as db:
        creadas = generar_alertas(db)
        p = leer_parametros(db)
        for insc in db.scalars(consulta_inscripciones(_sistema)).unique().all():
            actualizar_riesgo(db, insc, p)
        db.commit()
    enviar_pendientes()
    return {"alertas_creadas": creadas}
