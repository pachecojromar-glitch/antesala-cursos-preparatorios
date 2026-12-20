@echo off
setlocal
cd /d "%~dp0"
title Antesala (sin Docker)
set "PUERTO=8090"
set "URL_APP=http://localhost:%PUERTO%"
if not exist datos mkdir datos
set "REGISTRO=datos\inicio_sin_docker.log"
> "%REGISTRO%" echo Inicio %date% %time%

curl -s -f %URL_APP%/api/salud >nul 2>&1
if not errorlevel 1 (
  echo La plataforma ya esta encendida. Se abrira en el navegador.
  start "" %URL_APP%
  pause
  exit /b 0
)

cd backend
set "REGISTRO=..\%REGISTRO%"
if exist .venv\Scripts\python.exe goto instalar
echo [1/3] Preparando Python...
py -3.12 -m venv .venv >> "%REGISTRO%" 2>&1
if not exist .venv\Scripts\python.exe python -m venv .venv >> "%REGISTRO%" 2>&1
if not exist .venv\Scripts\python.exe (
  echo No se encontro Python 3.12. Instalalo desde https://www.python.org
  >> "%REGISTRO%" echo ERROR: sin Python
  pause
  exit /b 1
)

:instalar
echo [2/3] Instalando dependencias. La primera vez tarda un par de minutos...
.venv\Scripts\python.exe -m pip install --retries 10 --disable-pip-version-check -r requirements.txt >> "%REGISTRO%" 2>&1
if errorlevel 1 (
  echo No se pudieron instalar las dependencias. Ultimas lineas:
  powershell -NoProfile -Command "Get-Content '..\datos\inicio_sin_docker.log' -Tail 12"
  >> "%REGISTRO%" echo ERROR: dependencias
  pause
  exit /b 1
)
>> "%REGISTRO%" echo Dependencias listas

echo [3/3] Encendiendo la plataforma en %URL_APP%
echo.
echo No cierres esta ventana mientras la uses. Para apagarla presiona Ctrl+C.
echo.
start "" /b powershell -NoProfile -Command "for ($i=0; $i -lt 60; $i++) { try { Invoke-WebRequest -UseBasicParsing '%URL_APP%/api/salud' | Out-Null; Start-Process '%URL_APP%'; break } catch { Start-Sleep 1 } }"
.venv\Scripts\python.exe -m uvicorn app.main:app --port %PUERTO%
>> "%REGISTRO%" echo Termino el servidor
pause
