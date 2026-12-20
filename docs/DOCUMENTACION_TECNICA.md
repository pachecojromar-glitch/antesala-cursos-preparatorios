# Documentación técnica

## 1. Qué resuelve

Antesala reemplaza el seguimiento manual de los cursos preparatorios. Cada entrega, revisión, contacto y cambio de estado se guarda en la base de datos. A partir de esos registros se calculan el avance, el riesgo, las alertas, el dashboard y los reportes.

## 2. Arquitectura

Es una aplicación en tres capas. Elegimos un solo servicio (monolito modular) porque los módulos comparten las mismas tablas y las mismas reglas de permisos. Separarlos en microservicios habría agregado llamadas de red sin ningún beneficio para este tamaño.

```mermaid
flowchart LR
  N[Navegador<br>HTML, CSS, JS] -->|JSON y archivos<br>con token JWT| A[API FastAPI]
  A --> B[(PostgreSQL)]
  A --> F[Carpeta privada<br>de documentos]
  T[Programador<br>APScheduler] --> A
  A -->|SMTP| C[Servidor de correo]
```

Camino de una petición:

1. `seguridad.py` valida el token y el **rol** (qué puede hacer).
2. `schemas.py` valida los **datos** que llegan.
3. `permisos.py` comprueba el **alcance** (sobre qué registros).
4. El router ejecuta la acción y anota en la bitácora, en la misma transacción.
5. Los correos se envían después de guardar.

## 3. Módulos

| Módulo | Archivos | Parte del enunciado |
|---|---|---|
| Acceso y usuarios | `routers/acceso.py`, `seguridad.py`, `permisos.py` | 1 |
| Programas, convocatorias y cursos | `routers/academico.py` | 1 |
| Postulantes y evidencias | `routers/proceso.py`, `services/archivos.py` | 2 |
| Seguimiento e historial | `routers/proceso.py`, `services/auditoria.py` | 3 |
| Notificaciones, alertas y riesgo | `services/notificaciones.py`, `services/avance.py` | 4 |
| Dashboard | `routers/gestion.py` | 5 |
| Reportes | `services/reportes.py` | 6 |
| Pruebas | `backend/tests` | 7 |

## 4. Roles

| Acción | Administrador | Coordinador | Tutor | Postulante |
|---|---|---|---|---|
| Ver postulantes | Todos | Los de sus programas | Los asignados | Solo su proceso |
| Crear usuarios del equipo | Sí | No | No | No |
| Cambiar criterios de riesgo y alertas | Sí | No | No | No |
| Cambiar el coordinador de un programa | Sí | No | No | No |
| Crear programas, convocatorias y cursos | No, solo consulta | Sí | No | No |
| Asignar tutor y cambiar el estado | No | Sí | No | No |
| Revisar evidencias | No | Sí | Sí | No |
| Registrar seguimientos | No | No | Sí | Solo responde |
| Cargar evidencias | No | No | No | Sí |
| Dashboard y reportes | Global | Sus programas | Sus postulantes | No |
| Bitácora completa | Sí | No | No | No |

El menú oculta lo que no corresponde, pero la protección real está en el backend. Si alguien pide por la API un registro ajeno, recibe 404: así no se revela que existe.

## 5. Modelo de datos

```mermaid
erDiagram
  USUARIOS ||--o| POSTULANTES : "ficha personal"
  USUARIOS ||--o{ PROGRAMAS : coordina
  USUARIOS ||--o{ CURSOS : administra
  PROGRAMAS ||--o{ CONVOCATORIAS : abre
  CONVOCATORIAS ||--o{ CONVOCATORIA_CURSO : exige
  CURSOS ||--o{ CONVOCATORIA_CURSO : "se asigna a"
  CURSOS ||--o{ ACTIVIDADES : contiene
  POSTULANTES ||--o{ INSCRIPCIONES : realiza
  CONVOCATORIAS ||--o{ INSCRIPCIONES : recibe
  USUARIOS |o--o{ INSCRIPCIONES : "es tutor de"
  INSCRIPCIONES ||--o{ EVIDENCIAS : entrega
  ACTIVIDADES ||--o{ EVIDENCIAS : "se cumple con"
  INSCRIPCIONES ||--o{ SEGUIMIENTOS : tiene
  INSCRIPCIONES |o--o{ NOTIFICACIONES : genera
  INSCRIPCIONES |o--o{ BITACORA : registra
  USUARIOS |o--o{ BITACORA : ejecuta
```

| Tabla | Contenido |
|---|---|
| `usuarios` | Cuenta, rol, contraseña cifrada y último ingreso |
| `postulantes` | Datos personales (1 a 1 con `usuarios`) |
| `programas`, `convocatorias` | Oferta académica, fechas y avance mínimo |
| `cursos`, `actividades` | Contenido, pesos y fechas límite |
| `convocatoria_curso` | Relación muchos a muchos, con el peso de cada curso |
| `inscripciones` | Postulante dentro de una convocatoria, con tutor y estado |
| `evidencias` | Cada versión entregada, su revisión y su huella SHA-256 |
| `seguimientos` | Contactos numerados por postulante |
| `notificaciones` | Cola de correos, con clave única contra duplicados |
| `bitacora` | Auditoría de solo inserción |
| `parametros` | Criterios de riesgo y días de alerta |

**Normalización.** El modelo está en tercera forma normal. El avance y el cumplimiento **no** se guardan porque se pueden calcular; guardarlos permitiría que no coincidan con las entregas. La única excepción es `inscripciones.ultimo_riesgo`, que sirve para detectar cuándo cambia el nivel y anotarlo en el historial. La pantalla siempre muestra el riesgo recién calculado.

**Restricciones en la base.** Hay llaves foráneas, valores únicos y reglas `CHECK` para roles, estados, fechas y porcentajes. El esquema completo está en [`base_datos/esquema.sql`](../base_datos/esquema.sql).

## 6. Reglas de cálculo

### Avance

Solo suma lo **aprobado**.

```
avance del curso = peso de sus actividades aprobadas / peso total de sus actividades × 100
avance total     = suma(avance del curso × peso del curso) / suma(pesos de los cursos)
```

Ejemplo: Mateo aprobó una actividad de 30 % en un curso y una de 40 % en el otro. Cada curso pesa 50 %, entonces su avance es 30 × 0,5 + 40 × 0,5 = **35 %**.

### Aprobación automática

El proceso pasa a «Aprobado» cuando cada curso llega a su mínimo, no faltan actividades obligatorias y el avance total alcanza el mínimo de la convocatoria. «No aprobado» y «Retirado» los decide el coordinador y debe escribir el motivo.

### Cumplimiento

Entregas hechas a tiempo entre las que ya se entregaron o ya vencieron. Una entrega tardía se acepta, pero queda marcada como fuera de plazo. Una entrega rechazada no cuenta como entregada.

### Riesgo

El administrador puede cambiar los valores en «Riesgo y alertas».

| Nivel | Basta con que se cumpla uno de estos criterios | Valor inicial |
|---|---|---|
| Alto | Actividades vencidas sin entregar | 1 |
| Alto | Días seguidos sin actividad, si le falta entregar algo | 15 |
| Alto | Seguimientos seguidos sin respuesta | 2 |
| Medio | Días que faltan para una entrega pendiente | 5 |
| Medio | Entregas pendientes en los próximos 15 días | 3 |
| Medio | Puntos del avance por debajo de lo esperado | 20 |
| Bajo | No cumple ninguno de los anteriores | |

El **avance esperado** es el porcentaje de tiempo transcurrido entre la inscripción y el cierre. La ficha muestra siempre los motivos del nivel.

## 7. Alertas sin duplicados

La tarea diaria corre a las 07:00 y también al encender el servidor. Para cada actividad sin entregar busca qué aviso corresponde (15, 10, 5, 3 o 1 día).

- Cada notificación tiene una **clave única**: `ALERTA:inscripción:actividad:fecha límite:aviso`. Si ya existe, la base no acepta otra igual.
- Si el servidor estuvo apagado el día exacto, el aviso sale al encenderlo, con los días reales que faltan.
- Si el coordinador cambia la fecha límite, la clave cambia y se vuelve a avisar.
- El correo se guarda primero en la base y se envía después. Si el envío falla, se reintenta cada 5 minutos, hasta 5 veces.

## 8. Seguridad

| Riesgo | Medida |
|---|---|
| Robo de contraseñas | Se guardan cifradas con bcrypt |
| Adivinar contraseñas | Bloqueo de 15 minutos tras 5 intentos |
| Sesiones viejas | El token vence en 8 horas y deja de valer si cambia la contraseña o se desactiva la cuenta |
| Ver datos ajenos | Toda consulta pasa por `permisos.py` |
| Documentos públicos | Se guardan fuera de la carpeta web, con nombre aleatorio, y se entregan solo con sesión y permiso |
| Archivos peligrosos | Se revisan extensión, contenido y tamaño (10 MB), y siempre se descargan en lugar de abrirse |
| Inyección SQL | Consultas con parámetros mediante SQLAlchemy |
| Código en textos (XSS) | La interfaz escapa todo lo que muestra y aplica una política CSP |
| Fórmulas en Excel | Los textos se escriben como texto, nunca como fórmula |
| Alterar la auditoría | Un disparador de la base impide modificar o borrar la bitácora |

## 9. Decisiones principales

| Decisión | Motivo |
|---|---|
| FastAPI | Valida los datos y genera la documentación de la API |
| PostgreSQL | Relaciones, restricciones y disparadores. SQLite queda para probar sin instalar nada |
| JavaScript sin framework | Pocas pantallas y ningún paso de compilación |
| Fechas en hora de Ecuador | Los plazos se cumplen por día local y Ecuador no cambia de horario |
| Evidencias por versiones | Un rechazo no se pierde cuando llega la corrección |
| Notas internas del tutor | El postulante ve compromisos y recomendaciones, pero no las observaciones |

## 10. Limitaciones

- El programador de alertas vive dentro de la aplicación, así que debe ejecutarse un solo proceso. Con varios servidores convendría separarlo.
- No hay recuperación de contraseña por correo: la restablece el administrador.
- El correo del postulante no se verifica al registrarse.
- Las fechas límite son del curso. Si dos convocatorias comparten un curso, comparten sus fechas.
- Para producción falta HTTPS (con un proxy como Nginx), respaldos automáticos y antivirus para los archivos.
