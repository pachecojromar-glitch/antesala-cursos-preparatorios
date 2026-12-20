"""Cada prueba usa su propia base vacía, así ninguna depende de otra."""
import os
import tempfile

os.environ.setdefault("CARPETA_DATOS", tempfile.mkdtemp())
os.environ["DATABASE_URL"] = os.getenv("PRUEBAS_DATABASE_URL", "")   # vacío = SQLite
os.environ["ACTIVAR_TAREAS"] = "no"
os.environ["CARGAR_DEMO"] = "no"
os.environ["MODO_CORREO"] = "archivo"

from datetime import timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.fechas import hoy  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Usuario  # noqa: E402
from app.seguridad import cifrar_clave  # noqa: E402

HASH = cifrar_clave("Clave1234")
PDF = b"%PDF-1.4 archivo de prueba"


class Cliente:
    """Cliente de la API con la sesión de un usuario."""
    def __init__(self, http, token=None):
        self.http = http
        self.cabeceras = {"Authorization": f"Bearer {token}"} if token else {}

    def pedir(self, metodo, ruta, espera=None, **k):
        r = self.http.request(metodo, f"/api{ruta}", headers=self.cabeceras, **k)
        if espera:
            assert r.status_code == espera, f"{metodo} {ruta}: {r.status_code} {r.text[:300]}"
        return r

    def get(self, ruta, espera=200): return self.pedir("GET", ruta, espera)
    def post(self, ruta, datos=None, espera=201, **k): return self.pedir("POST", ruta, espera, json=datos, **k)
    def put(self, ruta, datos=None, espera=200): return self.pedir("PUT", ruta, espera, json=datos)

    def formulario(self, ruta, datos, espera=201, archivo=None):
        files = {"archivo": archivo} if archivo else None
        return self.pedir("POST", ruta, espera, data=datos, files=files)


@pytest.fixture
def db():
    with SessionLocal() as sesion:
        yield sesion


@pytest.fixture
def http():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:      # al entrar, la aplicación crea las tablas
        with SessionLocal() as sesion:
            for rol, email in (("ADMINISTRADOR", "admin"), ("COORDINADOR", "coord"), ("COORDINADOR", "coord2"),
                               ("TUTOR", "tutor"), ("TUTOR", "tutor2")):
                sesion.add(Usuario(nombres=email.capitalize(), apellidos="Prueba", email=f"{email}@prueba.local",
                                   rol=rol, clave_hash=HASH))
            sesion.commit()
        yield c


@pytest.fixture
def entrar(http):
    def _entrar(nombre):
        r = http.post("/api/login", json={"email": f"{nombre}@prueba.local", "clave": "Clave1234"})
        assert r.status_code == 200, r.text
        return Cliente(http, r.json()["token"])
    return _entrar


def en(dias):
    return (hoy() + timedelta(days=dias)).isoformat()


def registrar_postulante(http, n=1):
    r = http.post("/api/registro", json={
        "nombres": "Ana", "apellidos": f"Postulante {n}", "email": f"ana{n}@prueba.local", "clave": "Clave1234",
        "identificacion": f"PASAP-{n}", "telefono": "0990000000", "ciudad": "Quito", "acepta_datos": True})
    assert r.status_code == 201, r.text
    return Cliente(http, r.json()["token"])


@pytest.fixture
def escenario(http, entrar):
    """Un programa con un curso y dos actividades (40 % y 60 %), y una postulante con tutor."""
    coord = entrar("coord")
    programa = coord.post("/programas", {"codigo": "MP", "nombre": "Maestría de prueba"}).json()
    conv = coord.post("/convocatorias", {"programa_id": programa["id"], "nombre": "Cohorte 1", "fecha_inicio": en(-10),
                                         "fecha_cierre": en(60), "avance_minimo": 80}).json()
    curso = coord.post("/cursos", {"codigo": "C1", "nombre": "Curso 1", "horas": 20, "fecha_inicio": en(-10),
                                   "fecha_fin": en(50), "avance_minimo": 70}).json()
    a1 = coord.post(f"/cursos/{curso['id']}/actividades", {"tipo": "ACTIVIDAD", "nombre": "Certificado",
                                                           "ponderacion": 40, "fecha_limite": en(30)}).json()
    a2 = coord.post(f"/cursos/{curso['id']}/actividades", {"tipo": "PROYECTO", "nombre": "Proyecto",
                                                           "ponderacion": 60, "fecha_limite": en(40)}).json()
    coord.put(f"/convocatorias/{conv['id']}/cursos", {"cursos": [{"curso_id": curso["id"], "ponderacion": 100}]})
    ana = registrar_postulante(http)
    insc = ana.post("/inscripciones", {"convocatoria_id": conv["id"]}).json()["id"]
    tutor_id = next(t["id"] for t in coord.get("/tutores").json() if t["nombre"] == "Tutor Prueba")
    coord.put(f"/inscripciones/{insc}/tutor", {"tutor_id": tutor_id})
    return {"coord": coord, "ana": ana, "tutor": entrar("tutor"), "insc": insc, "a1": a1["id"], "a2": a2["id"],
            "conv": conv["id"], "programa": programa["id"], "curso": curso["id"]}


def entregar(e, actividad, nombre="certificado.pdf", contenido=PDF, espera=201):
    return e["ana"].formulario(f"/inscripciones/{e['insc']}/actividades/{actividad}/evidencias", {},
                               espera, (nombre, contenido, "application/pdf"))
