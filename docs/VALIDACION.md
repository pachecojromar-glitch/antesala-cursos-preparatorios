# Evidencias de validación

Hay 50 pruebas automáticas en `backend/tests/test_plataforma.py`. Se ejecutaron con SQLite y con PostgreSQL 16, y todas pasaron. El resultado está en [`evidencias/resultado_pruebas.txt`](evidencias/resultado_pruebas.txt).

| N.º | Comprobación de la Parte 7 | Prueba automática | Captura |
|---|---|---|---|
| 1 | Registro e inicio de sesión por rol | `test_los_roles_inician_sesion`, `test_registro_rechaza_duplicados_y_claves_debiles`, `test_bloqueo_tras_cinco_intentos` | [04](evidencias/04_registro.png) |
| 2 | Control de acceso | `test_cada_rol_solo_usa_lo_suyo`, `test_todas_las_rutas_piden_sesion`, `test_nadie_ve_datos_ajenos` | [01](evidencias/01_panel_coordinador.png), [14](evidencias/14_panel_administrador.png) |
| 3 | Programas, convocatorias y cursos | `test_reglas_de_cursos_y_ponderaciones` | [02](evidencias/02_crear_actividad.png), [03](evidencias/03_programas.png) |
| 4 | Inscripción | `test_inscripcion` | [10](evidencias/10_postulante_aprobada.png) |
| 5 | Carga, revisión y aprobación de evidencias | `test_flujo_completo_hasta_aprobar`, `test_archivos_no_permitidos_y_almacenamiento_privado` | [05](evidencias/05_evidencias_por_revisar.png), [06](evidencias/06_rechazar_evidencia.png) |
| 6 | Seguimientos y observaciones | `test_seguimientos` | [07](evidencias/07_registrar_seguimiento.png) |
| 7 | Historial de trazabilidad | `test_historial_completo_y_bitacora_protegida` | [09](evidencias/09_historial_trazabilidad.png), [16](evidencias/16_bitacora.png) |
| 8 | Porcentaje de avance | `test_flujo_completo_hasta_aprobar` | [10](evidencias/10_postulante_aprobada.png) |
| 9 | Clasificación de riesgo | `test_clasificacion_de_riesgo` (12 casos), `test_los_criterios_son_configurables` | [11](evidencias/11_ficha_riesgo_alto.png), [12](evidencias/12_postulantes_riesgo_alto.png), [15](evidencias/15_criterios_riesgo.png) |
| 10 | Notificaciones y alertas | `test_alertas_en_15_10_5_3_y_1_dias_sin_duplicados`, `test_correos_por_evento`, `test_correo_con_error_se_reintenta` | [08](evidencias/08_notificaciones_postulante.png), [17](evidencias/17_alertas_enviadas.png) |
| 11 | Indicadores del dashboard | `test_el_dashboard_cambia_con_las_operaciones` | [01](evidencias/01_panel_coordinador.png) |
| 12 | Reportes PDF y Excel | `test_reportes`, `test_reportes_vacios_y_textos_largos` | [13](evidencias/13_reportes.png) |

La prueba de alertas simula 45 días seguidos con dos ejecuciones por día. Comprueba que cada actividad genera exactamente cinco avisos y que la segunda ejecución del día no crea ninguno.

Diseño adaptable: [18](evidencias/18_movil_mi_avance.png). Reportes descargados de la aplicación: [`reportes_ejemplo`](reportes_ejemplo).

## Recorrido en el navegador

También se hizo el proceso completo con PostgreSQL y un servidor de correo local:

1. El coordinador creó un curso, una actividad, un programa y una convocatoria. El sistema rechazó una ponderación de 90 % y aceptó 100 %.
2. Una postulante nueva se registró, se inscribió y cargó su certificado.
3. El coordinador asignó un tutor. El tutor rechazó la evidencia y registró un seguimiento.
4. La postulante respondió y cargó la versión 2. El tutor la aprobó y el proceso pasó solo a «Aprobado».
5. Todos los correos en cola llegaron al servidor de prueba, sin duplicados.

## Pendiente de comprobar

- Levantar el proyecto con `docker compose up --build` en la computadora de la defensa.
- Enviar un correo a una cuenta real, si se configura un servidor SMTP externo.
