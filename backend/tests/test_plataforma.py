"""Pruebas de la Parte 7. Cada bloque corresponde a un punto que pide el enunciado."""
import re
from datetime import date, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace as Objeto

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select, text
from sqlalchemy.exc import DatabaseError

from app import config
from app.fechas import hoy
from app.models import Actividad, Evidencia, Inscripcion, Notificacion, Usuario
from app.schemas import validar_identificacion
from app.services.avance import clasificar_riesgo
from app.services.notificaciones import enviar_pendientes, generar_alertas, umbral_de_alerta
from app.services.parametros import POR_DEFECTO, interpretar

from .conftest import Cliente, en, entregar, registrar_postulante


def leer_pdf(contenido):
    return " ".join(" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(contenido)).pages)


# ---------- 1. Registro e inicio de sesión ----------
def test_los_roles_inician_sesion(http, entrar):
    for nombre, rol in (("admin", "ADMINISTRADOR"), ("coord", "COORDINADOR"), ("tutor", "TUTOR")):
        assert entrar(nombre).get("/yo").json()["rol"] == rol
    assert registrar_postulante(http).get("/yo").json()["rol"] == "POSTULANTE"


def test_registro_rechaza_duplicados_y_claves_debiles(http):
    registrar_postulante(http)
    datos = {"nombres": "Ana", "apellidos": "Dos", "email": "ana1@prueba.local", "clave": "Clave1234",
             "identificacion": "OTRO-1", "telefono": "0990000000", "ciudad": "Quito", "acepta_datos": True}
    assert http.post("/api/registro", json=datos).status_code == 409
    datos["email"] = "otra@prueba.local"
    assert http.post("/api/registro", json={**datos, "clave": "12345678"}).status_code == 422
    assert http.post("/api/registro", json={**datos, "acepta_datos": False}).status_code == 422
    assert http.post("/api/registro", json={**datos, "rol": "ADMINISTRADOR"}).status_code == 422


def test_validacion_de_cedula():
    assert validar_identificacion("3050000003") == "3050000003"
    for mala in ("3050000001", "9950000009", "123", "12345678901"):
        with pytest.raises(ValueError):
            validar_identificacion(mala)


def test_bloqueo_tras_cinco_intentos(http, entrar):
    for _ in range(5):
        assert http.post("/api/login", json={"email": "tutor@prueba.local", "clave": "mala"}).status_code == 401
    r = http.post("/api/login", json={"email": "tutor@prueba.local", "clave": "Clave1234"})
    assert r.status_code == 401


def test_cambiar_clave_o_desactivar_cierra_las_sesiones(http, entrar):
    tutor, admin = entrar("tutor"), entrar("admin")
    nuevo = tutor.put("/yo/clave", {"actual": "Clave1234", "nueva": "Nueva5678"}).json()["token"]
    tutor.get("/yo", 401)
    tutor = Cliente(http, nuevo)
    yo = tutor.get("/yo").json()
    admin.put(f"/usuarios/{yo['id']}", {"nombres": "Tutor", "apellidos": "Prueba", "activo": False})
    tutor.get("/yo", 401)


# ---------- 2. Control de acceso ----------
@pytest.mark.parametrize("rol,metodo,ruta", [
    ("tutor", "GET", "/usuarios"), ("coord", "GET", "/usuarios"), ("coord", "GET", "/bitacora"),
    ("tutor", "POST", "/programas"), ("admin", "POST", "/programas"), ("tutor", "POST", "/cursos"),
    ("tutor", "POST", "/alertas/revisar"), ("coord", "PUT", "/parametros/ALERTA_DIAS"),
    ("ana", "GET", "/dashboard"), ("ana", "GET", "/programas"), ("ana", "GET", "/evidencias"),
    ("ana", "GET", "/notificaciones?todas=true"), ("ana", "GET", "/reportes/matriz?formato=pdf"),
])
def test_cada_rol_solo_usa_lo_suyo(http, entrar, rol, metodo, ruta):
    cliente = registrar_postulante(http) if rol == "ana" else entrar(rol)
    assert cliente.pedir(metodo, ruta, json={} if metodo != "GET" else None).status_code == 403


def test_todas_las_rutas_piden_sesion(http):
    publicas = {"/api/login", "/api/registro", "/api/salud"}
    rutas = http.get("/openapi.json").json()["paths"]
    for ruta, metodos in rutas.items():
        if ruta in publicas:
            continue
        for metodo in metodos:
            r = http.request(metodo.upper(), ruta.replace("{", "").replace("}", ""))
            assert r.status_code in (401, 422), f"{metodo} {ruta} respondió {r.status_code}"
            http_con_id = http.request(metodo.upper(), re.sub(r"{\w+}", "1", ruta))
            assert http_con_id.status_code == 401, f"{metodo} {ruta} no pide sesión"


def test_nadie_ve_datos_ajenos(http, entrar, escenario):
    e = escenario
    entregar(e, e["a1"])
    ajena = registrar_postulante(http, 2)
    for cliente in (ajena, entrar("tutor2"), entrar("coord2")):
        assert cliente.get("/inscripciones").json() == []
        cliente.get(f"/inscripciones/{e['insc']}", 404)
        cliente.get("/evidencias/1/archivo", 404)
    entrar("coord2").put(f"/programas/{e['programa']}", {"codigo": "X1", "nombre": "Robado"}, 404)
    entrar("tutor2").put("/evidencias/1/revision", {"estado": "APROBADA"}, 404)
    entrar("tutor2").get(f"/reportes/postulante/{e['insc']}", 404)
    assert len(entrar("admin").get("/inscripciones").json()) == 1


def test_el_postulante_no_recibe_notas_internas(escenario):
    e = escenario
    e["tutor"].formulario(f"/inscripciones/{e['insc']}/seguimientos", {
        "tipo_contacto": "LLAMADA", "resultado": "EFECTIVO", "observaciones": "Nota reservada"})
    assert "Nota reservada" not in e["ana"].get(f"/inscripciones/{e['insc']}").text
    assert "Nota reservada" in e["tutor"].get(f"/inscripciones/{e['insc']}").text


# ---------- 3. Programas, convocatorias y cursos ----------
def test_reglas_de_cursos_y_ponderaciones(escenario):
    e, c = escenario, escenario["coord"]
    nueva = {"tipo": "ACTIVIDAD", "nombre": "Extra", "ponderacion": 10, "fecha_limite": en(10)}
    assert "100 %" in c.post(f"/cursos/{e['curso']}/actividades", nueva, 422).json()["detail"]
    c.put(f"/actividades/{e['a1']}", {**nueva, "ponderacion": 30, "fecha_limite": en(90)}, 422)     # fuera del curso
    c.put(f"/convocatorias/{e['conv']}/cursos", {"cursos": [{"curso_id": e["curso"], "ponderacion": 90}]}, 422)
    c.post("/convocatorias", {"programa_id": e["programa"], "nombre": "Mal", "fecha_inicio": en(5), "fecha_cierre": en(1)}, 422)
    c.post("/programas", {"codigo": "MP", "nombre": "Repetido"}, 409)
    entregar(e, e["a1"])
    c.put(f"/convocatorias/{e['conv']}/cursos", {"cursos": []}, 409)          # ya hay entregas
    c.pedir("DELETE", f"/actividades/{e['a1']}", 409)
    c.pedir("DELETE", f"/actividades/{e['a2']}", 204)


def test_el_administrador_reasigna_el_coordinador(entrar, escenario):
    admin, nuevo = entrar("admin"), entrar("coord2")
    id_nuevo = nuevo.get("/yo").json()["id"]
    admin.put(f"/programas/{escenario['programa']}/coordinador", {"coordinador_id": id_nuevo})
    assert len(nuevo.get("/inscripciones").json()) == 1
    assert escenario["coord"].get("/inscripciones").json() == []


# ---------- 4. Inscripción ----------
def test_inscripcion(http, escenario):
    e = escenario
    e["ana"].post("/inscripciones", {"convocatoria_id": e["conv"]}, 409)      # repetida
    cerrada = e["coord"].post("/convocatorias", {"programa_id": e["programa"], "nombre": "Vieja", "fecha_inicio": en(-30),
                                                 "fecha_cierre": en(-1)}).json()["id"]
    otra = registrar_postulante(http, 2)
    otra.post("/inscripciones", {"convocatoria_id": cerrada}, 409)
    assert [c["id"] for c in otra.get("/oferta").json()] == [e["conv"]]
    otra.post("/inscripciones", {"convocatoria_id": e["conv"]})


# ---------- 5 y 8. Evidencias y porcentaje de avance ----------
def test_flujo_completo_hasta_aprobar(escenario, db):
    e = escenario
    ficha = lambda: e["ana"].get(f"/inscripciones/{e['insc']}").json()  # noqa: E731
    assert ficha()["avance"] == 0
    ev = entregar(e, e["a1"]).json()
    assert ficha()["avance"] == 0                       # cargar no suma: debe aprobarse
    entregar(e, e["a1"], espera=409)                    # ya está en revisión
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "RECHAZADA"}, 422)   # falta el motivo
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "RECHAZADA", "observaciones": "Ilegible"})
    segunda = entregar(e, e["a1"]).json()
    assert segunda["version"] == 2
    e["tutor"].put(f"/evidencias/{segunda['id']}/revision", {"estado": "APROBADA"})
    assert ficha()["avance"] == 40
    e["tutor"].put(f"/evidencias/{segunda['id']}/revision", {"estado": "APROBADA"}, 409)
    e["coord"].put(f"/inscripciones/{e['insc']}/estado", {"estado": "APROBADO", "motivo": "Porque sí"}, 409)

    tercera = entregar(e, e["a2"]).json()
    r = e["coord"].put(f"/evidencias/{tercera['id']}/revision", {"estado": "APROBADA", "observaciones": "Bien"}).json()
    assert r["estado_inscripcion"] == "APROBADO"
    final = ficha()
    assert (final["avance"], final["estado"], final["cumplimiento"]) == (100, "APROBADO", 100)
    guardada = db.get(Evidencia, tercera["id"])
    assert guardada.revisor_id and guardada.fecha_revision and guardada.fecha_carga and guardada.observaciones == "Bien"


def test_archivos_no_permitidos_y_almacenamiento_privado(http, escenario, db):
    e = escenario
    entregar(e, e["a1"], "virus.exe", b"MZ", 422)
    entregar(e, e["a1"], "falso.pdf", b"<html>", 422)
    entregar(e, e["a1"], "grande.pdf", b"%PDF-" + b"0" * (config.TAMANO_MAXIMO_MB * 1024 * 1024), 413)
    assert list(config.CARPETA_ARCHIVOS.iterdir()) == [] or db.scalar(select(Evidencia.id)) is None
    ev = entregar(e, e["a1"], "../../fuera.pdf").json()
    fila = db.get(Evidencia, ev["id"])
    assert fila.archivo_nombre == "fuera.pdf" and "fuera" not in fila.archivo_guardado
    assert http.get(f"/api/evidencias/{ev['id']}/archivo").status_code == 401
    for ruta in (fila.archivo_guardado, f"datos/evidencias/{fila.archivo_guardado}", f"evidencias/{fila.archivo_guardado}"):
        assert http.get(f"/{ruta}").status_code == 404
    r = e["tutor"].get(f"/evidencias/{ev['id']}/archivo")
    assert r.content.startswith(b"%PDF") and "attachment" in r.headers["content-disposition"]


# ---------- 6. Seguimientos ----------
def test_seguimientos(escenario):
    e, ruta = escenario, f"/inscripciones/{escenario['insc']}/seguimientos"
    base = {"tipo_contacto": "WHATSAPP", "resultado": "SIN_RESPUESTA", "observaciones": "No contesta"}
    assert e["tutor"].formulario(ruta, base).json()["numero"] == 1
    s = e["tutor"].formulario(ruta, {**base, "compromisos": "Entregar", "proxima_accion": "Llamar", "fecha_proxima": en(2)},
                              archivo=("captura.png", b"\x89PNG\r\n\x1a\n0", "image/png")).json()
    assert (s["numero"], s["archivo"], s["estado_caso"]) == (2, "captura.png", "ABIERTO")
    e["tutor"].formulario(ruta, {**base, "tipo_contacto": "PALOMA"}, 422)
    e["tutor"].formulario(ruta, {**base, "fecha_proxima": en(-1)}, 422)
    e["coord"].formulario(ruta, base, 403)
    assert e["ana"].get(f"/inscripciones/{e['insc']}").json()["riesgo"] == "ALTO"       # 2 sin respuesta
    e["ana"].put(f"/seguimientos/{s['id']}/respuesta", {"respuesta": "Perdón, ya respondo"})
    e["ana"].put(f"/seguimientos/{s['id']}/respuesta", {"respuesta": "Otra vez"}, 409)
    assert e["ana"].get(f"/inscripciones/{e['insc']}").json()["riesgo"] != "ALTO"
    e["tutor"].put(f"/seguimientos/{s['id']}/estado", {"estado_caso": "CERRADO"})


# ---------- 7. Historial de trazabilidad ----------
def test_historial_completo_y_bitacora_protegida(entrar, escenario, db):
    e = escenario
    ev = entregar(e, e["a1"]).json()
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "APROBADA"})
    e["tutor"].formulario(f"/inscripciones/{e['insc']}/seguimientos", {
        "tipo_contacto": "CORREO", "resultado": "EFECTIVO", "observaciones": "Todo bien", "compromisos": "Seguir"})
    e["coord"].put(f"/inscripciones/{e['insc']}/estado", {"estado": "RETIRADO", "motivo": "Lo solicitó"})
    historial = e["coord"].get(f"/inscripciones/{e['insc']}/historial").json()
    acciones = {h["accion"] for h in historial}
    assert {"REGISTRO", "INSCRIPCION", "TUTOR_ASIGNADO", "EVIDENCIA_CARGADA", "EVIDENCIA_APROBADA", "NOTIFICACION",
            "SEGUIMIENTO", "CAMBIO_ESTADO"} <= acciones
    assert all(h["usuario"] and h["fecha_hora"] for h in historial)
    e["ana"].get(f"/inscripciones/{e['insc']}/historial", 403)
    for orden in ("UPDATE bitacora SET detalle = 'x'", "DELETE FROM bitacora"):
        with pytest.raises(DatabaseError):
            db.execute(text(orden))
        db.rollback()


# ---------- 9. Clasificación de riesgo ----------
HOY = date(2026, 6, 15)
P = {k: interpretar(k, v) for k, (v, _) in POR_DEFECTO.items()}


def caso(estados, acceso=0, sin_respuesta=0, avance=50):
    """Arma un postulante mínimo: estados = [(estado, días para el límite)]."""
    insc = Objeto(
        estado="EN_PROCESO", fecha_inscripcion=datetime(2026, 5, 16), evidencias=[],
        postulante=Objeto(usuario=Objeto(ultimo_acceso=datetime(2026, 6, 15) - timedelta(days=acceso))),
        convocatoria=Objeto(fecha_cierre=date(2026, 7, 15)),
        seguimientos=[Objeto(resultado="SIN_RESPUESTA", respuesta_postulante=None, fecha_respuesta=None)] * sin_respuesta)
    return clasificar_riesgo(insc, [{"estado": s, "dias": d} for s, d in estados], avance, P, HOY)[0]


@pytest.mark.parametrize("esperado,datos", [
    ("BAJO", {"estados": [("APROBADA", -5), ("PENDIENTE", 20)]}),
    ("BAJO", {"estados": [("EN_REVISION", -1)], "acceso": 40}),          # entregó todo: solo espera revisión
    ("ALTO", {"estados": [("VENCIDA", -1)]}),
    ("ALTO", {"estados": [("PENDIENTE", 20)], "acceso": 15}),
    ("BAJO", {"estados": [("PENDIENTE", 20)], "acceso": 14}),
    ("ALTO", {"estados": [("PENDIENTE", 20)], "sin_respuesta": 2}),
    ("BAJO", {"estados": [("PENDIENTE", 20)], "sin_respuesta": 1}),
    ("MEDIO", {"estados": [("PENDIENTE", 5)]}),
    ("BAJO", {"estados": [("PENDIENTE", 6)]}),
    ("MEDIO", {"estados": [("PENDIENTE", 10)] * 3}),
    ("MEDIO", {"estados": [("PENDIENTE", 20)], "avance": 30}),           # se espera 50 %
    ("BAJO", {"estados": [("PENDIENTE", 20)], "avance": 31}),
])
def test_clasificacion_de_riesgo(esperado, datos):
    assert caso(**datos) == esperado


def test_los_criterios_son_configurables(entrar, escenario):
    admin = entrar("admin")
    admin.put("/parametros/ALTO_SIN_RESPUESTA", {"valor": "1"})
    escenario["tutor"].formulario(f"/inscripciones/{escenario['insc']}/seguimientos", {
        "tipo_contacto": "LLAMADA", "resultado": "SIN_RESPUESTA", "observaciones": "No contesta"})
    assert escenario["ana"].get(f"/inscripciones/{escenario['insc']}").json()["riesgo"] == "ALTO"
    admin.put("/parametros/ALTO_SIN_RESPUESTA", {"valor": "cero"}, 422)
    admin.put("/parametros/ALERTA_DIAS", {"valor": "7,-1"}, 422)


# ---------- 10. Notificaciones y alertas ----------
def test_correos_por_evento(escenario, db):
    e = escenario
    ev = entregar(e, e["a1"]).json()
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "APROBADA"})
    tipos = [n.tipo for n in db.scalars(select(Notificacion).join(Notificacion.usuario).where(Usuario.rol == "POSTULANTE"))]
    assert sorted(tipos) == ["EVIDENCIA_APROBADA", "EVIDENCIA_CARGADA", "INSCRIPCION", "REGISTRO"]
    assert {n.estado for n in db.scalars(select(Notificacion))} == {"SIMULADA"}


def test_alertas_en_15_10_5_3_y_1_dias_sin_duplicados(escenario, db):
    """Simula 45 días seguidos de ejecución, dos veces por día."""
    e, inicio = escenario, hoy()
    enviadas = {}
    for dia in range(45):
        dia_simulado = inicio + timedelta(days=dia)
        creadas = generar_alertas(db, dia_simulado)
        assert generar_alertas(db, dia_simulado) == 0            # la segunda vez no crea nada
        if creadas:
            enviadas[dia] = creadas
    # Actividad 1 vence en 30 días y actividad 2 en 40: avisos 15, 10, 5, 3 y 1 días antes de cada una.
    esperadas = {}
    for limite in (30, 40):
        for aviso in (15, 10, 5, 3, 1):
            esperadas[limite - aviso] = esperadas.get(limite - aviso, 0) + 1
    assert enviadas == esperadas


def test_no_se_alerta_lo_entregado_y_se_recupera_un_aviso_perdido(escenario, db):
    e = escenario
    ev = entregar(e, e["a1"]).json()
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "APROBADA"})
    assert generar_alertas(db, hoy() + timedelta(days=15)) == 0      # la actividad 1 ya está entregada
    assert generar_alertas(db, hoy() + timedelta(days=36)) == 1      # faltan 4 días: sale el aviso de 5
    assert "En 4 días vence" in db.scalars(select(Notificacion).order_by(Notificacion.id.desc())).first().asunto
    assert [umbral_de_alerta(d, [15, 10, 5, 3, 1]) for d in (16, 15, 11, 4, 1, 0, -1)] == [None, 15, 15, 5, 1, 1, None]


def test_si_cambia_la_fecha_limite_se_vuelve_a_avisar(escenario, db):
    assert generar_alertas(db, hoy() + timedelta(days=15)) == 1
    act = db.get(Actividad, escenario["a1"])
    act.fecha_limite += timedelta(days=5)
    db.commit()
    assert generar_alertas(db, hoy() + timedelta(days=20)) == 1


def test_correo_con_error_se_reintenta(escenario, db, monkeypatch):
    monkeypatch.setattr(config, "MODO_CORREO", "smtp")
    monkeypatch.setattr(config, "SMTP_PUERTO", 1)       # puerto sin servidor
    entregar(escenario, escenario["a1"])
    fallidas = db.scalars(select(Notificacion).where(Notificacion.estado == "ERROR")).all()
    assert len(fallidas) == 2 and all(n.intentos == 1 and n.error for n in fallidas)
    monkeypatch.setattr(config, "MODO_CORREO", "archivo")
    assert enviar_pendientes() == 2
    assert enviar_pendientes() == 0


# ---------- 11. Indicadores del dashboard ----------
def test_el_dashboard_cambia_con_las_operaciones(entrar, escenario):
    e = escenario
    ver = lambda: e["tutor"].get("/dashboard").json()["indicadores"]  # noqa: E731
    antes = ver()
    assert (antes["total_postulantes"], antes["cursos_activos"], antes["actividades_pendientes"], antes["cumplimiento"]) == (1, 1, 2, None)
    for a in (e["a1"], e["a2"]):
        ev = entregar(e, a).json()
        e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "APROBADA"})
    despues = ver()
    assert (despues["aprobados"], despues["actividades_pendientes"], despues["cumplimiento"]) == (1, 0, 100)
    assert entrar("tutor2").get("/dashboard").json()["indicadores"]["total_postulantes"] == 0


# ---------- 12. Reportes PDF y Excel ----------
def test_reportes(escenario):
    e = escenario
    ev = entregar(e, e["a1"]).json()
    e["tutor"].put(f"/evidencias/{ev['id']}/revision", {"estado": "APROBADA"})
    e["tutor"].formulario(f"/inscripciones/{e['insc']}/seguimientos", {
        "tipo_contacto": "LLAMADA", "resultado": "EFECTIVO", "observaciones": "=1+100", "respuesta_postulante": "<b>Ok</b>",
        "proxima_accion": "Revisar proyecto"})

    individual = leer_pdf(e["tutor"].get(f"/reportes/postulante/{e['insc']}").content)
    for dato in ("Ana Postulante 1", "PASAP-1", "Maestría de prueba", "Curso 1", "certificado.pdf", "40 %", "<b>Ok</b>"):
        assert dato in individual, dato

    libro = load_workbook(BytesIO(e["coord"].get("/reportes/matriz?formato=xlsx").content))
    h = libro["Matriz consolidada"]
    assert [c.value for c in h[1]] == ["Postulante", "Programa", "Fecha de inscripción", "Avance (%)", "Días pendientes",
                                       "Tutor asignado", "N.º de seguimientos", "Estado", "Nivel de riesgo"]
    assert [c.value for i, c in enumerate(h[2]) if i != 2] == ["Ana Postulante 1", "Maestría de prueba", 40, 40,
                                                               "Tutor Prueba", 1, "En proceso", "Bajo"]
    assert "Ana Postulante 1" in leer_pdf(e["coord"].get("/reportes/matriz?formato=pdf").content)
    assert load_workbook(BytesIO(e["coord"].get("/reportes/matriz?formato=xlsx&riesgo=ALTO").content))["Matriz consolidada"].max_row == 1

    libro = load_workbook(BytesIO(e["tutor"].get("/reportes/trazabilidad?formato=xlsx").content))
    fila = libro["Seguimientos"][2]
    assert (fila[5].value, fila[5].data_type) == ("=1+100", "s")      # texto, no fórmula
    assert "Entregó certificado.pdf" in " ".join(str(f[4].value) for f in libro["Historial de acciones"])
    assert "Revisar proyecto" in leer_pdf(e["tutor"].get(f"/reportes/trazabilidad?formato=pdf&inscripcion_id={e['insc']}").content)


def test_reportes_vacios_y_textos_largos(entrar, escenario):
    for ruta in ("matriz", "trazabilidad"):
        for formato in ("pdf", "xlsx"):
            entrar("tutor2").get(f"/reportes/{ruta}?formato={formato}")
    escenario["tutor"].formulario(f"/inscripciones/{escenario['insc']}/seguimientos", {
        "tipo_contacto": "CORREO", "resultado": "EFECTIVO", "observaciones": "palabra " * 249, "compromisos": "x" * 2000})
    escenario["tutor"].get(f"/reportes/postulante/{escenario['insc']}")
    escenario["tutor"].get("/reportes/trazabilidad?formato=pdf")


def test_datos_de_prueba(http, db):
    """Los datos de demostración cargan bien y contienen los tres niveles de riesgo."""
    from app.datos_prueba import cargar
    cargar(db)
    token = http.post("/api/login", json={"email": "admin@demo.local", "clave": "Demo1234"}).json()["token"]
    riesgos = Cliente(http, token).get("/dashboard").json()["por_riesgo"]
    assert all(riesgos[n] > 0 for n in ("ALTO", "MEDIO", "BAJO"))
    assert db.scalar(select(Inscripcion.id).where(Inscripcion.estado == "APROBADO"))
    assert generar_alertas(db) > 0
