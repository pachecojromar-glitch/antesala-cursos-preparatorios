"""Guardado seguro de documentos."""
import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from ..config import CARPETA_ARCHIVOS, TAMANO_MAXIMO_MB

# Extensión permitida -> primeros bytes que debe tener el archivo de verdad.
FIRMAS = {
    ".pdf": b"%PDF-",
    ".docx": b"PK\x03\x04", ".xlsx": b"PK\x03\x04", ".pptx": b"PK\x03\x04", ".zip": b"PK\x03\x04",
    ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff",
}


def guardar_archivo(archivo: UploadFile) -> dict:
    """Valida y guarda. El nombre interno es aleatorio para que no se pueda adivinar."""
    nombre = Path((archivo.filename or "").replace("\\", "/")).name
    extension = Path(nombre).suffix.lower()
    if extension not in FIRMAS:
        raise HTTPException(422, "Formato no permitido. Usa PDF, Word, Excel, PowerPoint, ZIP, PNG o JPG.")
    limite = TAMANO_MAXIMO_MB * 1024 * 1024
    contenido = archivo.file.read(limite + 1)
    if len(contenido) > limite:
        raise HTTPException(413, f"El archivo supera el máximo de {TAMANO_MAXIMO_MB} MB.")
    if not contenido.startswith(FIRMAS[extension]):
        raise HTTPException(422, f"El contenido del archivo no corresponde a un {extension[1:].upper()}.")
    return guardar_bytes(contenido, nombre[-200:], extension)


def guardar_bytes(contenido: bytes, nombre: str, extension: str) -> dict:
    guardado = f"{uuid.uuid4().hex}{extension}"
    (CARPETA_ARCHIVOS / guardado).write_bytes(contenido)
    return {"nombre": nombre, "guardado": guardado, "tamano": len(contenido),
            "sha256": hashlib.sha256(contenido).hexdigest()}


def borrar_archivo(guardado: str) -> None:
    """Solo se usa si la base de datos rechazó el registro, para no dejar archivos sueltos."""
    (CARPETA_ARCHIVOS / guardado).unlink(missing_ok=True)


def ruta_archivo(guardado: str | None) -> Path:
    if not guardado or not (CARPETA_ARCHIVOS / guardado).is_file():
        raise HTTPException(404, "El archivo no está disponible.")
    return CARPETA_ARCHIVOS / guardado
