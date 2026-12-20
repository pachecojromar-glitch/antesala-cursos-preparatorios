"""Configuración de la aplicación. Todo se lee de variables de entorno."""
import os
import secrets
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]          # carpeta del proyecto
CARPETA_FRONTEND = Path(os.getenv("CARPETA_FRONTEND", RAIZ / "frontend"))
CARPETA_DATOS = Path(os.getenv("CARPETA_DATOS", RAIZ / "datos"))
CARPETA_DATOS.mkdir(parents=True, exist_ok=True)

# Los documentos se guardan FUERA de la carpeta pública del frontend.
CARPETA_ARCHIVOS = CARPETA_DATOS / "evidencias"
CARPETA_CORREOS = CARPETA_DATOS / "correos"
CARPETA_ARCHIVOS.mkdir(exist_ok=True)
CARPETA_CORREOS.mkdir(exist_ok=True)

# Sin Docker se usa SQLite; con Docker Compose se usa PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{CARPETA_DATOS / 'preparatorios.db'}"

# Si no hay clave definida se genera una al arrancar (las sesiones se pierden al reiniciar).
JWT_SECRETO = os.getenv("JWT_SECRETO") or secrets.token_hex(32)
JWT_HORAS = int(os.getenv("JWT_HORAS", "8"))

# Correo: "archivo" guarda el correo en datos/correos; "smtp" lo envía de verdad.
MODO_CORREO = os.getenv("MODO_CORREO", "archivo")
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PUERTO = int(os.getenv("SMTP_PUERTO", "1025"))
SMTP_USUARIO = os.getenv("SMTP_USUARIO", "")
SMTP_CLAVE = os.getenv("SMTP_CLAVE", "")
SMTP_TLS = os.getenv("SMTP_TLS", "no").lower() in ("si", "true", "1")
CORREO_REMITENTE = os.getenv("CORREO_REMITENTE", "Antesala <no-responder@antesala.local>")

URL_APP = os.getenv("URL_APP", "http://localhost:8090")
ZONA_HORARIA = os.getenv("ZONA_HORARIA", "America/Guayaquil")
HORA_ALERTAS = int(os.getenv("HORA_ALERTAS", "7"))
ACTIVAR_TAREAS = os.getenv("ACTIVAR_TAREAS", "si").lower() in ("si", "true", "1")
CARGAR_DEMO = os.getenv("CARGAR_DEMO", "si").lower() in ("si", "true", "1")

TAMANO_MAXIMO_MB = int(os.getenv("TAMANO_MAXIMO_MB", "10"))
