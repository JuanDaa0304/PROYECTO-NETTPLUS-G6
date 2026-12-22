# Mapa de pantallas: de un clic al código

## La regla para encontrar cualquier cosa

En el HTML, cada botón o enlace dice algo como `url_for('personal.ficha')`. Se lee así:

| Parte | Qué es | Dónde está |
| --- | --- | --- |
| `personal` | el archivo | `app/controladores/personal_controlador.py` |
| `ficha` | la función | `def ficha(...)` dentro de ese archivo |

Al final de la función está `render_template("pantallas/personal/ficha.html")`: esa es la pantalla que se abre, en `app/vistas/pantallas/personal/ficha.html`.

## Si el profe señala un panel y pregunta «¿a dónde me manda?»

1. **Mirar la dirección del navegador** y buscarla en la tabla de abajo: dice el controlador y la vista.
2. **Buscar el texto del panel** en VS Code con `Ctrl + Shift + F` (por ejemplo «Más puntuales»). Sale el HTML.
3. **Ver el `url_for('archivo.funcion')`** de ese panel. En el Inicio, encima de cada panel hay un comentario `PANEL` que ya lo dice.
4. **Abrir el controlador** con `Ctrl + P` y mostrar la función. Su comentario dice desde dónde se llega, qué hace y a dónde manda.

## Menú lateral

Las opciones del menú están en `app/seguridad.py`, en la lista `MENU`, y las dibuja `app/vistas/base.html`.

| Menú | Dirección | Controlador | Función | Vista |
| --- | --- | --- | --- | --- |
| Inicio | `/` | panel_controlador.py | `inicio()` | panel/inicio.html |
| Mi área | `/mi-area/` | area_controlador.py | `tablero()` | area/tablero.html |
| Carga de archivos | `/cargas/nueva` | importacion_controlador.py | `cargar()` | importacion/cargar.html |
| Registro de cargas | `/cargas/` | importacion_controlador.py | `registro()` | importacion/registro.html |
| Alertas | `/alertas/` | alertas_controlador.py | `lista()` | alertas/lista.html |
| Personal | `/personal/` | personal_controlador.py | `lista()` | personal/lista.html |
| Marcaciones | `/marcaciones/` | marcaciones_controlador.py | `historial()` | marcaciones/historial.html |
| Permisos y horas extras | `/novedades/` | novedades_controlador.py | `lista()` | novedades/lista.html |
| Horarios y turnos | `/novedades/horarios` | novedades_controlador.py | `horarios()` | novedades/horarios.html |
| Horas extras | `/horas-extras/` | area_controlador.py | `extras()` | area/extras.html |
| Parte diario | `/informes/parte-diario` | informes_controlador.py | `parte_diario()` | informes/parte_diario.html |
| Indicadores | `/indicadores/` | indicadores_controlador.py | `tablero()` | indicadores/tablero.html |
| Resumen de nómina | `/nomina/` | nomina_controlador.py | `resumen()` | nomina/resumen.html |
| Cierre de periodo | `/cierre/` | cierre_controlador.py | `ver()` | cierre/ver.html |
| Cuentas y roles | `/cuentas/` | cuentas_controlador.py | `usuarios()` | cuentas/usuarios.html |
| Parámetros y feriados | `/parametros/` | parametros_controlador.py | `editar()` | parametros/editar.html |
| Trazabilidad | `/trazabilidad/` | auditoria_controlador.py | `linea_tiempo()` | auditoria/linea_tiempo.html |
| Respaldos | `/respaldos/` | respaldos_controlador.py | `lista()` | respaldos/lista.html |
| Ayuda y recorrido | `/ayuda/` | ayuda_controlador.py | `inicio()` | ayuda/inicio.html |

## Paneles del Inicio

Todos están en `app/vistas/pantallas/panel/inicio.html`. Sus datos salen de `inicio()` en `panel_controlador.py`.

| Panel | Al hacer clic manda a | De dónde sale el dato |
| --- | --- | --- |
| Tarjetas Asistencia, Puntualidad y Atrasos | Indicadores: `indicadores.tablero` | `estadisticas_servicio.comparar_periodos()` |
| Tarjeta Faltas sin justificar | Alertas: `alertas.lista` | `estadisticas_servicio.comparar_periodos()` |
| Tarjeta Horas extras aprobadas | Permisos y horas extras: `novedades.lista` | `estadisticas_servicio.comparar_periodos()` |
| Tarjeta Colaboradores | Personal: `personal.lista` | `estadisticas_servicio.comparar_periodos()` |
| Dona «Estado del (fecha)» | Parte diario: `informes.parte_diario` | `asistencia_servicio.parte_diario()` |
| Puntualidad y asistencia por día | no tiene clic | `estadisticas_servicio.por_dia()` |
| Más puntuales y Más atrasos | Ficha de la persona: `personal.ficha` | `estadisticas_servicio.ranking()` |
| Por departamento | no tiene clic | `estadisticas_servicio.por_departamento()` |
| Alertas, «Ver todas» | Alertas: `alertas.lista` | `alertas_servicio.resumen_para()` |
| Último día en mi área (solo Jefe de área) | Mi área: `area.tablero` | `asistencia_servicio.parte_diario()` |
| Marcaciones por día | no tiene clic | `asistencia_modelo.por_dia()` |
| Nómina del corte | Resumen de nómina: `nomina.resumen` | `novedad_modelo.contar_pendientes()` |
| Cuentas y seguridad, «Administrar» | Cuentas y roles: `cuentas.usuarios` | `usuario_modelo` y `auditoria_modelo` |
| Últimas cargas, un archivo | Detalle de la carga: `importacion.detalle` | `importacion_modelo.listar()` |

## Botones y formularios

| Botón | Manda a | Termina en |
| --- | --- | --- |
| Ingresar | `auth.login` | Inicio |
| Cerrar sesión | `auth.logout` | Pantalla de ingreso |
| Nombre del usuario (arriba) | `perfil.ver` | perfil/ver.html |
| Campanita | `alertas.recientes` (la llama `nettplus.js`) | Datos JSON, no cambia de pantalla |
| Buscar (Ctrl + K) | `buscar.buscar` (la llama `nettplus.js`) | Datos JSON, no cambia de pantalla |
| Revisar archivo | `importacion.cargar` (POST) | Vista previa |
| Confirmar y guardar | `importacion.confirmar` | Detalle de la carga |
| Cancelar (vista previa) | `importacion.cancelar` | Carga de archivos |
| Ver ficha | `personal.ficha` | personal/ficha.html |
| Agregar nota | `personal.agregar_nota` | Vuelve a la ficha |
| Nueva cuenta o Editar | `cuentas.editar` | cuentas/editar_usuario.html |
| Restablecer contraseña | `cuentas.restablecer_clave` | Vuelve a la cuenta |
| Nuevo rol o Editar permisos | `cuentas.editar_rol` | cuentas/editar_rol.html |
| Exportar a Excel | función `exportar()` de cada controlador (en Parte diario, `exportar_parte()`) | Descarga un Excel |
| Exportar a PDF (Sprint 4) | la misma función `exportar()` con `?formato=pdf` → `exportar_servicio.enviar_reporte()` → `pdf_servicio.generar_pdf()` | Descarga un PDF (Parte diario, Nómina, Personal, Marcaciones y Permisos) |
| Agregar marcación (Sprint 4) | `marcaciones.corregir` (POST, acción AGREGAR) → `correccion_servicio.registrar_correccion()` | Vuelve a Marcaciones con los mismos filtros |
| Corregir → Modificar / Anular (Sprint 4) | `marcaciones.corregir` (POST, acción MODIFICAR o ANULAR) | Vuelve a Marcaciones con los mismos filtros |
| Corregir marcaciones de … (ficha, Sprint 4) | `marcaciones.historial` con el código del colaborador | marcaciones/historial.html |
| Registrar salida / Reactivar (Sprint 5) | `personal.registrar_salida` / `personal.reactivar` (POST) → `salidas_servicio` | Vuelve a la ficha |
| Asignar turno (Sprint 5) | `turnos.asignar` (POST) → `turnos_servicio.asignar()` | Vuelve a Horarios y turnos |
| Cambiar fecha final / Quitar (Sprint 5) | `turnos.terminar` / `turnos.quitar` (POST) | Vuelve a Horarios y turnos |
| Crear o editar un turno (Sprint 5) | `turnos.guardar` (POST) → `turnos_servicio.guardar_turno()` | Vuelve a Horarios y turnos |
| Registrar solicitud (Sprint 5) | `novedades.registrar` (POST) → `solicitudes_servicio.registrar()` | Vuelve a Permisos y horas extras |
| Aprobar / Rechazar solicitud (Sprint 5) | `novedades.decidir` (POST) | Vuelve a Permisos y horas extras |
| Revisar (Sprint 5) | `novedades.revisar` (POST) | Vuelve a Permisos y horas extras |
| Aprobar / Rechazar horas extras (Sprint 5) | `area.decidir_extra` (POST) → `solicitudes_servicio.decidir_extra()` | Vuelve a Horas extras |
| Cerrar / Reabrir periodo (Sprint 5) | `cierre.cerrar` / `cierre.reabrir` (POST) → `cierre_servicio` | Vuelve a Cierre de periodo |
| Crear respaldo ahora (Sprint 5) | `respaldos.crear` (POST) → `respaldos_servicio.crear()` | Vuelve a Respaldos |
| Cambiar un filtro en una lista (se aplica solo) | la misma función de la lista, con los filtros en la URL | La misma pantalla |

## Ejemplo completo para explicar

**Clic en un colaborador del panel «Más puntuales»:**

1. **Vista:** en `pantallas/panel/inicio.html` el nombre tiene `url_for('personal.ficha', id_colaborador=...)`.
2. **Dirección:** eso genera, por ejemplo, `/personal/4`.
3. **Seguridad:** `@login_requerido("ver_personal")` revisa que haya sesión y que el rol tenga ese permiso.
4. **Controlador:** se ejecuta `ficha("4")` en `personal_controlador.py`.
5. **Servicio:** `estadisticas_servicio.evaluar()` calcula atrasos, faltas y puntualidad.
6. **Modelo:** `asistencia_modelo`, `horario_modelo` y `novedad_modelo` leen la base con SQL.
7. **Vista:** `render_template("pantallas/personal/ficha.html", ...)` dibuja la ficha.

## Preguntas que pueden hacer

| Pregunta | Respuesta corta |
| --- | --- |
| ¿Es MVC? | Sí. `modelos` (datos), `vistas` (pantallas) y `controladores` (reciben el clic). Agregamos `servicios` para los cálculos, así los controladores quedan cortos. |
| ¿Dónde está el SQL? | En `modelos/`. |
| ¿Dónde se crean las tablas? | `modelos/base_datos.py`, en `ESQUEMA`. |
| ¿Qué es un Blueprint (`bp`)? | Agrupa las direcciones de un módulo. `app/__init__.py` los conecta todos. |
| ¿Qué hace `@bp.route`? | Une una dirección URL con la función de abajo. |
| ¿Qué hace `@login_requerido`? | Es el candado: revisa la sesión y el permiso antes de entrar. |
| ¿Diferencia entre GET y POST? | GET pide una pantalla; POST envía un formulario. |
| ¿Dónde se calcula un atraso? | `estadisticas_servicio.evaluar()`: lo usan los indicadores, el parte diario, la nómina y Mi área. |
| ¿Cómo cambio la tolerancia de 5 minutos? | En la pantalla «Parámetros y feriados»; no está en el código. |
| ¿Dónde se guardan las contraseñas? | En la tabla `usuarios`, cifradas con hash (Werkzeug). |
| ¿Qué es `{% extends "base.html" %}`? | La vista usa el marco común: menú y barra de arriba. |
| ¿Cómo se corrige una marcación sin perder la original? (Sprint 4) | Cada corrección es una fila nueva en `correcciones_marcacion`; la vista `marcaciones_vigentes` muestra la última versión. `registros_asistencia` no se toca. |
| ¿Dónde se arma el PDF? (Sprint 4) | `servicios/pdf_servicio.py` con ReportLab; recibe las mismas filas que el Excel. |
| ¿Cómo se lee un CSV? (Sprint 4) | `servicios/lector_archivos_servicio.py` detecta la codificación y el separador y lo entrega igual que una hoja de Excel. |
| ¿Qué es el token CSRF? (Sprint 4) | Un código secreto de la sesión que va oculto en el formulario de corrección; si no coincide, el servidor rechaza el envío (400). |
