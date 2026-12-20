@echo off
setlocal
cd /d "%~dp0"
title Antesala
set "PUERTO=8090"
set "URL_APP=http://localhost:%PUERTO%"
if not exist datos mkdir datos
set "REGISTRO=datos\inicio.log"
> "%REGISTRO%" echo Inicio %date% %time%

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop no esta abierto.
  echo Abrelo, espera a que diga "Engine running" y vuelve a ejecutar este archivo.
  >> "%REGISTRO%" echo ERROR: Docker no responde
  pause
  exit /b 1
)

if not exist .env (
  echo Creando el archivo .env con claves aleatorias...
  powershell -NoProfile -Command "$b=New-Object byte[] 56; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); $h=-join($b | ForEach-Object { $_.ToString('x2') }); (Get-Content .env.example) -replace '^DB_CLAVE=.*',('DB_CLAVE='+$h.Substring(0,32)) -replace '^JWT_SECRETO=.*',('JWT_SECRETO='+$h.Substring(32)) | Set-Content .env -Encoding ascii"
)

echo [1/3] Descargando PostgreSQL y el correo de prueba. La primera vez tarda unos minutos...
set "PASO=docker compose --progress plain pull --policy missing db correo"
call :reintentar
if errorlevel 1 goto error
echo [2/3] Construyendo la aplicacion...
set "PASO=docker compose --progress plain build"
call :reintentar
if errorlevel 1 goto error
echo [3/3] Levantando los servicios...
docker compose --progress plain up -d >> "%REGISTRO%" 2>&1
if errorlevel 1 goto error

echo Esperando a que responda la aplicacion...
for /l %%i in (1,1,60) do (
  curl -s -f %URL_APP%/api/salud >nul 2>&1 && goto listo
  timeout /t 2 /nobreak >nul
)

:error
echo.
echo No se pudo iniciar con Docker. Ultimas lineas del registro:
powershell -NoProfile -Command "Get-Content 'datos\inicio.log' -Tail 12"
echo.
echo Si dice "no such host" es un problema de red o DNS.
echo Mientras tanto puedes usar iniciar_sin_docker.bat
>> "%REGISTRO%" echo ERROR al iniciar
docker compose ps -a >> "%REGISTRO%" 2>&1
docker compose logs --tail 80 >> "%REGISTRO%" 2>&1
pause
exit /b 1

:listo
>> "%REGISTRO%" echo OK
docker compose ps >> "%REGISTRO%" 2>&1
docker compose logs --tail 40 app >> "%REGISTRO%" 2>&1
echo.
echo Listo. Aplicacion: %URL_APP%
echo        Correos:    http://localhost:8025
start "" %URL_APP%
pause
exit /b 0

rem Repite el paso hasta 6 veces: las descargas continuan donde quedaron.
:reintentar
for /l %%n in (1,1,6) do (
  >> "%REGISTRO%" echo --- Intento %%n
  %PASO% >> "%REGISTRO%" 2>&1 && exit /b 0
  echo       Fallo la conexion. Intento %%n de 6...
  ipconfig /flushdns >nul 2>&1
  timeout /t 5 /nobreak >nul
)
exit /b 1
