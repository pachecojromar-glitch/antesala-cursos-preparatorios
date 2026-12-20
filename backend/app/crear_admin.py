"""Crea el primer administrador en una instalación sin datos de prueba: python -m app.crear_admin"""
from getpass import getpass

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import Usuario
from .schemas import UsuarioNuevo
from .seguridad import cifrar_clave
from .services.auditoria import registrar

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    try:
        datos = UsuarioNuevo(nombres=input("Nombres: "), apellidos=input("Apellidos: "), email=input("Correo: "),
                             clave=getpass("Contraseña: "), rol="ADMINISTRADOR")
    except ValueError as e:
        raise SystemExit("\n".join(x["msg"] for x in e.errors()))
    with SessionLocal() as db:
        if db.scalar(select(Usuario.id).where(Usuario.email == datos.email)):
            raise SystemExit("Ya existe una cuenta con ese correo.")
        u = Usuario(nombres=datos.nombres, apellidos=datos.apellidos, email=datos.email,
                    clave_hash=cifrar_clave(datos.clave), rol=datos.rol)
        db.add(u)
        db.flush()
        registrar(db, None, "USUARIO_CREADO", "usuarios", u.id, f"Se creó el administrador {u.email} desde la consola")
        db.commit()
    print("Administrador creado.")
