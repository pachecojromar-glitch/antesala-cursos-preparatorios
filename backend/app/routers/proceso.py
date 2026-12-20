"""Proceso de cada postulante: inscripción, evidencias, seguimientos e historial."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..fechas import ahora, hoy
from ..models import (Bitacora, Convocatoria, Evidencia, Inscripcion, Notificacion, Programa,
                      Seguimiento, Usuario)
from ..permisos import buscar_inscripcion, consulta_inscripciones
from ..schemas import AsignarTutor, CambioEstado, EstadoCaso, InscripcionNueva, Respuesta, Revision
from ..seguridad import requiere, usuario_actual
from ..services.archivos import borrar_archivo, guardar_archivo, ruta_archivo
from ..services.auditoria import registrar
from ..services.avance import cumple_requisitos, detalle_actividades, resumir
from ..services.notificaciones import actualizar_riesgo, encolar, enviar_pendientes, tarea_diaria
from ..services.parametros import leer_parametros
from ..services.presentacion import ficha_json, inscripcion_json, seguimiento_json
from .acceso import bitacora_json

router = APIRouter(prefix="/api", tags=["Postulantes y seguimiento"])
solo_postulante = requiere("POSTULANTE")
equipo = requiere("ADMINISTRADOR", "COORDINADOR", "TUTOR")
revisor = requiere("COORDINADOR", "TUTOR")

ESTADO_TEXTO = {"EN_PROCESO": "En proceso", "APROBADO": "Aprobado", "NO_APROBADO": "No aprobado",
                "RETIRADO": "Retirado"}


def exigir_en_proceso(insc: Inscripcion):
    if insc.estado != "EN_PROCESO":
        raise HTTPException(409, f"El proceso está en estado «{ESTADO_TEXTO[insc.estado]}» y no admite cambios.")


# ---------- Inscripción ----------
@router.get("/oferta")
def oferta(_: Usuario = Depends(solo_postulante), db: Session = Depends(get_db)):
    """Convocatorias abiertas a las que el postulante se puede inscribir."""
    q = (select(Convocatoria).join(Convocatoria.programa)
         .where(Programa.activo, Convocatoria.activo, Convocatoria.fecha_inicio <= hoy(),
                Convocatoria.fecha_cierre >= hoy()).order_by(Programa.nombre))
    return [{"id": c.id, "programa": c.programa.nombre, "descripcion": c.programa.descripcion,
             "convocatoria": c.nombre, "fecha_inicio": c.fecha_inicio, "fecha_cierre": c.fecha_cierre,
             "avance_minimo": c.avance_minimo, "requisitos": c.requisitos or c.programa.requisitos,
             "cursos": [x.curso.nombre for x in c.cursos]}
            for c in db.scalars(q) if c.cursos]     # sin cursos todavía no está lista


@router.post("/inscripciones", status_code=201)
def inscribirse(datos: InscripcionNueva, tareas: BackgroundTasks,
                usuario: Usuario = Depends(solo_postulante), db: Session = Depends(get_db)):
    c = db.get(Convocatoria, datos.convocatoria_id)
    if (c is None or not c.activo or not c.programa.activo or not c.cursos
            or not c.fecha_inicio <= hoy() <= c.fecha_cierre):
        raise HTTPException(409, "Esa convocatoria no está abierta.")
    previas = usuario.postulante.inscripciones
    if any(i.convocatoria_id == c.id for i in previas):
        raise HTTPException(409, "Ya te inscribiste en esta convocatoria.")
    if any(i.estado == "EN_PROCESO" for i in previas):
        raise HTTPException(409, "Ya tienes un proceso activo. Debe terminar antes de iniciar otro.")
    insc = Inscripcion(postulante=usuario.postulante, convocatoria=c)
    db.add(insc)
    db.flush()
    registrar(db, usuario, "INSCRIPCION", "inscripciones", insc.id,
              f"Se inscribió en {c.programa.nombre}, {c.nombre}", insc.id)
    encolar(db, usuario, "INSCRIPCION", f"INSCRIPCION:{insc.id}", f"Inscripción en {c.programa.nombre}",
            f"Tu inscripción en {c.programa.nombre} ({c.nombre}) quedó registrada.\n"
            f"Cursos asignados: {', '.join(x.curso.nombre for x in c.cursos)}.", insc.id)
    actualizar_riesgo(db, insc, leer_parametros(db))
    db.commit()
    tareas.add_task(enviar_pendientes)
    return {"id": insc.id}


@router.get("/inscripciones")
def listar(programa_id: int | None = None, usuario: Usuario = Depends(usuario_actual),
           db: Session = Depends(get_db)):
    p = leer_parametros(db)
    q = consulta_inscripciones(usuario)
    if programa_id:
        q = q.where(Programa.id == programa_id)
    return [inscripcion_json(i, resumir(i, p)) for i in db.scalars(q).unique()]


@router.get("/inscripciones/{inscripcion_id}")
def ver_ficha(inscripcion_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    return ficha_json(insc, resumir(insc, leer_parametros(db)), interno=usuario.rol != "POSTULANTE")


@router.put("/inscripciones/{inscripcion_id}/tutor")
def asignar_tutor(inscripcion_id: int, datos: AsignarTutor,
                  usuario: Usuario = Depends(requiere("COORDINADOR")), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    tutor = db.get(Usuario, datos.tutor_id) if datos.tutor_id else None
    if datos.tutor_id and (tutor is None or tutor.rol != "TUTOR" or not tutor.activo):
        raise HTTPException(422, "Elige un tutor activo.")
    antes = insc.tutor.nombre_completo if insc.tutor else "sin tutor"
    insc.tutor = tutor
    registrar(db, usuario, "TUTOR_ASIGNADO", "inscripciones", insc.id,
              f"Tutor: {antes} → {tutor.nombre_completo if tutor else 'sin tutor'}", insc.id)
    db.commit()
    return {"tutor": tutor.nombre_completo if tutor else None}


@router.put("/inscripciones/{inscripcion_id}/estado")
def cambiar_estado(inscripcion_id: int, datos: CambioEstado,
                   usuario: Usuario = Depends(requiere("COORDINADOR")), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    if insc.estado == datos.estado:
        raise HTTPException(409, "El postulante ya tiene ese estado.")
    p = leer_parametros(db)
    if datos.estado == "APROBADO" and not cumple_requisitos(insc, resumir(insc, p)["cursos"]):
        raise HTTPException(409, "Todavía no cumple los requisitos de aprobación de sus cursos.")
    if datos.estado == "EN_PROCESO" and any(i.estado == "EN_PROCESO" for i in insc.postulante.inscripciones):
        raise HTTPException(409, "El postulante ya tiene otro proceso activo.")
    antes = insc.estado
    insc.estado = datos.estado
    registrar(db, usuario, "CAMBIO_ESTADO", "inscripciones", insc.id,
              f"Estado: {ESTADO_TEXTO[antes]} → {ESTADO_TEXTO[datos.estado]}. Motivo: {datos.motivo}", insc.id)
    actualizar_riesgo(db, insc, p)
    db.commit()
    return {"estado": insc.estado}


@router.get("/inscripciones/{inscripcion_id}/historial")
def historial(inscripcion_id: int, usuario: Usuario = Depends(equipo), db: Session = Depends(get_db)):
    """Línea de tiempo del postulante, de lo más reciente a lo más antiguo."""
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    # El registro y los cambios de perfil son del postulante, no de una inscripción concreta.
    personales = and_(Bitacora.usuario_id == insc.postulante.usuario_id, Bitacora.inscripcion_id.is_(None),
                      Bitacora.accion.in_(("REGISTRO", "PERFIL_ACTUALIZADO")))
    filas = db.scalars(select(Bitacora).where(or_(Bitacora.inscripcion_id == insc.id, personales))
                       .order_by(Bitacora.fecha_hora.desc(), Bitacora.id.desc()))
    return [bitacora_json(b) for b in filas]


# ---------- Evidencias ----------
@router.post("/inscripciones/{inscripcion_id}/actividades/{actividad_id}/evidencias", status_code=201)
def cargar_evidencia(inscripcion_id: int, actividad_id: int, tareas: BackgroundTasks,
                     archivo: Annotated[UploadFile, File()],
                     comentario: Annotated[str, Form(max_length=1000)] = "",
                     usuario: Usuario = Depends(solo_postulante), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    exigir_en_proceso(insc)
    fila = next((f for f in detalle_actividades(insc) if f["actividad"].id == actividad_id), None)
    if fila is None:
        raise HTTPException(404, "Esa actividad no pertenece a tus cursos.")
    if fila["estado"] in ("APROBADA", "EN_REVISION"):
        raise HTTPException(409, "Esta actividad ya tiene una entrega aprobada o en revisión.")

    guardado = guardar_archivo(archivo)
    try:
        ev = Evidencia(inscripcion=insc, actividad=fila["actividad"], version=len(fila["evidencias"]) + 1,
                       archivo_nombre=guardado["nombre"], archivo_guardado=guardado["guardado"],
                       archivo_tamano=guardado["tamano"], archivo_sha256=guardado["sha256"],
                       comentario=comentario.strip() or None, fecha_carga=ahora(), estado="PENDIENTE")
        db.add(ev)
        db.flush()
        nombre, tarde = fila["actividad"].nombre, fila["dias"] < 0
        registrar(db, usuario, "EVIDENCIA_CARGADA", "evidencias", ev.id,
                  f"Entregó {ev.archivo_nombre} en «{nombre}» (versión {ev.version}"
                  f"{', fuera de plazo' if tarde else ''})", insc.id)
        encolar(db, usuario, "EVIDENCIA_CARGADA", f"CARGA:{ev.id}:POSTULANTE", f"Recibimos tu entrega de «{nombre}»",
                f"Recibimos el archivo {ev.archivo_nombre} para «{nombre}». Está en revisión.", insc.id)
        if insc.tutor:
            encolar(db, insc.tutor, "EVIDENCIA_CARGADA", f"CARGA:{ev.id}:TUTOR",
                    f"{usuario.nombre_completo} entregó «{nombre}»",
                    f"{usuario.nombre_completo} entregó «{nombre}». Espera tu revisión.", insc.id)
        actualizar_riesgo(db, insc, leer_parametros(db))
        db.commit()
    except Exception:
        db.rollback()
        borrar_archivo(guardado["guardado"])
        raise
    tareas.add_task(enviar_pendientes)
    return {"id": ev.id, "version": ev.version}


def buscar_evidencia(db: Session, usuario: Usuario, evidencia_id: int) -> tuple[Evidencia, Inscripcion]:
    ev = db.get(Evidencia, evidencia_id)
    if ev is None:
        raise HTTPException(404, "No se encontró la evidencia.")
    return ev, buscar_inscripcion(db, usuario, ev.inscripcion_id)


@router.get("/evidencias")
def por_revisar(usuario: Usuario = Depends(revisor), db: Session = Depends(get_db)):
    """Bandeja: evidencias que esperan revisión, de la más antigua a la más nueva."""
    filas = []
    for insc in db.scalars(consulta_inscripciones(usuario)).unique():
        for ev in insc.evidencias:
            if ev.estado == "PENDIENTE" and insc.estado == "EN_PROCESO":
                filas.append({"id": ev.id, "inscripcion_id": insc.id,
                              "postulante": insc.postulante.usuario.nombre_completo,
                              "programa": insc.convocatoria.programa.nombre,
                              "actividad": ev.actividad.nombre, "curso": ev.actividad.curso.nombre,
                              "fecha_limite": ev.actividad.fecha_limite, "archivo": ev.archivo_nombre,
                              "comentario": ev.comentario, "version": ev.version,
                              "fecha_carga": ev.fecha_carga, "tutor": insc.tutor.nombre_completo if insc.tutor else None})
    return sorted(filas, key=lambda f: f["fecha_carga"])


@router.put("/evidencias/{evidencia_id}/revision")
def revisar(evidencia_id: int, datos: Revision, tareas: BackgroundTasks,
            usuario: Usuario = Depends(revisor), db: Session = Depends(get_db)):
    ev, insc = buscar_evidencia(db, usuario, evidencia_id)
    exigir_en_proceso(insc)
    if ev.estado != "PENDIENTE":
        raise HTTPException(409, "Esta evidencia ya fue revisada.")
    ev.estado, ev.observaciones = datos.estado, datos.observaciones or None
    ev.revisor, ev.fecha_revision = usuario, ahora()
    aprobada = datos.estado == "APROBADA"
    nombre, dueno = ev.actividad.nombre, insc.postulante.usuario
    registrar(db, usuario, f"EVIDENCIA_{datos.estado}", "evidencias", ev.id,
              f"{'Aprobó' if aprobada else 'Rechazó'} «{nombre}»"
              + (f". Observaciones: {datos.observaciones}" if datos.observaciones else ""), insc.id)
    encolar(db, dueno, f"EVIDENCIA_{datos.estado}", f"REVISION:{ev.id}",
            f"{'Aprobamos' if aprobada else 'Debes corregir'} tu entrega de «{nombre}»",
            (f"Tu entrega de «{nombre}» fue aprobada." if aprobada else
             f"Tu entrega de «{nombre}» fue rechazada. Corrígela y vuelve a cargarla.")
            + (f"\nObservaciones: {datos.observaciones}" if datos.observaciones else ""), insc.id)

    p = leer_parametros(db)
    if aprobada and cumple_requisitos(insc, resumir(insc, p)["cursos"]):
        insc.estado = "APROBADO"
        registrar(db, None, "CAMBIO_ESTADO", "inscripciones", insc.id,
                  "Estado: En proceso → Aprobado. Motivo: cumplió los requisitos de todos sus cursos", insc.id)
        encolar(db, dueno, "PROCESO_APROBADO", f"APROBADO:{insc.id}", "Aprobaste los cursos preparatorios",
                f"Cumpliste los requisitos de {insc.convocatoria.programa.nombre}. ¡Felicitaciones!", insc.id)
    actualizar_riesgo(db, insc, p)
    db.commit()
    tareas.add_task(enviar_pendientes)
    return {"estado": ev.estado, "estado_inscripcion": insc.estado}


def entregar(guardado: str | None, nombre: str) -> FileResponse:
    """Siempre como descarga: el navegador nunca ejecuta el contenido del archivo."""
    return FileResponse(ruta_archivo(guardado), filename=nombre, media_type="application/octet-stream")


@router.get("/evidencias/{evidencia_id}/archivo")
def descargar_evidencia(evidencia_id: int, usuario: Usuario = Depends(usuario_actual),
                        db: Session = Depends(get_db)):
    ev, insc = buscar_evidencia(db, usuario, evidencia_id)
    respuesta = entregar(ev.archivo_guardado, ev.archivo_nombre)
    registrar(db, usuario, "ARCHIVO_DESCARGADO", "evidencias", ev.id, f"Descargó {ev.archivo_nombre}", insc.id)
    db.commit()
    return respuesta


# ---------- Seguimientos ----------
TextoForm = Annotated[str, Form(max_length=2000)]


@router.post("/inscripciones/{inscripcion_id}/seguimientos", status_code=201)
def registrar_seguimiento(
        inscripcion_id: int, tareas: BackgroundTasks,
        tipo_contacto: Annotated[Literal["LLAMADA", "CORREO", "WHATSAPP", "VIDEOCONFERENCIA", "PRESENCIAL"], Form()],
        resultado: Annotated[Literal["EFECTIVO", "SIN_RESPUESTA", "REPROGRAMADO"], Form()],
        observaciones: Annotated[str, Form(min_length=5, max_length=2000)],
        compromisos: TextoForm = "", recomendaciones: TextoForm = "", proxima_accion: TextoForm = "",
        fecha_proxima: Annotated[date | None, Form()] = None, respuesta_postulante: TextoForm = "",
        estado_caso: Annotated[Literal["ABIERTO", "EN_SEGUIMIENTO", "CERRADO"], Form()] = "ABIERTO",
        archivo: Annotated[UploadFile | None, File()] = None,
        usuario: Usuario = Depends(requiere("TUTOR")), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    exigir_en_proceso(insc)
    if fecha_proxima and fecha_proxima < hoy():
        raise HTTPException(422, "La fecha de la próxima acción no puede estar en el pasado.")
    if resultado == "SIN_RESPUESTA" and respuesta_postulante.strip():
        raise HTTPException(422, "Si el postulante respondió, el resultado no puede ser «Sin respuesta».")
    guardado = guardar_archivo(archivo) if archivo and archivo.filename else None
    try:
        s = Seguimiento(
            inscripcion=insc, numero=max((x.numero for x in insc.seguimientos), default=0) + 1,
            fecha_hora=ahora(), tutor=usuario, tipo_contacto=tipo_contacto, resultado=resultado,
            observaciones=observaciones.strip(), compromisos=compromisos.strip() or None,
            recomendaciones=recomendaciones.strip() or None, proxima_accion=proxima_accion.strip() or None,
            fecha_proxima=fecha_proxima, estado_caso=estado_caso,
            respuesta_postulante=respuesta_postulante.strip() or None,
            fecha_respuesta=ahora() if respuesta_postulante.strip() else None,
            archivo_nombre=guardado["nombre"] if guardado else None,
            archivo_guardado=guardado["guardado"] if guardado else None)
        db.add(s)
        db.flush()
        registrar(db, usuario, "SEGUIMIENTO", "seguimientos", s.id,
                  f"Seguimiento n.º {s.numero} por {tipo_contacto.lower()}, resultado "
                  f"{resultado.lower().replace('_', ' ')}. {s.observaciones.rstrip('.')}."
                  + (f" Compromisos: {s.compromisos}" if s.compromisos else ""), insc.id)
        if s.compromisos or s.recomendaciones or resultado == "SIN_RESPUESTA":
            texto = "Tu tutor intentó comunicarse contigo." if resultado == "SIN_RESPUESTA" \
                else "Tu tutor registró un seguimiento."
            for titulo, valor in (("Compromisos", s.compromisos), ("Recomendaciones", s.recomendaciones)):
                texto += f"\n{titulo}: {valor}" if valor else ""
            encolar(db, insc.postulante.usuario, "SEGUIMIENTO", f"SEGUIMIENTO:{s.id}",
                    "Mensaje de tu tutor", texto + "\nPuedes responder desde la plataforma.", insc.id)
        actualizar_riesgo(db, insc, leer_parametros(db))
        db.commit()
    except Exception:
        db.rollback()
        if guardado:
            borrar_archivo(guardado["guardado"])
        raise
    tareas.add_task(enviar_pendientes)
    return seguimiento_json(s)


def buscar_seguimiento(db: Session, usuario: Usuario, seguimiento_id: int) -> tuple[Seguimiento, Inscripcion]:
    s = db.get(Seguimiento, seguimiento_id)
    if s is None:
        raise HTTPException(404, "No se encontró el seguimiento.")
    return s, buscar_inscripcion(db, usuario, s.inscripcion_id)


@router.put("/seguimientos/{seguimiento_id}/respuesta")
def responder(seguimiento_id: int, datos: Respuesta, usuario: Usuario = Depends(solo_postulante),
              db: Session = Depends(get_db)):
    """El propio postulante responde desde su cuenta."""
    s, insc = buscar_seguimiento(db, usuario, seguimiento_id)
    if s.respuesta_postulante:
        raise HTTPException(409, "Este seguimiento ya tiene una respuesta.")
    s.respuesta_postulante, s.fecha_respuesta = datos.respuesta, ahora()
    registrar(db, usuario, "RESPUESTA_POSTULANTE", "seguimientos", s.id,
              f"Respondió al seguimiento n.º {s.numero}: {datos.respuesta}", insc.id)
    actualizar_riesgo(db, insc, leer_parametros(db))
    db.commit()
    return seguimiento_json(s, interno=False)


@router.put("/seguimientos/{seguimiento_id}/estado")
def estado_caso(seguimiento_id: int, datos: EstadoCaso, usuario: Usuario = Depends(requiere("TUTOR")),
                db: Session = Depends(get_db)):
    s, insc = buscar_seguimiento(db, usuario, seguimiento_id)
    registrar(db, usuario, "CASO_ACTUALIZADO", "seguimientos", s.id,
              f"Seguimiento n.º {s.numero}: caso {s.estado_caso.lower().replace('_', ' ')} → "
              f"{datos.estado_caso.lower().replace('_', ' ')}", insc.id)
    s.estado_caso = datos.estado_caso
    db.commit()
    return seguimiento_json(s)


@router.get("/seguimientos/{seguimiento_id}/archivo")
def descargar_adjunto(seguimiento_id: int, usuario: Usuario = Depends(equipo), db: Session = Depends(get_db)):
    s, insc = buscar_seguimiento(db, usuario, seguimiento_id)
    respuesta = entregar(s.archivo_guardado, s.archivo_nombre or "adjunto")
    registrar(db, usuario, "ARCHIVO_DESCARGADO", "seguimientos", s.id, f"Descargó {s.archivo_nombre}", insc.id)
    db.commit()
    return respuesta


# ---------- Notificaciones ----------
@router.get("/notificaciones")
def mis_notificaciones(todas: bool = False, usuario: Usuario = Depends(usuario_actual),
                       db: Session = Depends(get_db)):
    """Cada usuario ve las suyas. Con todas=true, el equipo ve las de sus postulantes."""
    q = select(Notificacion).order_by(Notificacion.id.desc()).limit(200)
    if not todas:
        q = q.where(Notificacion.usuario_id == usuario.id)
    elif usuario.rol == "POSTULANTE":
        raise HTTPException(403, "Tu rol no tiene permiso para esta acción.")
    elif usuario.rol != "ADMINISTRADOR":
        ids = [i.id for i in db.scalars(consulta_inscripciones(usuario)).unique()]
        q = q.where(Notificacion.inscripcion_id.in_(ids))
    return [{"id": n.id, "tipo": n.tipo, "para": n.usuario.email, "asunto": n.asunto, "cuerpo": n.cuerpo,
             "estado": n.estado, "creada_en": n.creada_en, "enviada_en": n.enviada_en, "leida": n.leida,
             "error": n.error if usuario.rol == "ADMINISTRADOR" else None}
            for n in db.scalars(q)]


@router.put("/notificaciones/leidas", status_code=204)
def marcar_leidas(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notificacion).where(Notificacion.usuario_id == usuario.id,
                                                   Notificacion.leida.is_(False))):
        n.leida = True
    db.commit()


@router.post("/alertas/revisar")
def revisar_plazos(usuario: Usuario = Depends(requiere("ADMINISTRADOR", "COORDINADOR")),
                   db: Session = Depends(get_db)):
    """Ejecuta ahora la misma tarea que corre sola cada mañana."""
    registrar(db, usuario, "REVISION_PLAZOS", "notificaciones", None, "Ejecutó la revisión de plazos")
    db.commit()
    return tarea_diaria()
