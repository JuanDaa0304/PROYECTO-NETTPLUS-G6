# NettPlus · Sistema de gestión y análisis de asistencia

Aplicación web para NetPlus que importa los reportes de marcaciones de **Z-BioTime**, valida los datos,
guarda el historial de asistencia y genera el parte diario. Proyecto del Grupo 6, Sprint 2.

## Cómo ejecutarlo

```bash
# 1. Crear y activar un entorno virtual (una sola vez)
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / Mac

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar
python run.py
```

Abrir **http://127.0.0.1:5000**. La base de datos se crea sola en `data/nettplus.db`.

| Usuario | Contraseña | Rol |
| --- | --- | --- |
| admin | admin123 | Asistente de RR.HH. (carga archivos) |
| jefe | jefe123 | Jefe de área (solo ve el departamento 7, Logística, de los archivos de ejemplo) |
| contabilidad | conta123 | Contabilidad |
| desarrollo | desarrollo123 | Desarrollo organizacional |

Para probar, sube `data/ejemplos/marcaciones_demo_hoja_unica.xlsx` en **Carga de marcaciones**.
Ese archivo trae datos ficticios del 21 oct al 20 nov 2026 y algunos errores a propósito
(un duplicado, una fila sin fecha y días con entrada sin salida). Se regenera con
`python data/ejemplos/generar_demo.py`.

Pruebas unitarias: `python -m pytest`

## Arquitectura

**Aplicación web monolítica con arquitectura en capas, siguiendo el patrón MVC** (Modelo-Vista-Controlador),
construida con Flask.

```
 Navegador (HTML + CSS + JS)
        │  petición HTTP
        ▼
 ┌─────────────────────────────┐
 │ Vista        templates/     │  Plantillas Jinja2: lo que ve el usuario
 ├─────────────────────────────┤
 │ Controlador  routes/        │  Blueprints de Flask: reciben la petición, revisan el rol
 ├─────────────────────────────┤
 │ Servicios    services/      │  Reglas de negocio: validar Excel, atrasos, corte 21–20
 ├─────────────────────────────┤
 │ Repositorios repositories/  │  Consultas SQL (acceso a datos)
 ├─────────────────────────────┤
 │ Base de datos  SQLite       │  data/nettplus.db
 └─────────────────────────────┘
```

Cada capa solo habla con la de abajo. Por ejemplo, la carga de un Excel sigue este camino:
`routes/importacion.py` → `services/importacion_service.py` → `repositories/*` → SQLite.

## Estructura de carpetas

```
nettplus/
├── run.py                      Punto de entrada
├── requirements.txt            Dependencias
├── app/
│   ├── __init__.py             Fábrica de la aplicación (create_app)
│   ├── config.py               Configuración (BD, límites, hora de entrada)
│   ├── db.py                   Conexión y esquema de la base de datos
│   ├── seguridad.py            Sesión, inactividad y menú por rol
│   ├── routes/                 Controladores (un Blueprint por módulo)
│   │   ├── auth.py             M5 Iniciar / cerrar sesión
│   │   ├── panel.py            Inicio
│   │   ├── importacion.py      M1 Carga (marcaciones, horarios, solicitudes) y registro de cargas
│   │   ├── personal.py         M2 Colaboradores (+ exportar)
│   │   ├── marcaciones.py      M2 Historial de asistencia (+ exportar)
│   │   ├── novedades.py        Permisos y horas extras · Horarios y turnos (Sprint 3)
│   │   ├── informes.py         M4 Parte diario (+ exportar)
│   │   └── sistema.py          Opciones de los Sprints 4 a 6
│   ├── services/               Lógica de negocio
│   │   ├── importacion_service.py
│   │   ├── horario_service.py  RF-01-10 (Sprint 3)
│   │   ├── novedad_service.py  RF-01-9 (Sprint 3)
│   │   ├── exportar_service.py RF-04-6 Excel (Sprint 3)
│   │   ├── asistencia_service.py
│   │   └── periodo.py          Periodo de corte 21–20
│   ├── repositories/           Acceso a datos (SQL)
│   ├── templates/              Vistas HTML (Jinja2), una carpeta por módulo
│   └── static/                 CSS, JavaScript e imágenes (logos oficiales)
├── data/
│   ├── nettplus.db             Base de datos (se crea al ejecutar)
│   └── ejemplos/               Excel de prueba con el formato de Z-BioTime
└── tests/                      Pruebas unitarias (pytest)
```

## Tecnologías

| Capa | Tecnología | Para qué |
| --- | --- | --- |
| Backend | Python 3 + **Flask 3** | Servidor web, rutas, sesiones, Blueprints |
| Lectura de Excel | **pandas** + **openpyxl** (xlrd para .xls) | Leer el reporte de Z-BioTime |
| Base de datos | **SQLite** | Base relacional en un archivo, sin instalar un servidor |
| Seguridad | **Werkzeug** (incluido en Flask) | Contraseñas con hash; sesión con cierre a los 15 min |
| Frontend | **HTML5 + Jinja2**, **CSS3** propio, **JavaScript** simple | Interfaz sin frameworks pesados |
| Diseño | Colores del Manual de Marca Nettplus; fuente Figtree | Identidad visual corporativa |
| Pruebas | **pytest** | Pruebas unitarias de reglas y pantallas |

## Base de datos

Las tablas siguen el diagrama de clases de Enterprise Architect: `usuarios`, `roles`, `colaboradores`,
`departamentos`, `importaciones`, `registros_asistencia` (una fila por marcación), `incidencias_importacion`
y `eventos_auditoria`. En el Sprint 3 se agregan `horarios` (clase Horario) y `novedades` (clase Novedad); las bases
anteriores las crean solas al iniciar.

> La versión anterior guardaba cada Excel completo como texto JSON en una sola tabla, por eso
> `netplus.db` llegó a pesar 673 MB. Esa base ya no se usa y se puede borrar.

## Requisitos implementados en el Sprint 2

| Módulo | Requisitos |
| --- | --- |
| M1 Importación | RF-01-1 cargar Excel · RF-01-2 formato · RF-01-3 campos obligatorios · RF-01-4 duplicados · RF-01-5 incompletos · RF-01-6 inconsistencias · RF-01-7 guardar · RF-01-8 registrar resultado |
| M2 Colaboradores | RF-02-1 / RF-02-2 registrar colaborador y departamento · RF-02-3 listado · RF-02-4 búsqueda · RF-02-5 / RF-02-6 / RF-02-7 historial |
| M4 Informes | RF-04-1 parte diario |
| M5 Seguridad | RF-05-1 iniciar sesión · RF-05-2 cerrar sesión (y por inactividad) · RF-05-3 menú y permisos por rol · RF-05-6 eventos de auditoría |

Correcciones del cierre del Sprint 2 (30/11/2026):

- RF-01-8: una carga rechazada por formato (extensión, encabezados o columnas) también queda registrada como FALLIDA,
  con el motivo como incidencia y su evento de auditoría (RN-03).
- RF-02-3: el Jefe de área solo consulta colaboradores, marcaciones y parte diario de su departamento
  (columna `usuarios.id_departamento`; las bases anteriores se actualizan solas al iniciar).

## Requisitos implementados en el Sprint 3

| Historia | Requisito | Qué hace el programa |
| --- | --- | --- |
| SCRUM-23 Exportar a Excel | RF-04-6 | Botón «Exportar a Excel» en Marcaciones, Parte diario, Personal y Permisos y horas extras. Exporta lo mismo que se ve con los filtros (sin paginar), respeta el departamento del Jefe de área y deja el evento `EXPORTACION` en la auditoría. |
| Nueva: Importar horarios y turnos | RF-01-10 | Pestaña «Horarios y turnos» en Carga de archivos. Valida campos, vigencia (RN-05) y duplicados. El parte diario mide el atraso con el horario vigente de cada persona (RN-10); un turno temporal prevalece sobre el fijo; sin horario se usa la hora general 08:00. Consulta en «Horarios y turnos». |
| Nueva: Importar permisos, ausentismos, vacaciones y horas extras | RF-01-9 | Pestaña «Permisos y horas extras». Valida tipo, estado (aprobado / pendiente / rechazado), fechas y horas; calcula las horas de cada solicitud. Si una solicitud pendiente vuelve aprobada o rechazada, se actualiza su estado. Una ausencia, permiso o vacación aprobados dejan el día como «Justificado» en el parte diario. Consulta y exportación en «Permisos y horas extras». |
| Nueva: Detectar inconsistencias | RF-01-6 | Ya estaba programado; se valida y se cierra en este sprint. |
| SCRUM-15, SCRUM-25, SCRUM-26 | — | Ya estaban programados; se validan con las pruebas y se cierran en este sprint. |
| Mejora de usabilidad | RF-05-1 | Botón con ojo en el inicio de sesión para mostrar u ocultar la contraseña. |

**Supuesto por confirmar con NetPlus:** todavía no tenemos un ejemplo real de los reportes de horarios y de solicitudes de
Z-BioTime. Los nombres de columnas salen de la reunión con NetPlus y están en el diccionario `COLUMNAS` de
`app/services/horario_service.py` y `app/services/novedad_service.py`; cuando llegue el archivo real basta con ajustarlos.
Los archivos de prueba se generan con `python data/ejemplos/generar_horarios_solicitudes.py`:
`horarios_demo.xlsx`, `solicitudes_demo.xlsx` y `solicitudes_demo_actualizacion.xlsx` (la solicitud pendiente ya aprobada).

Demostración sugerida: cargar `marcaciones_demo_hoja_unica.xlsx`, luego `horarios_demo.xlsx` y `solicitudes_demo.xlsx`;
abrir el parte diario del 21/10/2026 (vacaciones justificadas) y del 27/10/2026 (ausencia pendiente); cargar
`solicitudes_demo_actualizacion.xlsx` y volver al 27/10/2026 (ahora aprobada); exportar a Excel.

Plan de los próximos sprints (menú con su etiqueta):

- Sprint 4: Indicadores (SCRUM-17, 18, 19; headcount RF-03-1; horas extras RF-03-4).
- Sprint 5: Cierre de periodo (SCRUM-21, 22; PDF RF-04-7), Cuentas y roles (RF-05-4, incluye asignar el departamento a cada jefe) y Trazabilidad (RF-05-7).
- Sprint 6: corrección de marcaciones (RF-05-5) y marcar novedad como revisada (RF-04-4).
