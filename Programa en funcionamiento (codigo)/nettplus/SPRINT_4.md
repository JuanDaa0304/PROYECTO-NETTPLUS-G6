# NettPlus — Sprint 4

Base: commit `addce2c6444060e46f008d4073d9e973905eacfd` del ZIP original, idéntico a `main` al comparar con GitHub el 14/12/2026. No se realizó push.

## Instalación y ejecución (Windows PowerShell)

1. Detener el servidor. Si ya tienen una base de datos, copiar `data/nettplus.db` a un lugar seguro. No borrar la base existente.
2. Extraer este ZIP. Abrir una terminal en `Programa en funcionamiento (codigo)/nettplus` (o copiar los archivos modificados a la carpeta equivalente de su repositorio). Para conservar los datos de otra instalación, copiar su base existente a `data/nettplus.db` con el servidor detenido.
3. Ejecutar:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Abrir http://127.0.0.1:5000. Si ya existe `.venv`, basta activarlo e instalar los requisitos. La migración de SQLite crea la tabla de correcciones, vista de marcaciones vigentes y permiso en el arranque; no modifica los registros originales de asistencia. En una base existente, ingresar con una cuenta autorizada para administrar roles, abrir Cuentas y roles y habilitar **Corregir marcaciones** para el rol correspondiente, junto con **Ver marcaciones**. No se conceden permisos nuevos automáticamente a roles existentes. No ejecutar `cargar_demo.py` en producción.

## Trazabilidad de requisitos

| Jira | Requisitos | Implementación | Verificación |
|---|---|---|---|
| SCRUM-40 | RF-04-7 | Botón PDF en Parte diario, Nómina y Personal; logo, filtros, usuario, fecha; reutiliza consultas autorizadas; evento EXPORTACION_PDF | Generador PDF multipágina ejecutado; rutas y permisos pendientes de prueba Flask |
| SCRUM-41 | RF-01-1, RF-01-9, RF-01-10 | Lectura común Excel/CSV, encabezados de demos, validación y duplicados; conserva horarios vigentes y regla general | Siete Excel proporcionados y CSV de ejemplo procesados en SQLite temporal |
| SCRUM-42 | RF-05-5 | Historial: agregar, modificar, anular; motivo obligatorio; original inmutable; vista efectiva para estadísticas; permiso dinámico y CSRF; trazabilidad antes/después | Operaciones de servicio y conservación del original comprobadas en SQLite; interfaz y autorización HTTP pendientes |

## Resultados de pruebas locales de servicios

| Archivo | Resultado |
|---|---|
| marcaciones_demo_hoja_unica.xlsx | 1021 de 1023 cargadas |
| horarios_demo.xlsx | 13 de 16 cargados |
| solicitudes_demo.xlsx | 12 nuevas de 15 filas |
| solicitudes_demo_actualizacion.xlsx | 1 estado actualizado |
| marcaciones_demo_por_colaborador.xlsx | 343 de 345 cargadas (base independiente) |
| Marcaciones_prueba_NetPlus.xlsx | 144 de 148 cargadas |
| Reporte de Marcaciones_ejemplo_NetPlus.xlsx | 22 de 22 cargadas |
| Marcaciones_prueba_NetPlus.csv | 144 de 148 cargadas (base independiente) |

Las filas no cargadas se registran como incidencias según las validaciones existentes. Los siete Excel adjuntos coinciden byte a byte con los ejemplos del repositorio. Las pruebas se ejecutaron con SQLite temporal, los servicios reales y un sustituto mínimo de Flask para el contexto del generador PDF. Se comprobó agregar, modificar, anular, modificar una marcación agregada y conservar el original. También se comprobó la creación de un PDF multipágina y la compilación de Python. No se pudo ejecutar la suite pytest completa: Flask no estaba instalado en el entorno y no fue posible descargarlo. No se ha comprobado la interfaz en un navegador ni medido RNF-08 (5 segundos).

## Pruebas de aceptación en el equipo del grupo

```powershell
python -m pytest tests/test_sprint4.py -v
python -m pytest -v
```

- Con RR.HH. exportar Parte diario y Personal; con Contabilidad exportar Nómina. Abrir cada PDF, comparar filas y filtros con pantalla y revisar Trazabilidad. Con Jefe de área intentar cambiar el departamento en la URL; solo debe exportar su área.
- Importar los tres tipos de reporte desde Carga de archivos. Revisar vista previa, confirmar y consultar incidencias. Comparar los atrasos de una persona con horario individual y otra sin horario.
- Activar permiso de corrección desde Cuentas y roles. En Marcaciones, agregar una entrada o salida, modificarla y anularla. Revisar los cambios en indicadores y eventos de trazabilidad. Probar con un rol sin permiso y con un jefe de otro departamento.
- Verificar con la base de datos respaldada antes de reemplazar la instalación del grupo. Los archivos de ejemplo no se cargan automáticamente.

No marcar el sprint como finalizado hasta ejecutar la aceptación web con el equipo. No se incluyen funciones del Sprint 5.
