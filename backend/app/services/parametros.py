"""Criterios configurables de riesgo y alertas."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Parametro

POR_DEFECTO = {
    "ALERTA_DIAS": ("15,10,5,3,1", "Días antes de la fecha límite en que se envía una alerta"),
    "ALTO_DIAS_INACTIVIDAD": ("15", "Riesgo alto: días seguidos sin ninguna actividad del postulante"),
    "ALTO_SIN_RESPUESTA": ("2", "Riesgo alto: seguimientos seguidos sin respuesta"),
    "ALTO_VENCIDAS": ("1", "Riesgo alto: actividades vencidas sin entregar"),
    "MEDIO_DIAS_PLAZO": ("5", "Riesgo medio: días que faltan para una entrega pendiente"),
    "MEDIO_PENDIENTES": ("3", "Riesgo medio: entregas pendientes que vencen en los próximos 15 días"),
    "MEDIO_DESFASE": ("20", "Riesgo medio: puntos que el avance está por debajo de lo esperado"),
}


def crear_parametros(db: Session) -> None:
    existentes = set(db.scalars(select(Parametro.clave)))
    for clave, (valor, descripcion) in POR_DEFECTO.items():
        if clave not in existentes:
            db.add(Parametro(clave=clave, valor=valor, descripcion=descripcion))


def leer_parametros(db: Session) -> dict:
    """Devuelve los parámetros ya convertidos: ALERTA_DIAS es lista y el resto enteros."""
    valores = {p.clave: p.valor for p in db.scalars(select(Parametro))}
    resultado = {}
    for clave, (defecto, _) in POR_DEFECTO.items():
        resultado[clave] = interpretar(clave, valores.get(clave, defecto))
    return resultado


def interpretar(clave: str, valor: str):
    try:
        if clave == "ALERTA_DIAS":
            dias = sorted({int(d) for d in valor.split(",")}, reverse=True)
            if not dias or any(d < 1 or d > 90 for d in dias):
                raise ValueError
            return dias
        numero = int(valor)
        if not 1 <= numero <= 365:
            raise ValueError
        return numero
    except ValueError:
        raise HTTPException(422, "Valor no válido. Usa números enteros mayores que cero"
                                 + (" separados por comas." if clave == "ALERTA_DIAS" else "."))
