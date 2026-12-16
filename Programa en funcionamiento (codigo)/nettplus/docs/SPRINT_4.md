# NettPlus · Sprint 4 (versión con código estructurado MVC)

Esta carpeta tiene la misma funcionalidad que el repositorio, organizada en `controladores/`, `servicios/`,
`modelos/` y `vistas/`. Para ubicar cada botón nuevo en el código, ver también [MAPA_DE_PANTALLAS.md](MAPA_DE_PANTALLAS.md).

**Objetivo del sprint (Jira, SCRUM Sprint 4):** reportes en PDF, adaptar la importación al archivo real de NetPlus y
corrección de marcaciones.

| Jira | Historia | Requisitos | MoSCoW |
| --- | --- | --- | --- |
| SCRUM-40 | Exportar reportes a PDF | RF-04-7 | Should have |
| SCRUM-41 | Adaptar la importación al archivo real de NetPlus | RF-01-1, RF-01-9, RF-01-10 | Must have |
| SCRUM-42 | Registrar corrección de marcación | RF-05-5 | Could have |

---

## 1. Cómo actualizar una instalación que ya existe

1. Detener el servidor (`Ctrl + C`) y **copiar `datos/nettplus.db` a un lugar seguro** (respaldo).
2. Activar el entorno virtual y **volver a instalar los requisitos** (se agregó `reportlab` para los PDF):

   ```powershell
   .venv\Scripts\activate
   pip install -r requirements.txt
   python run.py
   ```

3. Al arrancar, la base se actualiza sola (no se borra nada):
   - se crea la tabla `correcciones_marcacion` y la vista `marcaciones_vigentes`;
   - se agrega el permiso **Corregir marcaciones** y, **una sola vez**, se le da al rol *Asistente de RR.HH.*
     (después se puede quitar o dar a otros roles en *Cuentas y roles → Roles y permisos*).

---

## 2. Qué se hizo, historia por historia

### SCRUM-40 · Exportar reportes a PDF (RF-04-7)

| Criterio de aceptación (Jira) | Cómo se cumple |
| --- | --- |
| Botón «Exportar a PDF» en Parte diario, Resumen de nómina y Personal | Botón junto a «Exportar a Excel» en las tres pantallas. Lleva los mismos filtros de la URL más `formato=pdf`. |
| Logo, título, filtros, fecha de generación y quién lo generó | Encabezado del PDF: logo de Nettplus, título, filtros y resumen, «Generado el … por …». Pie: «Página X de Y». |
| Respeta el alcance del usuario | El PDF sale de la misma consulta que la pantalla; el Jefe de área solo exporta su departamento aunque cambie la URL. |
| Cada exportación queda en la trazabilidad | Evento `EXPORTACION_PDF` («Exportó a PDF» en Trazabilidad). |

Si el PDF no se puede generar, el usuario vuelve a la misma pantalla, con sus filtros y un mensaje de error.

### SCRUM-41 · Adaptar la importación al archivo real de NetPlus (RF-01-1, RF-01-9, RF-01-10)

| Criterio de aceptación (Jira) | Cómo se cumple |
| --- | --- |
| Se reconocen los nombres reales de las columnas de los tres reportes | El reporte real (`Reporte de Marcaciones_ejemplo_NetPlus.xlsx`, anonimizado) se carga 22 de 22. Además se aceptan nombres alternativos de Z-BioTime («ID de Empleado», «Estado de Marcación», «Hora de Marcación»…). Los tres reportes se pueden subir en **Excel o CSV**. |
| Si el archivo trae el horario de cada persona, el atraso se mide contra ese horario; si no, contra la hora general | Se mantiene la regla RN-10 y se prueba con dos personas que entran a las 08:20: con horario 08:30 está a tiempo; sin horario (08:00 general) tiene 20 minutos de atraso. |
| Pruebas automáticas con una copia anonimizada del archivo real | `pruebas/test_sprint4.py` usa la copia anonimizada y los demás ejemplos de `datos/ejemplos/`. |

Otras validaciones agregadas:

- El **tipo de marcación** debe ser Entrada o Salida (también Check In / Check Out). Otro valor queda como incidencia.
- Las columnas obligatorias se revisan **en todas las hojas** del archivo, no solo en la primera.
- CSV: se detecta la codificación (UTF-8 o Windows-1252) y el separador (coma, punto y coma o tabulador).

### SCRUM-42 · Registrar corrección de marcación (RF-05-5)

| Criterio de aceptación (Jira) | Cómo se cumple |
| --- | --- |
| Desde la ficha o el historial se agrega, modifica o anula una marcación con motivo obligatorio | En **Marcaciones**: «Agregar marcación» (arriba) y «Corregir» en cada fila (modificar o anular). En la **ficha** del colaborador, botón «Corregir marcaciones de …». El motivo es obligatorio (hasta 500 caracteres). |
| Se conserva el valor original; la corrección se distingue en las consultas | `registros_asistencia` nunca se modifica. La marcación corregida aparece con la etiqueta **Corregida** (con el motivo al pasar el mouse) y en la tabla **Correcciones registradas** (antes, después, motivo y usuario). |
| Permiso propio configurable en Cuentas y roles | Permiso `corregir_marcaciones` («Corregir marcaciones»). |
| Cada corrección queda en la trazabilidad | Evento `CORRECCION_MARCACION`: «Corrección #N · Modificar · código · Antes: … · Después: … · Motivo: …». |

Reglas adicionales:

- Solo se corrige a colaboradores del propio alcance (un Jefe de área con el permiso, solo su área; si no, error 403).
- No puede quedar otra marcación vigente del mismo colaborador el mismo día a la misma hora.
- Volver a importar el mismo archivo no revive una marcación anulada ni duplica una corregida.
- Indicadores, alertas, parte diario, nómina y exportaciones usan la marcación corregida.
- El formulario lleva un token CSRF; sin él la corrección se rechaza (error 400).

---

## 3. Diseño

### Correcciones sin perder el original

```
registros_asistencia (lo que llegó de Z-BioTime, nunca cambia)
          │
          ├── correcciones_marcacion (solo inserción: AGREGAR / MODIFICAR / ANULAR, motivo, usuario, valor anterior)
          │
          ▼
marcaciones_vigentes (vista) = importadas sin corregir + última versión de cada corrección − anuladas
          │
          ▼
Historial, ficha, parte diario, indicadores, alertas, nómina y exportaciones
```

- Cada marcación tiene un identificador estable `id_marcacion`: el `id_registro` si vino de Z-BioTime, o el número de la
  corrección en negativo si se agregó a mano. Así una marcación agregada también se puede modificar o anular después.
- La corrección se guarda en una transacción `BEGIN IMMEDIATE`, para que dos personas no corrijan la misma marcación a la vez.

### Un solo camino para Excel y PDF

`exportar_servicio.enviar_reporte(...)` recibe título, filtros, encabezados y filas, y según `?formato=pdf` llama a
`libro()` (Excel) o a `pdf_servicio.generar_pdf()` (PDF). Así los dos formatos muestran exactamente los mismos datos.

### Mapa de archivos del Sprint 4

| Archivo | Qué contiene |
| --- | --- |
| `app/servicios/lector_archivos_servicio.py` | **Nuevo.** Lee Excel o CSV y devuelve siempre `{hoja: tabla}`. |
| `app/servicios/importacion_servicio.py` | Usa el lector común; columnas alternativas; valida el tipo de marcación y las columnas de todas las hojas. |
| `app/servicios/horarios_servicio.py`, `novedades_servicio.py` | Mensaje de archivo ilegible común (ya aceptan CSV por el lector). |
| `app/servicios/pdf_servicio.py` | **Nuevo.** Genera el PDF (encabezado, tabla paginada, «Página X de Y»). |
| `app/servicios/exportar_servicio.py` | `enviar_reporte()` elige Excel o PDF; `texto_generado()` común a los dos. |
| `app/controladores/informes_controlador.py`, `nomina_controlador.py`, `personal_controlador.py` | Exportan con `enviar_reporte()`. |
| `app/servicios/correccion_servicio.py` | **Nuevo.** Reglas de las correcciones (`registrar_correccion`). |
| `app/modelos/correccion_modelo.py` | **Nuevo.** SQL de las correcciones. |
| `app/modelos/asistencia_modelo.py`, `colaborador_modelo.py` | Leen la vista `marcaciones_vigentes`. |
| `app/controladores/marcaciones_controlador.py` | Ruta `POST /marcaciones/corregir` y lista de correcciones del colaborador. |
| `app/seguridad.py` | `token_csrf()` y `csrf_valido()`. |
| `app/modelos/base_datos.py` | Tabla `correcciones_marcacion`, vista `marcaciones_vigentes`, permiso `corregir_marcaciones` y su migración. |
| `app/controladores/auditoria_controlador.py` | Nombres de los eventos `EXPORTACION_PDF` y `CORRECCION_MARCACION`. |
| `app/vistas/…` | Botones PDF, formularios de corrección, etiqueta «Corregida», ayuda y carga de CSV. |
| `pruebas/test_sprint4.py` | **Nuevo.** 36 pruebas de aceptación del sprint. |

---

## 4. Pruebas

```powershell
python -m pytest -v                       # toda la suite (73 pruebas)
python -m pytest pruebas/test_sprint4.py -v # solo el Sprint 4 (36 pruebas)
```

Resultado al cerrar el sprint: **73 pruebas pasan** (37 anteriores + 36 del Sprint 4).

| Grupo | Qué se prueba |
| --- | --- |
| SCRUM-41 | Reporte real 22/22; los cinco archivos de marcaciones de ejemplo cargan y no se duplican al repetir; CSV con `;` y Windows-1252; columnas alternativas; tipo no válido como incidencia; horarios y solicitudes en CSV; atraso con horario individual y con la hora general. |
| SCRUM-40 | PDF en las tres pantallas con su evento; Excel sigue igual; botones visibles; el Jefe solo exporta su área aunque cambie la URL; si el PDF falla se vuelve a la pantalla con los filtros; PDF de varias páginas. |
| SCRUM-42 | Modificar conserva el original; anular quita de las consultas; agregar y luego modificar lo agregado; mensajes claros para datos no válidos; misma hora rechazada; fuera de alcance; re-importar no revive lo anulado; el parte diario cambia; flujo web completo con CSRF y trazabilidad; permiso y token obligatorios; el Jefe no corrige otra área; no se redirige a otro sitio; migración de una base anterior. |

### Prueba manual sugerida para la presentación

1. Ingresar como `admin` / `admin123` (Asistente de RR.HH.) y cargar `datos/ejemplos/marcaciones_demo_hoja_unica.xlsx`,
   `horarios_demo.xlsx` y `solicitudes_demo.xlsx`. Probar también `Marcaciones_prueba_NetPlus.csv`.
2. **PDF:** en Parte diario, Personal y (como `contabilidad` / `conta123`) Resumen de nómina, pulsar «Exportar a PDF».
   Revisar que coincide con la pantalla. Como `jefe` / `jefe123`, cambiar `departamento=` en la URL: solo sale Logística.
3. **Corrección:** en Marcaciones buscar el código `11`, pulsar «Corregir» en una fila, cambiar la hora y escribir el
   motivo. Ver la etiqueta «Corregida» y la tabla «Correcciones registradas». Anular otra fila y agregar una salida.
4. Abrir **Trazabilidad** y filtrar por «Corrigió una marcación» y «Exportó a PDF».
5. En **Cuentas y roles**, quitar «Corregir marcaciones» al Asistente y comprobar que desaparecen los formularios.

---

## 5. Pendiente y supuestos

- Los reportes reales de **horarios** y **solicitudes** de Z-BioTime todavía no llegan de NetPlus; se mantienen los
  nombres de columna supuestos del Sprint 3 (diccionarios `COLUMNAS` de `horarios_servicio.py` y `novedades_servicio.py`).
- La corrección se hace marcación por marcación (no hay corrección masiva).
- Fuera del alcance de este sprint (Sprint 5): cierre de periodo, cuentas y roles avanzados y trazabilidad extendida.
