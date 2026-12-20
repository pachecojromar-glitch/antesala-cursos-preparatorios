"""Contraseñas, token de sesión y control de acceso por rol."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import JWT_HORAS, JWT_SECRETO
from .database import get_db
from .models import Usuario

esquema = HTTPBearer(auto_error=False)


def cifrar_clave(clave: str) -> str:
    return bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()


def clave_correcta(clave: str, clave_hash: str) -> bool:
    # bcrypt admite 72 bytes como máximo; algo más largo nunca pudo registrarse.
    if len(clave.encode()) > 72:
        return False
    return bcrypt.checkpw(clave.encode(), clave_hash.encode())


def crear_token(usuario: Usuario) -> str:
    vence = datetime.now(timezone.utc) + timedelta(hours=JWT_HORAS)
    # "v" es un trozo del hash: si la contraseña cambia, los tokens viejos dejan de valer.
    datos = {"sub": str(usuario.id), "v": usuario.clave_hash[-10:], "exp": vence}
    return jwt.encode(datos, JWT_SECRETO, algorithm="HS256")


def usuario_actual(credenciales: HTTPAuthorizationCredentials | None = Depends(esquema),
                   db: Session = Depends(get_db)) -> Usuario:
    """Valida el token y trae al usuario de la base (así un usuario inactivo pierde el acceso)."""
    error = HTTPException(401, "Tu sesión no es válida o expiró. Inicia sesión otra vez.")
    if credenciales is None:
        raise error
    try:
        datos = jwt.decode(credenciales.credentials, JWT_SECRETO, algorithms=["HS256"])
        usuario = db.get(Usuario, int(datos["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise error
    if usuario is None or not usuario.activo or datos.get("v") != usuario.clave_hash[-10:]:
        raise error
    return usuario


def requiere(*roles):
    """Dependencia que deja pasar solo a los roles indicados."""
    def verificar(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if usuario.rol not in roles:
            raise HTTPException(403, "Tu rol no tiene permiso para esta acción.")
        return usuario
    return verificar
