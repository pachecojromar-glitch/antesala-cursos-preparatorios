"""Fecha y hora de Ecuador. Se guarda la hora local sin zona (Ecuador no cambia de horario)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .config import ZONA_HORARIA


def ahora() -> datetime:
    return datetime.now(ZoneInfo(ZONA_HORARIA)).replace(tzinfo=None, microsecond=0)


def hoy() -> date:
    return ahora().date()
