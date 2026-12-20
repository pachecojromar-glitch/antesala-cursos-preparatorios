# Guía para la defensa

## Antes de empezar

1. Levanta el proyecto con `iniciar.bat` al menos una hora antes.
2. Restablece los datos: `docker compose exec app python -m app.datos_prueba` y luego `docker compose restart app`, para que se generen las alertas del día.
3. Abre cuatro ventanas, una por rol. Usa ventanas de incógnito o perfiles distintos.
4. Ten listos un PDF pequeño y la bandeja de correo en http://localhost:8025.

## Qué archivos dominar

Como el proyecto es individual, debes poder explicar todos los módulos. Este es un buen orden de estudio:

| Orden | Módulo | Archivos | Pregunta que debes poder responder |
|---|---|---|---|
| 1 | Modelo de datos | `models.py` | ¿Cómo se relacionan postulante, inscripción, actividad y evidencia? |
| 2 | Acceso y permisos | `seguridad.py`, `permisos.py` | ¿Cuál es la diferencia entre rol y alcance? |
| 3 | Avance y riesgo | `services/avance.py` | ¿Cómo se obtiene el 35 % de Mateo? |
| 4 | Alertas | `services/notificaciones.py` | ¿Por qué no se repite una alerta? |
| 5 | Evidencias y seguimiento | `routers/proceso.py`, `services/archivos.py` | ¿Qué pasa desde que se carga un archivo hasta que se aprueba? |
| 6 | Programas y cursos | `routers/academico.py` | ¿Qué valida al guardar los pesos? |
| 7 | Dashboard y reportes | `routers/gestion.py`, `services/reportes.py` | ¿De dónde sale cada indicador? |
| 8 | Interfaz | `frontend/js/app.js`, `api.js`, `ui.js` | ¿Cómo viaja el token en cada petición? |

## Demostración (12 minutos)

| Min. | Rol | Qué mostrar |
|---|---|---|
| 0 a 2 | Coordinador | Panel. Clic en «Alto» para llegar a los postulantes. Abrir a Daniela Paredes y leer los motivos del riesgo |
| 2 a 4 | Coordinador | Crear un curso y agregarle una actividad. Luego intentar agregar otra a «Estadística aplicada», que ya suma 100 %, para mostrar la validación |
| 4 a 6 | Postulante | Entrar como `postulante@demo.local`. Línea de plazos y carga de «Ejercicios de algoritmos» |
| 6 a 8 | Tutor | Entrar como `tutor@demo.local`. Rechazar con motivo y registrar un seguimiento. Mostrar el correo que llegó |
| 8 a 9 | Postulante y tutor | Cargar la versión 2 y aprobarla. El avance sube de 35 % a 50 % |
| 9 a 10 | Coordinador | Pulsar «Revisar plazos ahora» dos veces: la segunda no crea alertas |
| 10 a 12 | Administrador | Bitácora, cambio de un criterio de riesgo, matriz en Excel e informe en PDF |

## Preguntas probables

**¿Cómo evitan alertas duplicadas?**
Cada alerta tiene una clave con la inscripción, la actividad, la fecha límite y el aviso. Esa columna es única en la base. Aunque el proceso corra dos veces, la segunda inserción no entra.

**¿Qué pasa si el servidor está apagado cuando toca una alerta?**
Al encenderse se ejecuta la tarea. Si faltan 4 días y el aviso de 5 nunca salió, se envía diciendo «En 4 días».

**¿Cómo se calcula el avance?**
Con las actividades aprobadas y sus pesos. Cargar un archivo no suma, porque podría ser rechazado.

**¿Por qué no guardan el avance en la base?**
Porque se calcula con las evidencias. Si se guardara, podría no coincidir con ellas.

**¿Qué impide que un postulante vea los documentos de otro?**
Los archivos no están en la carpeta web. La descarga pide sesión y `buscar_inscripcion` comprueba que el registro sea suyo. Si no lo es, responde 404.

**¿Ocultar un botón es seguridad?**
No. El menú solo ayuda al usuario. La protección está en el backend: se puede demostrar en `/docs` llamando a una ruta con otro rol.

**¿Cómo garantizan que la bitácora no se altere?**
Un disparador en PostgreSQL rechaza cualquier `UPDATE` o `DELETE`, incluso fuera de la aplicación. Un superusuario de la base sí podría quitarlo, por eso el acceso al servidor también se controla.

**¿Por qué no usaron microservicios?**
Los módulos comparten tablas y permisos, y el enunciado pide que estén integrados. Un monolito modular es más simple de mantener.

**¿Cómo crecería el sistema?**
Documentos en un almacenamiento de objetos como S3, el programador en un proceso aparte, HTTPS con un proxy y respaldos automáticos.

**¿Qué le falta?**
Recuperar la contraseña por correo, verificar el correo al registrarse y un antivirus para los archivos.
