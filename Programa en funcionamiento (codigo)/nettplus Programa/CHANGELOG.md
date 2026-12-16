# Cambios de NettPlus

## Sprint 4 · 15/12/2026

### Agregado
- **SCRUM-40 (RF-04-7)** Exportar a PDF en Parte diario, Resumen de nómina y Personal (`app/servicios/pdf_servicio.py`).
  El PDF lleva logo, título, filtros, fecha, usuario y «Página X de Y», y deja el evento `EXPORTACION_PDF`.
- **SCRUM-41 (RF-01-1, RF-01-9, RF-01-10)** Carga de los tres reportes en CSV además de Excel
  (`app/servicios/lector_archivos_servicio.py`), nombres de columna alternativos de Z-BioTime y validación del tipo de marcación.
- **SCRUM-42 (RF-05-5)** Corrección de marcaciones (agregar, modificar, anular) con motivo obligatorio, permiso
  `corregir_marcaciones`, protección CSRF y evento `CORRECCION_MARCACION`
  (`app/servicios/correccion_servicio.py`, `app/modelos/correccion_modelo.py`).
- Tabla `correcciones_marcacion` (solo inserción) y vista `marcaciones_vigentes`.
- `tests/test_sprint4.py` con 36 pruebas de aceptación.

### Cambiado
- Las consultas, indicadores, alertas, parte diario, nómina y exportaciones leen `marcaciones_vigentes`
  (las marcaciones importadas no se modifican nunca).
- `exportar_servicio.enviar_reporte()` entrega Excel o PDF desde los mismos datos.
- El permiso «Exportar a Excel» ahora se llama «Exportar reportes» (cubre Excel y PDF).
- Las columnas obligatorias se revisan en todas las hojas del archivo.
- `requirements.txt`: se agrega `reportlab`.
- Prueba de formato no admitido: usa `.txt` (el `.csv` ahora es válido).

### Migración
- Al arrancar se crean la tabla, la vista y el permiso. El permiso se da una sola vez al rol Asistente de RR.HH.;
  después manda lo que se configure en «Cuentas y roles».
