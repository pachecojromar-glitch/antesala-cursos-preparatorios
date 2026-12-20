"""Registro de acciones en la bitácora."""
from contextvars import ContextVar

from sqlalchemy.orm import Session

from ..models import Bitacora, Usuario

# El middleware de main.py guarda aquí la IP de cada petición.
ip_actual: ContextVar[str | None] = ContextVar("ip_actual", default=None)


def registrar(db: Session, usuario: Usuario | None, accion: str, entidad: str,
              entidad_id: int | None, detalle: str, inscripcion_id: int | None = None,
              fecha=None) -> None:
    """Agrega una línea a la bitácora dentro de la misma transacción de la acción.

    Si la acción falla y se revierte, su registro también: nunca quedan desfasados.
    usuario=None significa que la acción la hizo el sistema.
    """
    linea = Bitacora(usuario_id=usuario.id if usuario else None, accion=accion, entidad=entidad,
                     entidad_id=entidad_id, inscripcion_id=inscripcion_id, detalle=detalle,
                     ip=ip_actual.get())
    if fecha is not None:
        linea.fecha_hora = fecha
    db.add(linea)
