"""Convierte los registros de la base en los diccionarios JSON que recibe el frontend."""
from ..models import Evidencia, Inscripcion, Seguimiento, Usuario


def usuario_json(u: Usuario) -> dict:
    return {"id": u.id, "nombres": u.nombres, "apellidos": u.apellidos, "nombre": u.nombre_completo,
            "email": u.email, "rol": u.rol, "activo": u.activo, "ultimo_acceso": u.ultimo_acceso,
            "creado_en": u.creado_en}


def perfil_json(u: Usuario) -> dict:
    p = u.postulante
    return {"nombres": u.nombres, "apellidos": u.apellidos, "email": u.email,
            "identificacion": p.identificacion, "telefono": p.telefono, "ciudad": p.ciudad,
            "direccion": p.direccion, "titulo_grado": p.titulo_grado, "universidad": p.universidad}


def inscripcion_json(i: Inscripcion, r: dict) -> dict:
    """Resumen de una fila: se usa en el listado y en la matriz consolidada."""
    return {
        "id": i.id, "postulante": i.postulante.usuario.nombre_completo,
        "email": i.postulante.usuario.email,
        "programa_id": i.convocatoria.programa_id, "programa": i.convocatoria.programa.nombre,
        "convocatoria_id": i.convocatoria_id, "convocatoria": i.convocatoria.nombre,
        "fecha_inicio": i.convocatoria.fecha_inicio, "fecha_cierre": i.convocatoria.fecha_cierre,
        "avance_minimo": i.convocatoria.avance_minimo,
        "fecha_inscripcion": i.fecha_inscripcion,
        "tutor_id": i.tutor_id, "tutor": i.tutor.nombre_completo if i.tutor else None,
        "estado": i.estado, "avance": r["avance"], "cumplimiento": r["cumplimiento"],
        "dias": r["dias"], "pendientes": r["pendientes"], "riesgo": r["riesgo"],
        "motivos": r["motivos"], "seguimientos": len(i.seguimientos),
    }


def evidencia_json(e: Evidencia) -> dict:
    return {"id": e.id, "version": e.version, "archivo": e.archivo_nombre,
            "tamano": e.archivo_tamano, "comentario": e.comentario, "fecha_carga": e.fecha_carga,
            "estado": e.estado, "observaciones": e.observaciones,
            "revisor": e.revisor.nombre_completo if e.revisor else None,
            "fecha_revision": e.fecha_revision}


def seguimiento_json(s: Seguimiento, interno: bool = True) -> dict:
    datos = {"id": s.id, "numero": s.numero, "fecha_hora": s.fecha_hora,
             "tutor": s.tutor.nombre_completo, "tipo_contacto": s.tipo_contacto,
             "resultado": s.resultado, "compromisos": s.compromisos,
             "recomendaciones": s.recomendaciones, "proxima_accion": s.proxima_accion,
             "fecha_proxima": s.fecha_proxima, "respuesta_postulante": s.respuesta_postulante,
             "fecha_respuesta": s.fecha_respuesta, "estado_caso": s.estado_caso,
             "archivo": s.archivo_nombre}
    if interno:     # las observaciones son notas del equipo: el postulante no las recibe
        datos["observaciones"] = s.observaciones
    return datos


def ficha_json(i: Inscripcion, r: dict, interno: bool = True) -> dict:
    """Ficha completa de un postulante."""
    ficha = inscripcion_json(i, r)
    ficha["perfil"] = perfil_json(i.postulante.usuario)
    ficha["requisitos"] = i.convocatoria.requisitos
    ficha["cursos"] = [{"id": c["curso"].id, "nombre": c["curso"].nombre, "peso": c["peso"],
                        "avance": c["avance"], "avance_minimo": c["curso"].avance_minimo,
                        "requisitos": c["curso"].requisitos, "aprobado": c["aprobado"]}
                       for c in r["cursos"]]
    ficha["actividades"] = [{
        "id": f["actividad"].id, "curso_id": f["curso"].id, "curso": f["curso"].nombre,
        "tipo": f["actividad"].tipo, "nombre": f["actividad"].nombre,
        "descripcion": f["actividad"].descripcion, "ponderacion": f["actividad"].ponderacion,
        "obligatoria": f["actividad"].obligatoria, "fecha_limite": f["actividad"].fecha_limite,
        "dias": f["dias"], "estado": f["estado"], "plazo": f["plazo"],
        "evidencias": [evidencia_json(e) for e in f["evidencias"]],
    } for f in r["filas"]]
    ficha["detalle_seguimientos"] = [seguimiento_json(s, interno) for s in i.seguimientos]
    return ficha
