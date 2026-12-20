# Antesala

Plataforma web para gestionar y dar seguimiento a los cursos preparatorios de los postulantes a maestría.

**Autor:** Omar Pacheco\
**Materia:** Arquitectura en la Nube, Universidad Internacional del Ecuador (UIDE)\
**Docente:** Darío Cabezas

| Parte | Tecnología |
|---|---|
| API | Python, FastAPI, SQLAlchemy |
| Base de datos | PostgreSQL (con Docker) o SQLite (sin Docker) |
| Interfaz | HTML, CSS y JavaScript, sin frameworks |
| Reportes | ReportLab (PDF) y openpyxl (Excel) |
| Tareas automáticas | APScheduler |

## Ejecutar con Docker

En Windows, con Docker Desktop abierto, basta con hacer doble clic en `iniciar.bat`. Crea las claves, levanta los servicios y abre la página. Para apagarlo usa `docker compose down`. Si Docker no puede descargar las imágenes por un problema de red, usa `iniciar_sin_docker.bat`, que solo necesita Python.

Paso a paso, en cualquier sistema:

1. Copia `.env.example` como `.env` y cambia las dos claves.
2. Ejecuta `docker compose up --build`.
3. Abre http://localhost:8090. Los correos que envía el sistema se ven en http://localhost:8025.

## Ejecutar sin Docker

Necesitas Python 3.12 o superior. En Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8090
```

En Linux o macOS:

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --port 8090
```

En este modo se usa SQLite y los correos no salen a internet: se guardan como archivos `.eml` en `datos/correos` y aparecen como «Simulado».

## Cuentas de prueba

La contraseña de todas es `Demo1234`. Las personas son ficticias.

| Rol | Correo |
|---|---|
| Administrador | admin@demo.local |
| Coordinador | coordinador@demo.local, coordinador2@demo.local |
| Tutor | tutor@demo.local, tutor2@demo.local, tutor3@demo.local |
| Postulante | postulante@demo.local, postulante1@demo.local, postulante3@demo.local … postulante14@demo.local |

Para borrar todo y volver a los datos iniciales, detén el servidor y ejecuta `python -m app.datos_prueba` dentro de `backend`.
Con Docker: `docker compose exec app python -m app.datos_prueba`.

Los datos de prueba usan contraseñas conocidas. En una instalación real pon `CARGAR_DEMO=no` y crea el primer administrador así:

```bash
python -m app.crear_admin
```

## Pruebas

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Carpetas

```
backend/app/
  models.py        tablas de la base de datos
  schemas.py       validación de los datos que llegan
  seguridad.py     contraseñas, sesión y roles
  permisos.py      qué registros puede ver cada usuario
  routers/         rutas de la API
  services/        avance, riesgo, alertas, archivos, reportes y bitácora
  datos_prueba.py  personas y cursos ficticios
backend/tests/     pruebas automáticas
frontend/          pantallas
base_datos/        esquema SQL
docs/              documentación, evidencias y guía de defensa
iniciar.bat        arranque con Docker en Windows
iniciar_sin_docker.bat  arranque con Python y SQLite en Windows
```

Documentación: [técnica](docs/DOCUMENTACION_TECNICA.md), [validación](docs/VALIDACION.md) y [guía de defensa](docs/GUIA_DEFENSA.md).
La API se puede explorar en http://localhost:8090/docs.
