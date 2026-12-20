"""Programas, convocatorias, cursos preparatorios y actividades."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..fechas import hoy
from ..models import (Actividad, Convocatoria, ConvocatoriaCurso, Curso, Evidencia, Inscripcion,
                      Programa, Usuario)
from ..permisos import buscar_convocatoria, buscar_curso, buscar_programa
from ..schemas import (ActividadDatos, CambioCoordinador, ConvocatoriaDatos, CursoDatos,
                       CursosDeConvocatoria, ProgramaDatos)
from ..seguridad import requiere
from ..services.auditoria import registrar

router = APIRouter(prefix="/api", tags=["Programas y cursos"])
gestor = requiere("COORDINADOR")                        # crea y edita
lector = requiere("COORDINADOR", "ADMINISTRADOR")       # consulta


def estado_convocatoria(c: Convocatoria) -> str:
    if not c.activo:
        return "INACTIVA"
    if hoy() < c.fecha_inicio:
        return "PROGRAMADA"
    return "ABIERTA" if hoy() <= c.fecha_cierre else "CERRADA"


def convocatoria_json(c: Convocatoria, inscritos: int) -> dict:
    return {"id": c.id, "programa_id": c.programa_id, "nombre": c.nombre,
            "fecha_inicio": c.fecha_inicio, "fecha_cierre": c.fecha_cierre,
            "avance_minimo": c.avance_minimo, "requisitos": c.requisitos, "activo": c.activo,
            "estado": estado_convocatoria(c), "inscritos": inscritos,
            "cursos": [{"curso_id": x.curso_id, "nombre": x.curso.nombre,
                        "ponderacion": x.ponderacion} for x in c.cursos]}


def programa_json(p: Programa, inscritos: dict) -> dict:
    return {"id": p.id, "codigo": p.codigo, "nombre": p.nombre, "descripcion": p.descripcion,
            "requisitos": p.requisitos, "activo": p.activo, "coordinador_id": p.coordinador_id,
            "coordinador": p.coordinador.nombre_completo,
            "convocatorias": [convocatoria_json(c, inscritos.get(c.id, 0))
                              for c in sorted(p.convocatorias, key=lambda c: c.fecha_inicio, reverse=True)]}


def contar_inscritos(db: Session) -> dict:
    return dict(db.execute(select(Inscripcion.convocatoria_id, func.count())
                           .group_by(Inscripcion.convocatoria_id)).all())


# ---------- Programas ----------
@router.get("/programas")
def listar_programas(usuario: Usuario = Depends(lector), db: Session = Depends(get_db)):
    q = select(Programa).order_by(Programa.nombre)
    if usuario.rol == "COORDINADOR":
        q = q.where(Programa.coordinador_id == usuario.id)
    inscritos = contar_inscritos(db)
    return [programa_json(p, inscritos) for p in db.scalars(q)]


@router.post("/programas", status_code=201)
def crear_programa(datos: ProgramaDatos, usuario: Usuario = Depends(gestor), db: Session = Depends(get_db)):
    if db.scalar(select(Programa.id).where(Programa.codigo == datos.codigo)):
        raise HTTPException(409, "Ya existe un programa con ese código.")
    p = Programa(**datos.model_dump(), coordinador_id=usuario.id)
    db.add(p)
    db.flush()
    registrar(db, usuario, "PROGRAMA_CREADO", "programas", p.id, f"Creó el programa {p.nombre}")
    db.commit()
    return programa_json(p, {})


@router.put("/programas/{programa_id}")
def editar_programa(programa_id: int, datos: ProgramaDatos, usuario: Usuario = Depends(gestor),
                    db: Session = Depends(get_db)):
    p = buscar_programa(db, usuario, programa_id)
    if db.scalar(select(Programa.id).where(Programa.codigo == datos.codigo, Programa.id != p.id)):
        raise HTTPException(409, "Ya existe un programa con ese código.")
    for campo, valor in datos.model_dump().items():
        setattr(p, campo, valor)
    registrar(db, usuario, "PROGRAMA_EDITADO", "programas", p.id, f"Editó el programa {p.nombre}")
    db.commit()
    return programa_json(p, contar_inscritos(db))


@router.put("/programas/{programa_id}/coordinador")
def cambiar_coordinador(programa_id: int, datos: CambioCoordinador,
                        admin: Usuario = Depends(requiere("ADMINISTRADOR")),
                        db: Session = Depends(get_db)):
    p = buscar_programa(db, admin, programa_id)
    nuevo = db.get(Usuario, datos.coordinador_id)
    if nuevo is None or nuevo.rol != "COORDINADOR" or not nuevo.activo:
        raise HTTPException(422, "Elige un coordinador activo.")
    p.coordinador = nuevo
    registrar(db, admin, "COORDINADOR_ASIGNADO", "programas", p.id,
              f"Asignó a {nuevo.nombre_completo} como coordinador de {p.nombre}")
    db.commit()
    return programa_json(p, contar_inscritos(db))


# ---------- Convocatorias ----------
def validar_convocatoria(db: Session, datos: ConvocatoriaDatos, excluir: int = 0):
    if db.scalar(select(Convocatoria.id).where(Convocatoria.programa_id == datos.programa_id,
                                               Convocatoria.nombre == datos.nombre,
                                               Convocatoria.id != excluir)):
        raise HTTPException(409, "El programa ya tiene una convocatoria con ese nombre.")


@router.post("/convocatorias", status_code=201)
def crear_convocatoria(datos: ConvocatoriaDatos, usuario: Usuario = Depends(gestor),
                       db: Session = Depends(get_db)):
    p = buscar_programa(db, usuario, datos.programa_id)
    validar_convocatoria(db, datos)
    c = Convocatoria(**datos.model_dump())
    db.add(c)
    db.flush()
    registrar(db, usuario, "CONVOCATORIA_CREADA", "convocatorias", c.id, f"Creó {c.nombre} en {p.nombre}")
    db.commit()
    return convocatoria_json(c, 0)


@router.put("/convocatorias/{convocatoria_id}")
def editar_convocatoria(convocatoria_id: int, datos: ConvocatoriaDatos,
                        usuario: Usuario = Depends(gestor), db: Session = Depends(get_db)):
    c = buscar_convocatoria(db, usuario, convocatoria_id)
    if datos.programa_id != c.programa_id:
        raise HTTPException(422, "Una convocatoria no se puede mover a otro programa.")
    validar_convocatoria(db, datos, c.id)
    for campo, valor in datos.model_dump().items():
        setattr(c, campo, valor)
    registrar(db, usuario, "CONVOCATORIA_EDITADA", "convocatorias", c.id,
              f"Editó {c.nombre}: del {c.fecha_inicio:%d/%m/%Y} al {c.fecha_cierre:%d/%m/%Y}, "
              f"avance mínimo {c.avance_minimo:g} %")
    db.commit()
    return convocatoria_json(c, contar_inscritos(db).get(c.id, 0))


@router.put("/convocatorias/{convocatoria_id}/cursos")
def asociar_cursos(convocatoria_id: int, datos: CursosDeConvocatoria,
                   usuario: Usuario = Depends(gestor), db: Session = Depends(get_db)):
    """Reemplaza la lista de cursos de la convocatoria."""
    c = buscar_convocatoria(db, usuario, convocatoria_id)
    nuevos = {x.curso_id: x.ponderacion for x in datos.cursos}
    if len(nuevos) != len(datos.cursos):
        raise HTTPException(422, "Hay un curso repetido.")
    if nuevos and abs(sum(nuevos.values()) - 100) > 0.01:
        raise HTTPException(422, f"Las ponderaciones deben sumar 100 %. Ahora suman {sum(nuevos.values()):g} %.")
    for curso_id in nuevos:
        buscar_curso(db, usuario, curso_id)

    # No se puede quitar un curso si ya hay entregas: se perdería parte del avance.
    quitados = [x.curso_id for x in c.cursos if x.curso_id not in nuevos]
    if quitados and db.scalar(select(Evidencia.id).join(Evidencia.actividad).join(Evidencia.inscripcion)
                              .where(Inscripcion.convocatoria_id == c.id,
                                     Actividad.curso_id.in_(quitados)).limit(1)):
        raise HTTPException(409, "No puedes quitar un curso que ya tiene evidencias entregadas.")

    actuales = {x.curso_id: x for x in c.cursos}
    for curso_id in quitados:
        c.cursos.remove(actuales[curso_id])
    for curso_id, peso in nuevos.items():
        if curso_id in actuales:
            actuales[curso_id].ponderacion = peso
        else:
            c.cursos.append(ConvocatoriaCurso(curso_id=curso_id, ponderacion=peso))
    db.flush()
    resumen = ", ".join(f"{x.curso.nombre if x.curso else x.curso_id} ({x.ponderacion:g} %)" for x in c.cursos)
    registrar(db, usuario, "CURSOS_ASOCIADOS", "convocatorias", c.id,
              f"Cursos de {c.nombre}: {resumen or 'ninguno'}")
    db.commit()
    db.refresh(c)
    return convocatoria_json(c, contar_inscritos(db).get(c.id, 0))


# ---------- Cursos ----------
def curso_json(c: Curso) -> dict:
    return {"id": c.id, "codigo": c.codigo, "nombre": c.nombre, "descripcion": c.descripcion,
            "horas": c.horas, "fecha_inicio": c.fecha_inicio, "fecha_fin": c.fecha_fin,
            "avance_minimo": c.avance_minimo, "requisitos": c.requisitos, "activo": c.activo,
            "suma_ponderacion": sum(a.ponderacion for a in c.actividades),
            "convocatorias": [f"{x.convocatoria.programa.nombre}, {x.convocatoria.nombre}"
                              for x in c.convocatorias],
            "actividades": [actividad_json(a) for a in c.actividades]}


def actividad_json(a: Actividad) -> dict:
    return {"id": a.id, "tipo": a.tipo, "nombre": a.nombre, "descripcion": a.descripcion,
            "ponderacion": a.ponderacion, "fecha_limite": a.fecha_limite, "obligatoria": a.obligatoria}


@router.get("/cursos")
def listar_cursos(usuario: Usuario = Depends(lector), db: Session = Depends(get_db)):
    q = select(Curso).order_by(Curso.fecha_inicio.desc(), Curso.nombre)
    if usuario.rol == "COORDINADOR":
        q = q.where(Curso.coordinador_id == usuario.id)
    return [curso_json(c) for c in db.scalars(q)]


@router.post("/cursos", status_code=201)
def crear_curso(datos: CursoDatos, usuario: Usuario = Depends(gestor), db: Session = Depends(get_db)):
    if db.scalar(select(Curso.id).where(Curso.codigo == datos.codigo)):
        raise HTTPException(409, "Ya existe un curso con ese código.")
    c = Curso(**datos.model_dump(), coordinador_id=usuario.id)
    db.add(c)
    db.flush()
    registrar(db, usuario, "CURSO_CREADO", "cursos", c.id, f"Creó el curso {c.nombre}")
    db.commit()
    return curso_json(c)


@router.put("/cursos/{curso_id}")
def editar_curso(curso_id: int, datos: CursoDatos, usuario: Usuario = Depends(gestor),
                 db: Session = Depends(get_db)):
    c = buscar_curso(db, usuario, curso_id)
    if db.scalar(select(Curso.id).where(Curso.codigo == datos.codigo, Curso.id != c.id)):
        raise HTTPException(409, "Ya existe un curso con ese código.")
    if any(not datos.fecha_inicio <= a.fecha_limite <= datos.fecha_fin for a in c.actividades):
        raise HTTPException(422, "Hay actividades con fecha límite fuera de las nuevas fechas del curso.")
    for campo, valor in datos.model_dump().items():
        setattr(c, campo, valor)
    registrar(db, usuario, "CURSO_EDITADO", "cursos", c.id, f"Editó el curso {c.nombre}")
    db.commit()
    return curso_json(c)


# ---------- Actividades y proyectos ----------
def validar_actividad(curso: Curso, datos: ActividadDatos, excluir: int = 0):
    otras = sum(a.ponderacion for a in curso.actividades if a.id != excluir)
    if otras + datos.ponderacion > 100.01:
        raise HTTPException(422, f"Las actividades del curso no pueden sumar más de 100 %. "
                                 f"Te quedan {100 - otras:g} % disponibles.")
    if not curso.fecha_inicio <= datos.fecha_limite <= curso.fecha_fin:
        raise HTTPException(422, f"La fecha límite debe estar entre el {curso.fecha_inicio:%d/%m/%Y} "
                                 f"y el {curso.fecha_fin:%d/%m/%Y}, que son las fechas del curso.")


@router.post("/cursos/{curso_id}/actividades", status_code=201)
def crear_actividad(curso_id: int, datos: ActividadDatos, usuario: Usuario = Depends(gestor),
                    db: Session = Depends(get_db)):
    c = buscar_curso(db, usuario, curso_id)
    validar_actividad(c, datos)
    a = Actividad(**datos.model_dump(), curso_id=c.id)
    db.add(a)
    db.flush()
    registrar(db, usuario, "ACTIVIDAD_CREADA", "actividades", a.id,
              f"Creó «{a.nombre}» en {c.nombre}, {a.ponderacion:g} %, límite {a.fecha_limite:%d/%m/%Y}")
    db.commit()
    return actividad_json(a)


def buscar_actividad(db: Session, usuario: Usuario, actividad_id: int) -> Actividad:
    a = db.get(Actividad, actividad_id)
    if a is None:
        raise HTTPException(404, "No se encontró la actividad.")
    buscar_curso(db, usuario, a.curso_id)
    return a


@router.put("/actividades/{actividad_id}")
def editar_actividad(actividad_id: int, datos: ActividadDatos, usuario: Usuario = Depends(gestor),
                     db: Session = Depends(get_db)):
    a = buscar_actividad(db, usuario, actividad_id)
    validar_actividad(a.curso, datos, a.id)
    antes = a.fecha_limite
    for campo, valor in datos.model_dump().items():
        setattr(a, campo, valor)
    cambio = "" if antes == a.fecha_limite else f", límite {antes:%d/%m/%Y} → {a.fecha_limite:%d/%m/%Y}"
    registrar(db, usuario, "ACTIVIDAD_EDITADA", "actividades", a.id, f"Editó «{a.nombre}»{cambio}")
    db.commit()
    return actividad_json(a)


@router.delete("/actividades/{actividad_id}", status_code=204)
def borrar_actividad(actividad_id: int, usuario: Usuario = Depends(gestor), db: Session = Depends(get_db)):
    a = buscar_actividad(db, usuario, actividad_id)
    if db.scalar(select(Evidencia.id).where(Evidencia.actividad_id == a.id).limit(1)):
        raise HTTPException(409, "No se puede eliminar: ya tiene evidencias entregadas.")
    registrar(db, usuario, "ACTIVIDAD_ELIMINADA", "actividades", a.id, f"Eliminó «{a.nombre}» de {a.curso.nombre}")
    db.delete(a)
    db.commit()
