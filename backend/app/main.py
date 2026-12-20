"""Punto de entrada de la aplicación."""
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import config
from .database import Base, SessionLocal, engine
from .models import Usuario
from .routers import academico, acceso, gestion, proceso
from .services.auditoria import ip_actual
from .services.notificaciones import enviar_pendientes, tarea_diaria
from .services.parametros import crear_parametros

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("apscheduler").setLevel(logging.WARNING)
log = logging.getLogger("antesala")


def preparar_base():
    """Crea las tablas que falten, los parámetros y, si la base está vacía, los datos de prueba."""
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        crear_parametros(db)
        db.commit()
        if config.CARGAR_DEMO and db.scalar(select(Usuario.id).limit(1)) is None:
            from .datos_prueba import cargar
            cargar(db)
            log.info("Se cargaron los datos de prueba.")


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    preparar_base()
    programador = BackgroundScheduler(timezone=config.ZONA_HORARIA)
    if config.ACTIVAR_TAREAS:
        programador.add_job(tarea_diaria, "cron", hour=config.HORA_ALERTAS, misfire_grace_time=3600)
        programador.add_job(tarea_diaria)                               # una vez al arrancar
        programador.add_job(enviar_pendientes, "interval", minutes=5)   # reintenta los correos con error
        programador.start()
    yield
    if programador.running:
        programador.shutdown(wait=False)


app = FastAPI(title="Antesala API", version="1.0", lifespan=ciclo_de_vida,
              description="Gestión y seguimiento de cursos preparatorios de maestría")


@app.middleware("http")
async def seguridad_http(request: Request, call_next):
    """Guarda la IP para la bitácora y agrega cabeceras de seguridad."""
    ip_actual.set(request.client.host if request.client else None)
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api"):
        respuesta.headers["Cache-Control"] = "no-store"
    elif request.url.path not in ("/docs", "/redoc"):
        respuesta.headers["Cache-Control"] = "no-cache"
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    return respuesta


# ---------- Manejo de errores: siempre {"detail": "mensaje"} ----------
MENSAJES = {"missing": "es obligatorio", "string_too_short": "es muy corto", "string_too_long": "es muy largo",
            "string_pattern_mismatch": "tiene un formato no válido", "literal_error": "tiene un valor no permitido",
            "date_from_datetime_parsing": "no es una fecha válida", "date_parsing": "no es una fecha válida",
            "int_parsing": "debe ser un número entero", "float_parsing": "debe ser un número",
            "greater_than": "es muy bajo", "greater_than_equal": "es muy bajo",
            "less_than_equal": "es muy alto", "extra_forbidden": "no se reconoce"}


@app.exception_handler(RequestValidationError)
async def error_validacion(_: Request, e: RequestValidationError):
    textos = []
    for error in e.errors():
        campo = str(error["loc"][-1]).replace("_", " ")
        if error["type"] == "value_error":
            textos.append(error["msg"].replace("Value error, ", ""))
        else:
            textos.append(f"El campo «{campo}» {MENSAJES.get(error['type'], 'no es válido')}")
    return JSONResponse({"detail": ". ".join(textos) + "."}, status_code=422)


@app.exception_handler(IntegrityError)
async def error_integridad(_: Request, e: IntegrityError):
    log.warning("Restricción de la base: %s", e.orig)
    return JSONResponse({"detail": "Ese registro ya existe o cambió mientras lo editabas. "
                                   "Actualiza la página e inténtalo otra vez."}, status_code=409)


@app.exception_handler(Exception)
async def error_inesperado(request: Request, e: Exception):
    log.error("Error en %s %s", request.method, request.url.path, exc_info=e)
    return JSONResponse({"detail": "Ocurrió un error inesperado. Inténtalo de nuevo."}, status_code=500)


@app.get("/api/salud", tags=["Sistema"])
def salud():
    return {"estado": "ok"}


for modulo in (acceso, academico, proceso, gestion):
    app.include_router(modulo.router)

# El frontend se sirve al final para que no tape las rutas de la API.
app.mount("/", StaticFiles(directory=config.CARPETA_FRONTEND, html=True), name="frontend")
