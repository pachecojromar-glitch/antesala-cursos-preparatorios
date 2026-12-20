"""Datos de prueba. Todas las personas son ficticias y las fechas se calculan desde hoy,
así siempre hay plazos vencidos, plazos próximos (1, 3, 5, 10 y 15 días) y casos de cada riesgo.

Para volver a empezar: python -m app.datos_prueba   (borra todo y lo crea otra vez)
"""
from datetime import datetime, time, timedelta
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy.orm import Session

from .fechas import hoy
from .models import (Actividad, Convocatoria, ConvocatoriaCurso, Curso, Evidencia, Inscripcion,
                     Postulante, Programa, Seguimiento, Usuario)
from .seguridad import cifrar_clave
from .services.archivos import guardar_bytes
from .services.auditoria import registrar

CLAVE_DEMO = "Demo1234"


def momento(dias: int, hora: int = 10, minuto: int = 0) -> datetime:
    """momento(-5) es hace cinco días a las 10:00."""
    return datetime.combine(hoy() + timedelta(days=dias), time(hora, minuto))


def pdf_de_ejemplo(titulo: str, autor: str) -> bytes:
    salida = BytesIO()
    c = Canvas(salida, pagesize=A4)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(70, 760, titulo)
    c.setFont("Helvetica", 12)
    c.drawString(70, 730, f"Entrega de {autor}")
    c.drawString(70, 700, "Documento de prueba. No es un certificado real.")
    c.save()
    return salida.getvalue()


# Postulante, programa, tutor, último acceso, entregas y seguimientos.
#   entregas: {actividad: (día de carga, estado, observación)}
#   seguimientos: (día, medio, resultado, observaciones, compromisos, respuesta, caso)
A, P, R = "APROBADA", "PENDIENTE", "RECHAZADA"
CASOS = [
    ("Camila", "Andrade Ríos", "MTD", 0, -1,
     {"prog1": (-25, A, ""), "est1": (-16, A, "Buen puntaje"), "prog2": (-2, A, "")},
     [(-18, "VIDEOCONFERENCIA", "EFECTIVO", "Va al día con los dos cursos.", "Entregar algoritmos esta semana",
       "Sí, la entrego antes del viernes", "CERRADO")]),
    ("Mateo", "Cevallos Lara", "MTD", 0, -2,
     {"prog1": (-22, A, ""), "est1": (-12, A, "")},
     [(-9, "WHATSAPP", "EFECTIVO", "Tiene dudas con los ejercicios de algoritmos.",
       "Revisar la guía y enviar un avance", "Gracias, la reviso hoy", "EN_SEGUIMIENTO")]),
    ("Daniela", "Paredes Solís", "MTD", 0, -19,
     {"prog1": (-21, A, "")},
     [(-10, "LLAMADA", "SIN_RESPUESTA", "No contestó. Se dejó mensaje de voz.", "", "", "ABIERTO"),
      (-6, "CORREO", "SIN_RESPUESTA", "Se envió correo por la entrega vencida de Estadística.", "", "", "ABIERTO")]),
    ("Andrés", "Villacís Mora", "MTD", 1, 0,
     {"prog1": (-23, A, ""), "est1": (-14, A, ""), "prog2": (-1, P, "")}, []),
    ("Sofía", "Guerrero Pinto", "MTD", 1, -3,
     {"prog1": (-18, A, "Entregó tarde, se acepta"), "est1": (-13, A, ""), "prog2": (-4, R, "Falta el diagrama de flujo del ejercicio 3")},
     [(-4, "CORREO", "EFECTIVO", "Se explicó por qué se rechazó la entrega de algoritmos.",
       "Corregir y volver a cargar", "Entendido, la corrijo", "EN_SEGUIMIENTO")]),
    ("Julián", "Robles Vega", "MCS", 1, -1,
     {"prog1": (-24, A, ""), "red1": (-8, A, ""), "prog2": (-3, A, ""), "red2": (-1, P, "")},
     [(-15, "PRESENCIAL", "EFECTIVO", "Reunión de inicio. Tiene experiencia previa en redes.",
       "Adelantar el proyecto de red", "De acuerdo", "CERRADO")]),
    ("Valentina", "Ortiz Salas", "MCS", 1, -8,
     {"prog1": (-20, A, "")},
     [(-4, "LLAMADA", "REPROGRAMADO", "Pidió que la llamen el lunes.", "", "", "ABIERTO")]),
    ("Esteban", "Naranjo Cruz", "MCS", 2, -2,
     {"prog1": (-21, A, ""), "red1": (-6, A, ""), "prog2": (-1, P, "")}, []),
    ("Gabriela", "Moncayo Luna", "MCS", 2, -24, {},
     [(-16, "WHATSAPP", "SIN_RESPUESTA", "Mensaje entregado, sin respuesta.", "", "", "ABIERTO"),
      (-11, "LLAMADA", "SIN_RESPUESTA", "Teléfono apagado.", "", "", "ABIERTO"),
      (-5, "CORREO", "SIN_RESPUESTA", "Último aviso antes de informar al coordinador.", "", "", "ABIERTO")]),
    ("Nicolás", "Freire Bravo", "MGP", 2, -4,
     {"red_aca1": (-30, A, ""), "red_aca2": (-12, A, "Muy buen estado del arte"), "fin1": (-20, A, ""), "fin2": (-5, A, "Caso completo")},
     [(-21, "VIDEOCONFERENCIA", "EFECTIVO", "Quiere terminar antes del cierre.", "Entregar todo en tres semanas",
       "Me comprometo", "CERRADO")]),
    ("Paula", "Salazar Vera", "MGP", 2, 0,
     {"red_aca1": (-17, A, ""), "fin1": (-9, A, ""), "red_aca2": (-1, P, "")}, []),
    ("Ricardo", "Benítez Jara", "MGP", 0, -3,
     {"red_aca1": (-16, A, ""), "fin1": (-10, A, "")},
     [(-3, "WHATSAPP", "EFECTIVO", "Está escribiendo el estado del arte.", "Cargarlo antes del límite",
       "Lo subo mañana", "EN_SEGUIMIENTO")]),
    ("Lucía", "Espinosa Rey", "MGP", 0, -6,
     {"red_aca1": (-11, A, "Entrega fuera de plazo")}, []),
    ("Tomás", "Aguirre Peña", "MGP", None, -1, {"red_aca1": (-19, A, ""), "fin1": (-11, A, "")}, []),
]

# clave: (curso, tipo, nombre, peso, días hasta la fecha límite)
ACTIVIDADES = {
    "prog1": ("PROG", "ACTIVIDAD", "Certificado de introducción a Python", 30, -20),
    "prog2": ("PROG", "ACTIVIDAD", "Ejercicios de algoritmos", 30, 3),
    "prog3": ("PROG", "PROYECTO", "Proyecto de aplicación de consola", 40, 15),
    "est1": ("ESTA", "ACTIVIDAD", "Certificado de estadística descriptiva", 40, -12),
    "est2": ("ESTA", "PROYECTO", "Informe de análisis de datos", 60, 10),
    "red1": ("REDE", "ACTIVIDAD", "Certificado de fundamentos de redes", 50, -5),
    "red2": ("REDE", "PROYECTO", "Diseño de una red segura", 50, 5),
    "red_aca1": ("REDA", "ACTIVIDAD", "Ensayo académico", 40, -15),
    "red_aca2": ("REDA", "PROYECTO", "Estado del arte", 60, 1),
    "fin1": ("FINA", "ACTIVIDAD", "Certificado de finanzas básicas", 50, -8),
    "fin2": ("FINA", "PROYECTO", "Caso práctico de presupuesto", 50, 10),
}


def cargar(db: Session) -> None:
    clave = cifrar_clave(CLAVE_DEMO)

    def persona(nombres, apellidos, email, rol, acceso=0):
        u = Usuario(nombres=nombres, apellidos=apellidos, email=email, rol=rol, clave_hash=clave,
                    creado_en=momento(-60), ultimo_acceso=momento(acceso, 8))
        db.add(u)
        return u

    admin = persona("Elena", "Figueroa", "admin@demo.local", "ADMINISTRADOR")
    coord1 = persona("Marcos", "Ibarra", "coordinador@demo.local", "COORDINADOR")
    coord2 = persona("Rosa", "Quintana", "coordinador2@demo.local", "COORDINADOR")
    tutores = [persona("Patricio", "Luna", "tutor@demo.local", "TUTOR"),
               persona("Carla", "Mendoza", "tutor2@demo.local", "TUTOR"),
               persona("Iván", "Soria", "tutor3@demo.local", "TUTOR")]
    db.flush()
    for u in (coord1, coord2, *tutores):
        registrar(db, admin, "USUARIO_CREADO", "usuarios", u.id, f"Creó a {u.email} como {u.rol}", fecha=momento(-59))

    # ---------- Cursos y actividades ----------
    def curso(codigo, nombre, coord, horas, descripcion):
        c = Curso(codigo=codigo, nombre=nombre, coordinador_id=coord.id, horas=horas, descripcion=descripcion,
                  fecha_inicio=hoy() - timedelta(days=45), fecha_fin=hoy() + timedelta(days=30), avance_minimo=70,
                  requisitos="Aprobar todas las actividades obligatorias y alcanzar 70 %.")
        db.add(c)
        db.flush()
        registrar(db, coord, "CURSO_CREADO", "cursos", c.id, f"Creó el curso {nombre}", fecha=momento(-55))
        return c

    cursos = {
        "PROG": curso("PROG-01", "Fundamentos de programación", coord1, 40, "Lógica, algoritmos y Python."),
        "ESTA": curso("ESTA-01", "Estadística aplicada", coord1, 30, "Análisis descriptivo de datos."),
        "REDE": curso("REDE-01", "Redes y sistemas operativos", coord1, 40, "Base técnica para ciberseguridad."),
        "REDA": curso("REDA-01", "Redacción académica", coord2, 20, "Ensayo, citas y estado del arte."),
        "FINA": curso("FINA-01", "Fundamentos de finanzas", coord2, 30, "Presupuesto y evaluación de proyectos."),
    }
    actividades = {}
    for k, (cod, tipo, nombre, peso, dias) in ACTIVIDADES.items():
        actividades[k] = Actividad(curso=cursos[cod], tipo=tipo, nombre=nombre, ponderacion=peso,
                                   fecha_limite=hoy() + timedelta(days=dias), creado_en=momento(-50),
                                   descripcion="Sube el archivo en PDF o el proyecto en ZIP.")
        db.add(actividades[k])

    # ---------- Programas y convocatorias ----------
    def programa(codigo, nombre, coord, pesos, descripcion):
        p = Programa(codigo=codigo, nombre=nombre, coordinador_id=coord.id, descripcion=descripcion,
                     requisitos="Aprobar los cursos preparatorios antes del cierre de la convocatoria.",
                     creado_en=momento(-58))
        c = Convocatoria(programa=p, nombre="Primera cohorte", fecha_inicio=hoy() - timedelta(days=45),
                         fecha_cierre=hoy() + timedelta(days=45), avance_minimo=80,
                         requisitos="Alcanzar 80 % de avance total y aprobar cada curso.")
        c.cursos = [ConvocatoriaCurso(curso=cursos[x], ponderacion=peso) for x, peso in pesos.items()]
        db.add_all([p, c])
        db.flush()
        registrar(db, coord, "PROGRAMA_CREADO", "programas", p.id, f"Creó el programa {nombre}", fecha=momento(-58))
        registrar(db, coord, "CONVOCATORIA_CREADA", "convocatorias", c.id, f"Creó {c.nombre} en {nombre}",
                  fecha=momento(-54))
        return c

    convocatorias = {
        "MTD": programa("MTD", "Maestría en Transformación Digital", coord1, {"PROG": 50, "ESTA": 50},
                        "Dirección de proyectos tecnológicos en las organizaciones."),
        "MCS": programa("MCS", "Maestría en Ciberseguridad", coord1, {"PROG": 40, "REDE": 60},
                        "Protección de sistemas, redes e información."),
        "MGP": programa("MGP", "Maestría en Gestión de Proyectos", coord2, {"REDA": 50, "FINA": 50},
                        "Planificación, ejecución y control de proyectos."),
    }
    db.add(Convocatoria(programa=convocatorias["MTD"].programa, nombre="Segunda cohorte",
                        fecha_inicio=hoy() + timedelta(days=60), fecha_cierre=hoy() + timedelta(days=150),
                        avance_minimo=80))

    # ---------- Postulantes ----------
    ciudades = ["Quito", "Guayaquil", "Cuenca", "Machala", "Loja", "Ambato"]
    for n, (nombres, apellidos, cod, tutor, acceso, entregas, seguimientos) in enumerate(CASOS, 1):
        email = "postulante@demo.local" if n == 2 else f"postulante{n}@demo.local"
        u = persona(nombres, apellidos, email, "POSTULANTE", acceso)
        u.postulante = Postulante(identificacion=f"DEMO-{n:04d}", telefono=f"+593 00 000 {n:04d}",
                                  ciudad=ciudades[n % 6], direccion="Dirección de prueba",
                                  titulo_grado="Ingeniería (dato de prueba)", universidad="Universidad de prueba")
        u.creado_en = momento(-42 + n % 4, 9)
        conv = convocatorias[cod]
        insc = Inscripcion(postulante=u.postulante, convocatoria=conv, tutor=tutores[tutor] if tutor is not None else None,
                           fecha_inscripcion=momento(-40 + n % 4, 11))
        db.add(insc)
        db.flush()
        coord = conv.programa.coordinador
        registrar(db, u, "REGISTRO", "usuarios", u.id, "Creó su cuenta de postulante", insc.id, u.creado_en)
        registrar(db, u, "INSCRIPCION", "inscripciones", insc.id,
                  f"Se inscribió en {conv.programa.nombre}, {conv.nombre}", insc.id, insc.fecha_inscripcion)
        if insc.tutor:
            registrar(db, coord, "TUTOR_ASIGNADO", "inscripciones", insc.id,
                      f"Tutor: sin tutor → {insc.tutor.nombre_completo}", insc.id, momento(-35, 9))

        for k, (dia, estado, obs) in entregas.items():
            act = actividades[k]
            g = guardar_bytes(pdf_de_ejemplo(act.nombre, u.nombre_completo), f"{k}_{apellidos.split()[0].lower()}.pdf", ".pdf")
            ev = Evidencia(inscripcion=insc, actividad=act, archivo_nombre=g["nombre"], archivo_guardado=g["guardado"],
                           archivo_tamano=g["tamano"], archivo_sha256=g["sha256"], estado=estado,
                           fecha_carga=momento(dia, 15, 20))
            db.add(ev)
            db.flush()
            registrar(db, u, "EVIDENCIA_CARGADA", "evidencias", ev.id,
                      f"Entregó {ev.archivo_nombre} en «{act.nombre}» (versión 1)", insc.id, ev.fecha_carga)
            if estado != "PENDIENTE":
                ev.revisor = insc.tutor or coord
                ev.observaciones = obs or None
                ev.fecha_revision = momento(dia, 18, 5)
                registrar(db, ev.revisor, f"EVIDENCIA_{estado}", "evidencias", ev.id,
                          f"{'Aprobó' if estado == A else 'Rechazó'} «{act.nombre}»"
                          + (f". Observaciones: {obs}" if obs else ""), insc.id, ev.fecha_revision)

        for num, (dia, medio, resultado, obs, compromiso, respuesta, caso) in enumerate(seguimientos, 1):
            s = Seguimiento(inscripcion=insc, numero=num, fecha_hora=momento(dia, 11, 30), tutor=insc.tutor,
                            tipo_contacto=medio, resultado=resultado, observaciones=obs, compromisos=compromiso or None,
                            recomendaciones="Revisar los plazos cada semana" if compromiso else None,
                            proxima_accion="Volver a contactar" if resultado != "EFECTIVO" else "Revisar el avance",
                            respuesta_postulante=respuesta or None,
                            fecha_respuesta=momento(dia, 11, 45) if respuesta else None, estado_caso=caso)
            db.add(s)
            db.flush()
            registrar(db, insc.tutor, "SEGUIMIENTO", "seguimientos", s.id,
                      f"Seguimiento n.º {num} por {medio.lower()}, resultado {resultado.lower().replace('_', ' ')}. {obs}",
                      insc.id, s.fecha_hora)

        if nombres == "Nicolás":     # completó todas sus actividades
            insc.estado = "APROBADO"
            registrar(db, None, "CAMBIO_ESTADO", "inscripciones", insc.id,
                      "Estado: En proceso → Aprobado. Motivo: cumplió los requisitos de todos sus cursos",
                      insc.id, momento(-5, 18, 5))
    db.commit()


if __name__ == "__main__":
    from . import config
    from .database import Base, SessionLocal, engine
    from .services.parametros import crear_parametros

    Base.metadata.drop_all(engine)
    for carpeta in (config.CARPETA_ARCHIVOS, config.CARPETA_CORREOS):
        for archivo in carpeta.iterdir():
            archivo.unlink()
    Base.metadata.create_all(engine)
    with SessionLocal() as sesion:
        crear_parametros(sesion)
        cargar(sesion)
    print(f"Datos de prueba listos. Contraseña de todas las cuentas: {CLAVE_DEMO}")
