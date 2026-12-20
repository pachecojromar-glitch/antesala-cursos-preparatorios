"""Dashboard e informes."""
from collections import Counter
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..fechas import ahora, hoy
from ..models import Bitacora, Curso, Programa, Usuario
from ..permisos import buscar_inscripcion, consulta_inscripciones
from ..seguridad import requiere
from ..services import reportes
from ..services.auditoria import registrar
from ..services.avance import resumir
from ..services.parametros import leer_parametros

router = APIRouter(prefix="/api", tags=["Dashboard y reportes"])
equipo = requiere("ADMINISTRADOR", "COORDINADOR", "TUTOR")


def cargar(db: Session, usuario: Usuario, programa_id: int | None = None) -> list[tuple]:
    """Inscripciones que el usuario puede ver, cada una con sus cálculos."""
    p = leer_parametros(db)
    q = consulta_inscripciones(usuario)
    if programa_id:
        q = q.where(Programa.id == programa_id)
    return [(i, resumir(i, p)) for i in db.scalars(q).unique()]


@router.get("/dashboard")
def dashboard(programa_id: int | None = None, usuario: Usuario = Depends(equipo),
              db: Session = Depends(get_db)):
    todas = cargar(db, usuario)
    programas = sorted({(i.convocatoria.programa_id, i.convocatoria.programa.nombre) for i, _ in todas},
                       key=lambda x: x[1])
    datos = [(i, r) for i, r in todas if not programa_id or i.convocatoria.programa_id == programa_id]
    vigentes = [(i, r) for i, r in datos if i.estado != "RETIRADO"]
    en_proceso = [(i, r) for i, r in datos if i.estado == "EN_PROCESO"]
    filas = [f for _, r in vigentes for f in r["filas"]]
    seguimientos = [s for i, _ in datos for s in i.seguimientos]
    sin_respuesta = [s for s in seguimientos if s.resultado == "SIN_RESPUESTA" and not s.respuesta_postulante]

    # Cursos activos: los coordinadores y el administrador cuentan todos los suyos;
    # el tutor, los de sus postulantes.
    if usuario.rol == "TUTOR" or programa_id:
        cursos = {x.curso for i, _ in datos for x in i.convocatoria.cursos}
    else:
        q = select(Curso)
        cursos = set(db.scalars(q if usuario.rol == "ADMINISTRADOR" else q.where(Curso.coordinador_id == usuario.id)))
    activos = sum(c.activo and c.fecha_inicio <= hoy() <= c.fecha_fin for c in cursos)

    riesgo = Counter(r["riesgo"] for _, r in en_proceso)
    estados = Counter(f["estado"] for _, r in vigentes for f in r["filas"])
    plazos = Counter(f["plazo"] for f in filas)
    exigibles = plazos["A_TIEMPO"] + plazos["TARDIA"] + plazos["VENCIDA"]
    rangos = [("0 a 25 %", 0, 25), ("26 a 50 %", 25, 50), ("51 a 75 %", 50, 75), ("76 a 100 %", 75, 100)]

    return {
        "programas": [{"id": i, "nombre": n} for i, n in programas],
        "indicadores": {
            "total_postulantes": len({i.postulante_id for i, _ in datos}),
            "cursos_activos": activos,
            "aprobados": sum(i.estado == "APROBADO" for i, _ in datos),
            "en_riesgo": riesgo["ALTO"] + riesgo["MEDIO"],
            "riesgo_alto": riesgo["ALTO"], "riesgo_medio": riesgo["MEDIO"],
            "cumplimiento": round(100 * plazos["A_TIEMPO"] / exigibles, 1) if exigibles else None,
            "actividades_pendientes": sum(r["pendientes"] for _, r in en_proceso),
            "seguimientos": len(seguimientos), "sin_respuesta": len(sin_respuesta),
        },
        "por_programa": [{"id": i, "nombre": n, "valor": sum(x.convocatoria.programa_id == i for x, _ in datos)}
                         for i, n in programas if not programa_id or i == programa_id],
        "por_avance": [{"nombre": n, "desde": a, "hasta": b,
                        "valor": sum((a < r["avance"] <= b) or (a == 0 and r["avance"] == 0) for _, r in vigentes)}
                       for n, a, b in rangos],
        "por_riesgo": {n: riesgo[n] for n in ("ALTO", "MEDIO", "BAJO")},
        "actividades": {n: estados[n] for n in ("APROBADA", "EN_REVISION", "PENDIENTE", "RECHAZADA", "VENCIDA")},
        "plazos": {n: plazos[n] for n in ("A_TIEMPO", "TARDIA", "VENCIDA")},
        "por_tutor": [{"nombre": n, "valor": v, "sin_respuesta": sum(s.tutor.nombre_completo == n for s in sin_respuesta)}
                      for n, v in Counter(s.tutor.nombre_completo for s in seguimientos).most_common()],
    }


# ---------- Reportes ----------
TIPOS = {"pdf": "application/pdf",
         "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def descarga(contenido: bytes, nombre: str, formato: str) -> Response:
    archivo = f"{nombre}_{ahora():%Y%m%d_%H%M}.{formato}"
    return Response(contenido, media_type=TIPOS[formato],
                    headers={"Content-Disposition": f'attachment; filename="{archivo}"'})


@router.get("/reportes/postulante/{inscripcion_id}")
def reporte_individual(inscripcion_id: int, usuario: Usuario = Depends(equipo), db: Session = Depends(get_db)):
    insc = buscar_inscripcion(db, usuario, inscripcion_id)
    contenido = reportes.pdf_individual(insc, resumir(insc, leer_parametros(db)), usuario)
    registrar(db, usuario, "REPORTE_GENERADO", "inscripciones", insc.id, "Generó el reporte individual en PDF", insc.id)
    db.commit()
    return descarga(contenido, f"reporte_postulante_{insc.id}", "pdf")


@router.get("/reportes/matriz")
def matriz(formato: Literal["pdf", "xlsx"], programa_id: int | None = None,
           riesgo: Literal["ALTO", "MEDIO", "BAJO"] | None = None,
           estado: Literal["EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO"] | None = None,
           usuario: Usuario = Depends(equipo), db: Session = Depends(get_db)):
    datos = [(i, r) for i, r in cargar(db, usuario, programa_id)
             if (not riesgo or r["riesgo"] == riesgo) and (not estado or i.estado == estado)]
    programa = db.get(Programa, programa_id) if programa_id and datos else None
    filtros = ", ".join(filter(None, [programa and f"programa {programa.nombre}",
                                      riesgo and f"riesgo {riesgo.lower()}",
                                      estado and f"estado {estado.lower().replace('_', ' ')}"])) or "ninguno"
    contenido = reportes.matriz(datos, usuario, filtros, formato)
    registrar(db, usuario, "REPORTE_GENERADO", "inscripciones", None,
              f"Exportó la matriz consolidada en {formato.upper()} ({len(datos)} filas, filtros: {filtros})")
    db.commit()
    return descarga(contenido, "matriz_consolidada", formato)


@router.get("/reportes/trazabilidad")
def trazabilidad(formato: Literal["pdf", "xlsx"], inscripcion_id: int | None = None,
                 desde: date | None = None, hasta: date | None = None,
                 usuario: Usuario = Depends(equipo), db: Session = Depends(get_db)):
    if desde and hasta and hasta < desde:
        raise HTTPException(422, "La fecha final no puede ser anterior a la inicial.")
    if inscripcion_id:
        inscripciones = [buscar_inscripcion(db, usuario, inscripcion_id)]
    else:
        inscripciones = list(db.scalars(consulta_inscripciones(usuario)).unique())

    def en_rango(momento):
        return (not desde or momento.date() >= desde) and (not hasta or momento.date() <= hasta)

    seguimientos = sorted((s for i in inscripciones for s in i.seguimientos if en_rango(s.fecha_hora)),
                          key=lambda s: s.fecha_hora)
    nombres = {i.id: i.postulante.usuario.nombre_completo for i in inscripciones}
    acciones = [b for b in db.scalars(select(Bitacora).where(Bitacora.inscripcion_id.in_(nombres))
                                      .order_by(Bitacora.fecha_hora, Bitacora.id)) if en_rango(b.fecha_hora)]
    filtros = ", ".join(filter(None, [inscripcion_id and f"postulante {nombres[inscripcion_id]}",
                                      desde and f"desde {desde:%d/%m/%Y}",
                                      hasta and f"hasta {hasta:%d/%m/%Y}"])) or "ninguno"
    contenido = reportes.trazabilidad(seguimientos, acciones, nombres, usuario, filtros, formato)
    registrar(db, usuario, "REPORTE_GENERADO", "seguimientos", None,
              f"Exportó el informe de trazabilidad en {formato.upper()} "
              f"({len(seguimientos)} seguimientos, filtros: {filtros})", inscripcion_id)
    db.commit()
    return descarga(contenido, "informe_trazabilidad", formato)
