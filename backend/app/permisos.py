"""Alcance de los datos: qué registros puede ver cada usuario.

El rol dice QUÉ puede hacer (seguridad.requiere) y este archivo dice SOBRE QUÉ DATOS.
 - Administrador: todo.
 - Coordinador: los programas y cursos que tiene a su cargo.
 - Tutor: los postulantes que tiene asignados.
 - Postulante: solo lo suyo.
"""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from .models import (Convocatoria, ConvocatoriaCurso, Curso, Inscripcion, Postulante, Programa,
                     Usuario)


def consulta_inscripciones(usuario: Usuario):
    q = (select(Inscripcion)
         .join(Inscripcion.convocatoria).join(Convocatoria.programa).join(Inscripcion.postulante)
         .options(
             joinedload(Inscripcion.postulante).joinedload(Postulante.usuario),
             joinedload(Inscripcion.tutor),
             joinedload(Inscripcion.convocatoria).joinedload(Convocatoria.programa),
             joinedload(Inscripcion.convocatoria).selectinload(Convocatoria.cursos)
             .joinedload(ConvocatoriaCurso.curso).selectinload(Curso.actividades),
             selectinload(Inscripcion.evidencias),
             selectinload(Inscripcion.seguimientos))
         .order_by(Inscripcion.id))
    if usuario.rol == "COORDINADOR":
        q = q.where(Programa.coordinador_id == usuario.id)
    elif usuario.rol == "TUTOR":
        q = q.where(Inscripcion.tutor_id == usuario.id)
    elif usuario.rol == "POSTULANTE":
        q = q.where(Postulante.usuario_id == usuario.id)
    return q


def buscar_inscripcion(db: Session, usuario: Usuario, inscripcion_id: int) -> Inscripcion:
    """Devuelve 404 (y no 403) para no revelar que el registro existe."""
    q = consulta_inscripciones(usuario).where(Inscripcion.id == inscripcion_id)
    inscripcion = db.scalars(q).unique().first()
    if inscripcion is None:
        raise HTTPException(404, "No se encontró la inscripción.")
    return inscripcion


def buscar_programa(db: Session, usuario: Usuario, programa_id: int) -> Programa:
    programa = db.get(Programa, programa_id)
    if programa is None or (usuario.rol != "ADMINISTRADOR"
                            and programa.coordinador_id != usuario.id):
        raise HTTPException(404, "No se encontró el programa.")
    return programa


def buscar_convocatoria(db: Session, usuario: Usuario, convocatoria_id: int) -> Convocatoria:
    convocatoria = db.get(Convocatoria, convocatoria_id)
    if convocatoria is None:
        raise HTTPException(404, "No se encontró la convocatoria.")
    buscar_programa(db, usuario, convocatoria.programa_id)
    return convocatoria


def buscar_curso(db: Session, usuario: Usuario, curso_id: int) -> Curso:
    curso = db.get(Curso, curso_id)
    if curso is None or (usuario.rol != "ADMINISTRADOR" and curso.coordinador_id != usuario.id):
        raise HTTPException(404, "No se encontró el curso.")
    return curso
