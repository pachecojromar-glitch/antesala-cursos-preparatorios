"""Registro, inicio de sesión y administración de usuarios."""
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..fechas import ahora
from ..models import Bitacora, Parametro, Postulante, Usuario
from ..schemas import (CambioClave, Login, ParametroEditar, Perfil, Registro, UsuarioEditar,
                       UsuarioNuevo)
from ..seguridad import cifrar_clave, clave_correcta, crear_token, requiere, usuario_actual
from ..services.auditoria import registrar
from ..services.notificaciones import encolar, enviar_pendientes
from ..services.parametros import interpretar
from ..services.presentacion import perfil_json, usuario_json

router = APIRouter(prefix="/api", tags=["Acceso y usuarios"])
solo_admin = requiere("ADMINISTRADOR")
solo_postulante = requiere("POSTULANTE")

MAX_INTENTOS, MINUTOS_BLOQUEO = 5, 15
# Hash de relleno: si el correo no existe, la respuesta tarda lo mismo que si existiera.
HASH_FALSO = cifrar_clave("clave-que-nadie-usa")


@router.post("/registro", status_code=201)
def registro(datos: Registro, tareas: BackgroundTasks, db: Session = Depends(get_db)):
    if db.scalar(select(Usuario.id).where(Usuario.email == datos.email)):
        raise HTTPException(409, "Ya existe una cuenta con ese correo.")
    if db.scalar(select(Postulante.id).where(Postulante.identificacion == datos.identificacion)):
        raise HTTPException(409, "Ya existe una cuenta con esa identificación.")
    usuario = Usuario(nombres=datos.nombres, apellidos=datos.apellidos, email=datos.email,
                      clave_hash=cifrar_clave(datos.clave), rol="POSTULANTE", ultimo_acceso=ahora())
    usuario.postulante = Postulante(
        **datos.model_dump(include={"identificacion", "telefono", "ciudad", "direccion",
                                    "titulo_grado", "universidad"}))
    db.add(usuario)
    db.flush()      # asigna el id sin cerrar la transacción
    registrar(db, usuario, "REGISTRO", "usuarios", usuario.id, "Creó su cuenta de postulante")
    encolar(db, usuario, "REGISTRO", f"REGISTRO:{usuario.id}", "Tu cuenta está lista",
            "Tu registro se completó. El siguiente paso es elegir el programa de maestría "
            "e inscribirte en una convocatoria abierta.")
    db.commit()
    tareas.add_task(enviar_pendientes)
    return {"token": crear_token(usuario), "usuario": usuario_json(usuario)}


@router.post("/login")
def login(datos: Login, db: Session = Depends(get_db)):
    usuario = db.scalar(select(Usuario).where(Usuario.email == datos.email.strip().lower()))
    bloqueado = usuario and usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora()
    correcta = clave_correcta(datos.clave, usuario.clave_hash if usuario else HASH_FALSO)

    if bloqueado or not usuario or not correcta or not usuario.activo:
        if usuario and not bloqueado and not correcta:
            usuario.intentos_fallidos += 1
            registrar(db, usuario, "LOGIN_FALLIDO", "usuarios", usuario.id, "Contraseña incorrecta")
            if usuario.intentos_fallidos >= MAX_INTENTOS:
                usuario.bloqueado_hasta = ahora() + timedelta(minutes=MINUTOS_BLOQUEO)
                usuario.intentos_fallidos = 0
                registrar(db, usuario, "CUENTA_BLOQUEADA", "usuarios", usuario.id,
                          f"Bloqueo de {MINUTOS_BLOQUEO} minutos por {MAX_INTENTOS} intentos fallidos")
            db.commit()
        # Un solo mensaje para todos los casos: no revela si el correo existe.
        raise HTTPException(401, "Correo o contraseña incorrectos. Después de "
                                 f"{MAX_INTENTOS} intentos la cuenta se bloquea {MINUTOS_BLOQUEO} minutos.")

    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.ultimo_acceso = ahora()
    registrar(db, usuario, "LOGIN", "usuarios", usuario.id, "Inició sesión")
    db.commit()
    return {"token": crear_token(usuario), "usuario": usuario_json(usuario)}


@router.get("/yo")
def yo(usuario: Usuario = Depends(usuario_actual)):
    return usuario_json(usuario)


@router.put("/yo/clave")
def cambiar_clave(datos: CambioClave, usuario: Usuario = Depends(usuario_actual),
                  db: Session = Depends(get_db)):
    if not clave_correcta(datos.actual, usuario.clave_hash):
        raise HTTPException(422, "La contraseña actual no es correcta.")
    usuario.clave_hash = cifrar_clave(datos.nueva)
    registrar(db, usuario, "CAMBIO_CLAVE", "usuarios", usuario.id, "Cambió su contraseña")
    db.commit()
    return {"token": crear_token(usuario)}


@router.get("/mi-perfil")
def ver_perfil(usuario: Usuario = Depends(solo_postulante)):
    return perfil_json(usuario)


@router.put("/mi-perfil")
def editar_perfil(datos: Perfil, usuario: Usuario = Depends(solo_postulante),
                  db: Session = Depends(get_db)):
    repetida = db.scalar(select(Postulante.id).where(
        Postulante.identificacion == datos.identificacion, Postulante.usuario_id != usuario.id))
    if repetida:
        raise HTTPException(409, "Esa identificación pertenece a otra cuenta.")
    usuario.nombres, usuario.apellidos = datos.nombres, datos.apellidos
    for campo in ("identificacion", "telefono", "ciudad", "direccion", "titulo_grado", "universidad"):
        setattr(usuario.postulante, campo, getattr(datos, campo))
    registrar(db, usuario, "PERFIL_ACTUALIZADO", "postulantes", usuario.postulante.id,
              "Actualizó su información personal")
    db.commit()
    return perfil_json(usuario)


# ---------- Administración ----------
@router.get("/usuarios")
def listar_usuarios(_: Usuario = Depends(solo_admin), db: Session = Depends(get_db)):
    return [usuario_json(u) for u in db.scalars(select(Usuario).order_by(Usuario.rol, Usuario.apellidos))]


@router.post("/usuarios", status_code=201)
def crear_usuario(datos: UsuarioNuevo, admin: Usuario = Depends(solo_admin),
                  db: Session = Depends(get_db)):
    if db.scalar(select(Usuario.id).where(Usuario.email == datos.email)):
        raise HTTPException(409, "Ya existe una cuenta con ese correo.")
    nuevo = Usuario(nombres=datos.nombres, apellidos=datos.apellidos, email=datos.email,
                    clave_hash=cifrar_clave(datos.clave), rol=datos.rol)
    db.add(nuevo)
    db.flush()
    registrar(db, admin, "USUARIO_CREADO", "usuarios", nuevo.id, f"Creó a {nuevo.email} como {nuevo.rol}")
    db.commit()
    return usuario_json(nuevo)


@router.put("/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, datos: UsuarioEditar, admin: Usuario = Depends(solo_admin),
                   db: Session = Depends(get_db)):
    u = db.get(Usuario, usuario_id)
    if u is None:
        raise HTTPException(404, "No se encontró el usuario.")
    if u.id == admin.id and not datos.activo:
        raise HTTPException(409, "No puedes desactivar tu propia cuenta.")
    cambios = []
    if u.activo != datos.activo:
        cambios.append("activó la cuenta" if datos.activo else "desactivó la cuenta")
    if (u.nombres, u.apellidos) != (datos.nombres, datos.apellidos):
        cambios.append("cambió el nombre")
    u.nombres, u.apellidos, u.activo = datos.nombres, datos.apellidos, datos.activo
    if datos.clave_nueva:
        u.clave_hash = cifrar_clave(datos.clave_nueva)
        u.bloqueado_hasta, u.intentos_fallidos = None, 0
        cambios.append("restableció la contraseña")
    registrar(db, admin, "USUARIO_EDITADO", "usuarios", u.id,
              f"{u.email}: {', '.join(cambios) or 'sin cambios'}")
    db.commit()
    return usuario_json(u)


@router.get("/tutores")
def listar_tutores(_: Usuario = Depends(requiere("ADMINISTRADOR", "COORDINADOR")),
                   db: Session = Depends(get_db)):
    tutores = db.scalars(select(Usuario).where(Usuario.rol == "TUTOR", Usuario.activo)
                         .order_by(Usuario.apellidos))
    return [{"id": t.id, "nombre": t.nombre_completo} for t in tutores]


@router.get("/coordinadores")
def listar_coordinadores(_: Usuario = Depends(solo_admin), db: Session = Depends(get_db)):
    lista = db.scalars(select(Usuario).where(Usuario.rol == "COORDINADOR", Usuario.activo)
                       .order_by(Usuario.apellidos))
    return [{"id": c.id, "nombre": c.nombre_completo} for c in lista]


@router.get("/parametros")
def ver_parametros(_: Usuario = Depends(requiere("ADMINISTRADOR", "COORDINADOR", "TUTOR")),
                   db: Session = Depends(get_db)):
    return [{"clave": p.clave, "valor": p.valor, "descripcion": p.descripcion}
            for p in db.scalars(select(Parametro).order_by(Parametro.clave))]


@router.put("/parametros/{clave}")
def editar_parametro(clave: str, datos: ParametroEditar, admin: Usuario = Depends(solo_admin),
                     db: Session = Depends(get_db)):
    p = db.get(Parametro, clave)
    if p is None:
        raise HTTPException(404, "No existe ese parámetro.")
    valor = interpretar(clave, datos.valor)     # valida antes de guardar
    nuevo = ",".join(map(str, valor)) if isinstance(valor, list) else str(valor)
    registrar(db, admin, "PARAMETRO_EDITADO", "parametros", None, f"{clave}: {p.valor} → {nuevo}")
    p.valor = nuevo
    db.commit()
    return {"clave": p.clave, "valor": p.valor, "descripcion": p.descripcion}


@router.get("/bitacora")
def ver_bitacora(buscar: str = "", accion: str = "", pagina: int = 1,
                 _: Usuario = Depends(solo_admin), db: Session = Depends(get_db)):
    q = select(Bitacora).outerjoin(Bitacora.usuario)
    if accion:
        q = q.where(Bitacora.accion == accion)
    if buscar:
        q = q.where(or_(Bitacora.detalle.icontains(buscar, autoescape=True),
                        Usuario.email.icontains(buscar, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    filas = db.scalars(q.order_by(Bitacora.fecha_hora.desc(), Bitacora.id.desc())
                       .limit(50).offset(50 * (max(pagina, 1) - 1)))
    return {"total": total, "filas": [bitacora_json(b) for b in filas],
            "acciones": list(db.scalars(select(Bitacora.accion).distinct().order_by(Bitacora.accion)))}


def bitacora_json(b: Bitacora) -> dict:
    return {"id": b.id, "fecha_hora": b.fecha_hora, "accion": b.accion, "detalle": b.detalle,
            "usuario": b.usuario.nombre_completo if b.usuario else "Sistema",
            "rol": b.usuario.rol if b.usuario else None, "entidad": b.entidad,
            "entidad_id": b.entidad_id, "ip": b.ip}
