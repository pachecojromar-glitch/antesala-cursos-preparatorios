"""Reportes PDF (ReportLab) y Excel (openpyxl). Se arman en el momento con los datos de la base."""
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..fechas import ahora

TINTA = "#16324F"
COLOR_RIESGO = {"ALTO": "#F9D9D9", "MEDIO": "#FDEFC8", "BAJO": "#D8F0DC"}
TEXTOS = {
    "EN_PROCESO": "En proceso", "APROBADO": "Aprobado", "NO_APROBADO": "No aprobado", "RETIRADO": "Retirado",
    "ALTO": "Alto", "MEDIO": "Medio", "BAJO": "Bajo", "NO_APLICA": "No aplica",
    "APROBADA": "Aprobada", "EN_REVISION": "En revisión", "PENDIENTE": "Pendiente", "RECHAZADA": "Rechazada",
    "VENCIDA": "Vencida", "LLAMADA": "Llamada telefónica", "CORREO": "Correo electrónico",
    "WHATSAPP": "WhatsApp", "VIDEOCONFERENCIA": "Videoconferencia", "PRESENCIAL": "Reunión presencial",
    "EFECTIVO": "Contacto efectivo", "SIN_RESPUESTA": "Sin respuesta", "REPROGRAMADO": "Reprogramado",
    "ABIERTO": "Abierto", "EN_SEGUIMIENTO": "En seguimiento", "CERRADO": "Cerrado",
}


def texto(valor) -> str:
    return TEXTOS.get(valor, valor) if valor not in (None, "") else "-"


def porcentaje(valor) -> str:
    return "Sin plazos aún" if valor is None else f"{valor:g} %"


def dias_texto(dias) -> str:
    if dias is None:
        return "-"
    return f"{-dias} de atraso" if dias < 0 else str(dias)


# ---------- Contenido común a los dos formatos ----------
COLUMNAS_MATRIZ = ["Postulante", "Programa", "Fecha de inscripción", "Avance (%)", "Días pendientes",
                   "Tutor asignado", "N.º de seguimientos", "Estado", "Nivel de riesgo"]
COLUMNAS_TRAZA = ["Postulante", "N.º", "Fecha", "Responsable", "Tipo de contacto", "Acción realizada",
                  "Resultado", "Respuesta del postulante", "Próxima acción", "Estado final"]
COLUMNAS_ACCIONES = ["Fecha", "Postulante", "Usuario", "Acción", "Detalle", "Registro de origen"]


def filas_matriz(datos):
    return [[i.postulante.usuario.nombre_completo, i.convocatoria.programa.nombre, i.fecha_inscripcion,
             r["avance"], r["dias"], i.tutor.nombre_completo if i.tutor else "Sin asignar",
             len(i.seguimientos), texto(i.estado), texto(r["riesgo"])] for i, r in datos]


def filas_traza(seguimientos, nombres):
    filas = []
    for s in seguimientos:
        accion = s.observaciones + (f"\nCompromisos: {s.compromisos}" if s.compromisos else "")
        proxima = " ".join(filter(None, [s.proxima_accion, s.fecha_proxima and f"({s.fecha_proxima:%d/%m/%Y})"]))
        filas.append([nombres[s.inscripcion_id], s.numero, s.fecha_hora, s.tutor.nombre_completo,
                      texto(s.tipo_contacto), accion, texto(s.resultado), texto(s.respuesta_postulante),
                      proxima or "-", texto(s.estado_caso)])
    return filas


def filas_acciones(acciones, nombres):
    return [[b.fecha_hora, nombres[b.inscripcion_id], b.usuario.nombre_completo if b.usuario else "Sistema",
             b.accion.replace("_", " ").replace("CION", "CIÓN").capitalize(), b.detalle,
             f"bitacora #{b.id} ({b.entidad}{f' #{b.entidad_id}' if b.entidad_id else ''})"] for b in acciones]


def origen(usuario, filtros, tablas, total):
    """Datos que permiten saber de dónde salió el reporte."""
    return [("Generado el", f"{ahora():%d/%m/%Y %H:%M}"),
            ("Generado por", f"{usuario.nombre_completo} ({usuario.email})"),
            ("Alcance", {"ADMINISTRADOR": "Todos los programas", "COORDINADOR": "Programas a su cargo",
                         "TUTOR": "Postulantes asignados"}[usuario.rol]),
            ("Filtros", filtros), ("Tablas de origen", tablas), ("Filas", str(total))]


# ---------- Excel ----------
def hoja(libro, titulo, columnas, filas, anchos):
    h = libro.create_sheet(titulo)
    h.append(columnas)
    for celda in h[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=TINTA[1:])
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    for fila in filas:
        h.append(fila)
        for celda in h[h.max_row]:
            celda.alignment = Alignment(vertical="top", wrap_text=True)
            if hasattr(celda.value, "year"):
                celda.number_format = "dd/mm/yyyy hh:mm"
            elif isinstance(celda.value, (int, float)):
                celda.alignment = Alignment(vertical="top", horizontal="center")
            elif isinstance(celda.value, str):
                # Todo texto se guarda como texto: si alguien escribe "=1+1" no se ejecuta como fórmula.
                celda.data_type = "s"
    for n, ancho in enumerate(anchos, 1):
        h.column_dimensions[get_column_letter(n)].width = ancho
    h.freeze_panes = "B2"
    h.auto_filter.ref = h.dimensions
    h.page_setup.orientation = "landscape"
    h.page_setup.fitToHeight = 0
    h.sheet_properties.pageSetUpPr.fitToPage = True
    return h


def cerrar_excel(libro, info) -> bytes:
    h = libro.create_sheet("Origen de los datos")
    for nombre, valor in info:
        h.append([nombre, valor])
        h.cell(h.max_row, 1).font = Font(bold=True)
        h.cell(h.max_row, 2).data_type = "s"
        h.cell(h.max_row, 2).alignment = Alignment(wrap_text=True, vertical="top")
    h.column_dimensions["A"].width, h.column_dimensions["B"].width = 20, 80
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def libro_nuevo():
    libro = Workbook()
    libro.remove(libro.active)
    return libro


# ---------- PDF ----------
NORMAL = ParagraphStyle("normal", fontName="Helvetica", fontSize=9, leading=12)
CELDA = ParagraphStyle("celda", parent=NORMAL, fontSize=7.5, leading=9.5)
CABECERA = ParagraphStyle("cabecera", parent=CELDA, fontName="Helvetica-Bold", textColor=colors.white)
TITULO = ParagraphStyle("titulo", parent=NORMAL, fontName="Helvetica-Bold", fontSize=16, leading=20,
                        textColor=TINTA, spaceAfter=4)
SECCION = ParagraphStyle("seccion", parent=NORMAL, fontName="Helvetica-Bold", fontSize=11.5, leading=15,
                         textColor=TINTA, spaceBefore=12, spaceAfter=5, keepWithNext=1)


def celda(valor, estilo=CELDA):
    if hasattr(valor, "hour"):
        valor = f"{valor:%d/%m/%Y %H:%M}"
    elif hasattr(valor, "year"):
        valor = f"{valor:%d/%m/%Y}"
    return Paragraph(escape(str(valor if valor not in (None, "") else "-")).replace("\n", "<br/>"), estilo)


def tabla(columnas, filas, anchos, riesgo_en=None):
    t = Table([[celda(c, CABECERA) for c in columnas]] + [[celda(v) for v in f] for f in filas],
              colWidths=[a * cm for a in anchos], repeatRows=1, splitInRow=1)
    estilo = [("BACKGROUND", (0, 0), (-1, 0), TINTA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LINEBELOW", (0, 1), (-1, -1), 0.4, "#C9D1DA"),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if riesgo_en is not None:
        for n, f in enumerate(filas, 1):
            color = COLOR_RIESGO.get(str(f[riesgo_en]).upper())
            if color:
                estilo.append(("BACKGROUND", (riesgo_en, n), (riesgo_en, n), color))
    t.setStyle(TableStyle(estilo))
    return t


def datos_en_pares(pares, anchos=(4.2, 12.8)):
    t = Table([[celda(a, ParagraphStyle("b", parent=NORMAL, fontName="Helvetica-Bold")), celda(b, NORMAL)]
               for a, b in pares], colWidths=[a * cm for a in anchos], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
    return t


def armar_pdf(titulo, partes, pagina=A4) -> bytes:
    def pie(lienzo, doc):
        lienzo.setFont("Helvetica", 7.5)
        lienzo.setFillColor("#5B6773")
        lienzo.drawString(1.8 * cm, 1 * cm, f"Antesala, cursos preparatorios de maestría. {titulo}")
        lienzo.drawRightString(pagina[0] - 1.8 * cm, 1 * cm, f"Página {doc.page}")

    salida = BytesIO()
    SimpleDocTemplate(salida, pagesize=pagina, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm,
                      bottomMargin=1.8 * cm, title=titulo, author="Antesala").build(
        [Paragraph(titulo, TITULO)] + partes, onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()


def vacio(mensaje):
    return Paragraph(mensaje, NORMAL)


# ---------- Los tres reportes ----------
def pdf_individual(insc, r, usuario) -> bytes:
    u, p, c = insc.postulante.usuario, insc.postulante, insc.convocatoria
    partes = [
        Paragraph("Datos personales", SECCION),
        datos_en_pares([("Nombre", u.nombre_completo), ("Identificación", p.identificacion), ("Correo", u.email),
                        ("Teléfono", p.telefono), ("Ciudad", p.ciudad), ("Dirección", p.direccion),
                        ("Título de grado", p.titulo_grado), ("Universidad", p.universidad)]),
        Paragraph("Programa de maestría y estado actual", SECCION),
        datos_en_pares([("Programa", c.programa.nombre),
                        ("Convocatoria", f"{c.nombre}, del {c.fecha_inicio:%d/%m/%Y} al {c.fecha_cierre:%d/%m/%Y}"),
                        ("Inscripción", insc.fecha_inscripcion),
                        ("Tutor", insc.tutor.nombre_completo if insc.tutor else "Sin asignar"),
                        ("Estado actual", texto(insc.estado)),
                        ("Avance", f"{r['avance']:g} % (mínimo para aprobar: {c.avance_minimo:g} %)"),
                        ("Nivel de cumplimiento", f"{porcentaje(r['cumplimiento'])} de entregas a tiempo"
                         if r["cumplimiento"] is not None else porcentaje(None)),
                        ("Nivel de riesgo", f"{texto(r['riesgo'])}. {'; '.join(r['motivos'])}")]),
        Paragraph("Cursos asignados", SECCION),
        tabla(["Curso", "Peso", "Avance", "Mínimo", "Resultado"],
              [[x["curso"].nombre, f"{x['peso']:g} %", f"{x['avance']:g} %", f"{x['curso'].avance_minimo:g} %",
                "Aprobado" if x["aprobado"] else "En curso"] for x in r["cursos"]], [8.4, 2, 2.2, 2.2, 2.6]),
        Paragraph("Actividades y proyectos", SECCION),
        tabla(["Actividad", "Curso", "Peso", "Fecha límite", "Estado"],
              [[f["actividad"].nombre, f["curso"].nombre, f"{f['actividad'].ponderacion:g} %",
                f["actividad"].fecha_limite, texto(f["estado"])] for f in r["filas"]], [6, 5, 1.6, 2.4, 2.4]),
        Paragraph("Evidencias entregadas", SECCION),
    ]
    evidencias = [[e.actividad.nombre, f"{e.archivo_nombre} (v{e.version})", e.fecha_carga, texto(e.estado),
                   e.revisor.nombre_completo if e.revisor else "-", e.fecha_revision, e.observaciones]
                  for e in insc.evidencias]
    partes.append(tabla(["Actividad", "Archivo", "Carga", "Estado", "Revisó", "Fecha de revisión", "Observaciones"],
                        evidencias, [3, 3.2, 2, 1.9, 2.2, 2, 3.1]) if evidencias else vacio("No hay evidencias entregadas."))
    partes.append(Paragraph("Seguimientos y observaciones", SECCION))
    segs = [[s.numero, s.fecha_hora, s.tutor.nombre_completo, f"{texto(s.tipo_contacto)}. {texto(s.resultado)}",
             s.observaciones, s.compromisos, s.respuesta_postulante, texto(s.estado_caso)] for s in insc.seguimientos]
    partes.append(tabla(["N.º", "Fecha", "Tutor", "Contacto", "Observaciones", "Compromisos", "Respuesta", "Caso"],
                        segs, [0.9, 1.9, 1.9, 2.2, 3.7, 2.4, 2.2, 2.2]) if segs else vacio("No hay seguimientos registrados."))
    partes += [Paragraph("Origen de los datos", SECCION),
               datos_en_pares(origen(usuario, f"inscripción #{insc.id}",
                                     "postulantes, inscripciones, actividades, evidencias, seguimientos", 1))]
    return armar_pdf("Reporte individual del postulante", partes)


def matriz(datos, usuario, filtros, formato) -> bytes:
    filas = filas_matriz(datos)
    info = origen(usuario, filtros, "inscripciones, postulantes, actividades, evidencias, seguimientos", len(filas))
    if formato == "xlsx":
        libro = libro_nuevo()
        h = hoja(libro, "Matriz consolidada", COLUMNAS_MATRIZ, filas, [30, 38, 18, 12, 12, 26, 14, 14, 12])
        for fila in h.iter_rows(min_row=2, min_col=9, max_col=9):
            color = COLOR_RIESGO.get(str(fila[0].value).upper())
            if color:
                fila[0].fill = PatternFill("solid", fgColor=color[1:])
        return cerrar_excel(libro, info)
    for f in filas:
        f[3], f[4] = f"{f[3]:g} %", dias_texto(f[4])
    cuerpo = tabla(COLUMNAS_MATRIZ, filas, [4.3, 5, 2.6, 1.8, 2.1, 3.7, 2.3, 2.2, 1.9], riesgo_en=8) if filas \
        else vacio("No hay postulantes con esos filtros.")
    return armar_pdf("Matriz consolidada de seguimiento",
                     [cuerpo, Paragraph("Origen de los datos", SECCION), datos_en_pares(info)], landscape(A4))


def trazabilidad(seguimientos, acciones, nombres, usuario, filtros, formato) -> bytes:
    segs, accs = filas_traza(seguimientos, nombres), filas_acciones(acciones, nombres)
    info = origen(usuario, filtros, "seguimientos, bitacora", len(segs) + len(accs))
    if formato == "xlsx":
        libro = libro_nuevo()
        hoja(libro, "Seguimientos", COLUMNAS_TRAZA, segs, [28, 6, 17, 24, 20, 48, 18, 32, 30, 16])
        hoja(libro, "Historial de acciones", COLUMNAS_ACCIONES, accs, [17, 28, 26, 24, 70, 34])
        return cerrar_excel(libro, info)
    partes = [Paragraph("Seguimientos", SECCION),
              tabla(COLUMNAS_TRAZA, segs, [2.8, 0.9, 1.9, 2.4, 2.7, 5.2, 2.2, 3, 2.7, 2.3]) if segs
              else vacio("No hay seguimientos con esos filtros."),
              Paragraph("Historial de acciones", SECCION),
              tabla(COLUMNAS_ACCIONES, accs, [2.3, 3.6, 3.4, 3.2, 9.6, 4]) if accs
              else vacio("No hay acciones con esos filtros."),
              Paragraph("Origen de los datos", SECCION), datos_en_pares(info)]
    return armar_pdf("Informe de trazabilidad", partes, landscape(A4))
