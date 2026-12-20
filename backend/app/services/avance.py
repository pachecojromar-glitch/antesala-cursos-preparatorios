"""Cálculo del avance, el cumplimiento y el riesgo. Todo sale de los datos guardados.

Estado de cada actividad para un postulante:
  APROBADA     tiene una evidencia aprobada
  EN_REVISION  la última evidencia espera revisión
  RECHAZADA    la última evidencia fue rechazada y el plazo sigue abierto
  PENDIENTE    no ha entregado y el plazo sigue abierto
  VENCIDA      pasó la fecha límite sin una entrega válida
"""
from datetime import date

from ..fechas import hoy as fecha_hoy
from ..models import Inscripcion

SIN_ENTREGAR = ("PENDIENTE", "RECHAZADA", "VENCIDA")


def detalle_actividades(inscripcion: Inscripcion, hoy: date | None = None) -> list[dict]:
    """Una fila por cada actividad que le toca al postulante, con su estado."""
    hoy = hoy or fecha_hoy()
    entregas = {}
    for ev in inscripcion.evidencias:
        entregas.setdefault(ev.actividad_id, []).append(ev)

    filas = []
    for asociado in inscripcion.convocatoria.cursos:
        for act in asociado.curso.actividades:
            versiones = sorted(entregas.get(act.id, []), key=lambda e: e.version)
            aprobada = next((e for e in versiones if e.estado == "APROBADA"), None)
            valida = aprobada or (versiones[-1] if versiones and versiones[-1].estado == "PENDIENTE"
                                  else None)
            dias = (act.fecha_limite - hoy).days

            if aprobada:
                estado = "APROBADA"
            elif valida:
                estado = "EN_REVISION"
            elif dias < 0:
                estado = "VENCIDA"
            else:
                estado = "RECHAZADA" if versiones else "PENDIENTE"

            if valida:
                plazo = "A_TIEMPO" if valida.fecha_carga.date() <= act.fecha_limite else "TARDIA"
            else:
                plazo = "VENCIDA" if dias < 0 else "EN_PLAZO"

            filas.append({"actividad": act, "curso": asociado.curso,
                          "peso_curso": asociado.ponderacion, "estado": estado, "plazo": plazo,
                          "dias": dias, "evidencias": versiones})
    return sorted(filas, key=lambda f: (f["actividad"].fecha_limite, f["actividad"].id))


def avance_por_curso(filas: list[dict]) -> list[dict]:
    """Avance de cada curso = peso de lo aprobado / peso total de sus actividades."""
    cursos = {}
    for f in filas:
        c = cursos.setdefault(f["curso"].id, {"curso": f["curso"], "peso": f["peso_curso"],
                                              "total": 0, "hecho": 0, "faltan_obligatorias": 0})
        c["total"] += f["actividad"].ponderacion
        if f["estado"] == "APROBADA":
            c["hecho"] += f["actividad"].ponderacion
        elif f["actividad"].obligatoria:
            c["faltan_obligatorias"] += 1
    for c in cursos.values():
        c["avance"] = round(100 * c["hecho"] / c["total"], 1) if c["total"] else 0.0
        c["aprobado"] = c["avance"] >= c["curso"].avance_minimo and c["faltan_obligatorias"] == 0
    return list(cursos.values())


def avance_total(cursos: list[dict]) -> float:
    """Promedio del avance de los cursos según la ponderación de cada uno."""
    peso = sum(c["peso"] for c in cursos)
    return round(sum(c["avance"] * c["peso"] for c in cursos) / peso, 1) if peso else 0.0


def cumplimiento(filas: list[dict]) -> float | None:
    """% de entregas hechas a tiempo entre las que ya se entregaron o ya vencieron."""
    exigibles = [f for f in filas if f["plazo"] != "EN_PLAZO"]
    if not exigibles:
        return None
    return round(100 * sum(f["plazo"] == "A_TIEMPO" for f in exigibles) / len(exigibles), 1)


def cumple_requisitos(inscripcion: Inscripcion, cursos: list[dict]) -> bool:
    """Aprueba si aprobó todos los cursos y llega al avance mínimo de la convocatoria."""
    asignados = len(inscripcion.convocatoria.cursos)
    return (asignados > 0 and len(cursos) == asignados and all(c["aprobado"] for c in cursos)
            and avance_total(cursos) >= inscripcion.convocatoria.avance_minimo)


def ultima_actividad(inscripcion: Inscripcion):
    """Última señal del postulante: ingreso, entrega o respuesta a un seguimiento."""
    fechas = [inscripcion.fecha_inscripcion]
    if inscripcion.postulante.usuario.ultimo_acceso:
        fechas.append(inscripcion.postulante.usuario.ultimo_acceso)
    fechas += [e.fecha_carga for e in inscripcion.evidencias]
    for s in inscripcion.seguimientos:
        if s.fecha_respuesta:
            fechas.append(s.fecha_respuesta)
        elif s.resultado == "EFECTIVO":
            fechas.append(s.fecha_hora)
    return max(fechas)


def sin_respuesta_seguidos(inscripcion: Inscripcion) -> int:
    """Cuenta, desde el más reciente hacia atrás, los contactos que nadie respondió."""
    cuenta = 0
    for s in reversed(inscripcion.seguimientos):
        if s.resultado != "SIN_RESPUESTA" or s.respuesta_postulante:
            break
        cuenta += 1
    return cuenta


def clasificar_riesgo(inscripcion: Inscripcion, filas: list[dict], avance: float,
                      p: dict, hoy: date | None = None) -> tuple[str, list[str]]:
    """Devuelve el nivel (ALTO, MEDIO, BAJO) y los motivos que lo explican.

    Basta un motivo de riesgo alto para ser ALTO. Si no hay ninguno se revisan los de
    riesgo medio, y si tampoco hay, es BAJO.
    """
    hoy = hoy or fecha_hoy()
    if inscripcion.estado != "EN_PROCESO":
        return "NO_APLICA", ["El proceso ya terminó"]

    sin_entregar = [f for f in filas if f["estado"] in SIN_ENTREGAR]

    alto = []
    vencidas = sum(f["estado"] == "VENCIDA" for f in filas)
    if vencidas >= p["ALTO_VENCIDAS"]:
        alto.append(f"{vencidas} {'entrega vencida' if vencidas == 1 else 'entregas vencidas'}")
    dias_inactivo = (hoy - ultima_actividad(inscripcion).date()).days
    # Si ya entregó todo, no se le exige actividad.
    if sin_entregar and dias_inactivo >= p["ALTO_DIAS_INACTIVIDAD"]:
        alto.append(f"{dias_inactivo} días sin actividad")
    sin_respuesta = sin_respuesta_seguidos(inscripcion)
    if sin_respuesta >= p["ALTO_SIN_RESPUESTA"]:
        alto.append(f"{sin_respuesta} seguimientos seguidos sin respuesta")
    if alto:
        return "ALTO", alto

    medio = []
    proximas = [f["dias"] for f in sin_entregar if f["dias"] >= 0]
    if proximas and min(proximas) <= p["MEDIO_DIAS_PLAZO"]:
        medio.append("Entrega pendiente para hoy" if min(proximas) == 0 else
                     f"Entrega pendiente en {min(proximas)} {'día' if min(proximas) == 1 else 'días'}")
    acumuladas = sum(d <= 15 for d in proximas)
    if acumuladas >= p["MEDIO_PENDIENTES"]:
        medio.append(f"{acumuladas} entregas pendientes en los próximos 15 días")
    esperado = avance_esperado(inscripcion, hoy)
    if sin_entregar and esperado - avance >= p["MEDIO_DESFASE"]:
        medio.append(f"Avance de {avance:g} % cuando se espera cerca de {esperado:g} %")
    if medio:
        return "MEDIO", medio
    return "BAJO", ["Avance adecuado y entregas dentro del plazo"]


def avance_esperado(inscripcion: Inscripcion, hoy: date) -> float:
    """Porcentaje de tiempo transcurrido entre la inscripción y el cierre de la convocatoria."""
    inicio = inscripcion.fecha_inscripcion.date()
    total = (inscripcion.convocatoria.fecha_cierre - inicio).days
    if total <= 0:
        return 100.0
    return round(min(100, max(0, 100 * (hoy - inicio).days / total)), 1)


def resumir(inscripcion: Inscripcion, p: dict, hoy: date | None = None) -> dict:
    """Junta todos los cálculos de una inscripción. Lo usan la ficha, el dashboard y los reportes."""
    hoy = hoy or fecha_hoy()
    filas = detalle_actividades(inscripcion, hoy)
    cursos = avance_por_curso(filas)
    avance = avance_total(cursos)
    riesgo, motivos = clasificar_riesgo(inscripcion, filas, avance, p, hoy)
    pendientes = [f for f in filas if f["estado"] in SIN_ENTREGAR]
    return {
        "filas": filas, "cursos": cursos, "avance": avance, "cumplimiento": cumplimiento(filas),
        "riesgo": riesgo, "motivos": motivos,
        "aprobadas": sum(f["estado"] == "APROBADA" for f in filas),
        "pendientes": len(pendientes),
        # Días para la entrega pendiente más próxima (negativo = ya venció).
        "dias": min((f["dias"] for f in pendientes), default=None)
        if inscripcion.estado == "EN_PROCESO" else None,
    }
