# Cambios de NettPlus

## Sprint 5 y reunión con NetPlus · 22/12/2026

- Turnos asignados a mano, tolerancia por días, regreso del almuerzo, horas sin almuerzo y horas extras con aprobación.
- Mi área, registro y aprobación de solicitudes, novedades revisadas (SCRUM-44) y cierre de periodo (SCRUM-43).
- Salida de personal: último día, motivo y reactivación, sin eliminar a nadie. Permiso nuevo `gestionar_salidas`.
- Respaldos y preparación para HTTPS (parte de SCRUM-45). PDF también en Marcaciones y en Permisos y horas extras.
- Se retiran `sistema_controlador.py` y `proximamente.html`: ya no hay opciones pendientes en el menú.
- Detalle en [SPRINT_5.md](SPRINT_5.md).

## Reorganización de carpetas · 15/12/2026

Misma funcionalidad (73 pruebas pasan); solo cambia dónde está cada archivo, siguiendo MVC.

| Antes | Ahora |
| --- | --- |
| `app/vistas/<pantalla>/` | `app/vistas/pantallas/<pantalla>/` |
| `app/vistas/partials/`, `app/vistas/errores/` | `app/vistas/comunes/`, `app/vistas/comunes/errores/` |
| `app/static/css`, `js`, `img` | `app/recursos/estilos`, `scripts`, `imagenes` (URL `/recursos/...`) |
| `app/datos_demo.py` | `app/servicios/datos_demo_servicio.py` |
| `data/` (base y ejemplos) | `datos/` (`datos/nettplus.db`, `datos/ejemplos/`, `datos/generadores/`) |
| `tests/` | `pruebas/` |
| `MAPA_DE_PANTALLAS.md`, `SPRINT_4.md`, `CHANGELOG.md` | `docs/` |

Si ya tenías una base de datos, muévela de `data/nettplus.db` a `datos/nettplus.db`.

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
- `pruebas/test_sprint4.py` con 36 pruebas de aceptación.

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
