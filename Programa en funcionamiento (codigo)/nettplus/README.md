# NettPlus · Sistema de gestión y análisis de asistencia

Aplicación web para NetPlus que importa los reportes de marcaciones de **Z-BioTime**, valida los datos,
guarda el historial de asistencia y genera el parte diario. Proyecto del Grupo 6, Sprint 5
(ver [SPRINT_5.md](docs/SPRINT_5.md) para el detalle de este sprint).

## Cómo ejecutarlo

```bash
# 1. Crear y activar un entorno virtual (una sola vez; si «python» no se reconoce, usar «py»)
py -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / Mac

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar
python run.py
```

Abrir **http://127.0.0.1:5000**. La base de datos se crea sola en `datos/nettplus.db`.

**Primera vez con una base nueva:** el sistema crea la cuenta `administrador` / `Nettplus2026` (rol Administrador
del sistema) y pide cambiar la contraseña en el primer ingreso. El usuario y la clave inicial se pueden cambiar con las
variables de entorno `NETTPLUS_ADMIN_USUARIO` y `NETTPLUS_ADMIN_CLAVE`.

**Datos de demostración:** `python cargar_demo.py` crea las cuentas de prueba y carga los archivos de ejemplo.
Las bases que ya existían conservan sus usuarios y datos; al iniciar se actualizan solas.

| Usuario | Contraseña | Rol |
| --- | --- | --- |
| administrador | Nettplus2026 (se cambia al ingresar) | Administrador del sistema: cuentas, roles, permisos y parámetros |
| admin | admin123 | Asistente de RR.HH. (carga archivos) |
| jefe | jefe123 | Jefe de área (solo ve Logística, el departamento asignado a su cuenta) |
| contabilidad | conta123 | Contabilidad (resumen de nómina) |
| desarrollo | desarrollo123 | Desarrollo organizacional |

Pruebas unitarias: `python -m pytest`

## Arquitectura

**MVC (Modelo-Vista-Controlador) con una capa de servicios**, construida con Flask.

| Capa | Carpeta | Qué hace | Lenguaje |
| --- | --- | --- | --- |
| **V**ista | `app/vistas/` | Lo que ve el usuario: las pantallas | HTML (Jinja2) |
| Recursos de la vista | `app/recursos/` | Estilos, comportamiento e imágenes de las pantallas | CSS, JavaScript, PNG |
| **C**ontrolador | `app/controladores/` | Recibe el clic, revisa el permiso y decide qué pantalla mostrar | Python (Flask) |
| Servicio | `app/servicios/` | Cálculos y reglas de negocio (atrasos, importación, PDF, correcciones) | Python |
| **M**odelo | `app/modelos/` | Todo el SQL: leer y guardar en la base de datos | Python + SQL (SQLite) |

Recorrido de un clic: **vista → controlador → servicio → modelo → base de datos**, y de vuelta a la vista.

Reglas para mantener el orden:

- Solo `modelos/` tiene SQL. Los servicios y controladores piden los datos a un modelo.
- Los controladores no calculan: llaman a un servicio y mandan el resultado a una vista.
- Cada pantalla tiene su carpeta en `vistas/pantallas/` con el mismo nombre que su controlador
  (`marcaciones_controlador.py` → `vistas/pantallas/marcaciones/`).
- Lo que comparten varias pantallas (marco, íconos, mensajes, errores) está en `vistas/comunes/`.

**Para saber qué código hay detrás de cada pantalla y cada botón, ver [MAPA_DE_PANTALLAS.md](docs/MAPA_DE_PANTALLAS.md).**

## Estructura de carpetas

```
nettplus/
│   run.py                         Arranca el sistema  (python run.py)
│   publicar.py                    Arranque para un servidor con HTTPS
│   cargar_demo.py                 Carga usuarios y archivos de prueba
│   requirements.txt               Librerías que hay que instalar
│   README.md                      Este archivo
│
├── docs/                          DOCUMENTACIÓN
│       MAPA_DE_PANTALLAS.md       Qué código hay detrás de cada pantalla y botón
│       SPRINT_5.md                Turnos, horas extras, Mi área, cierre y respaldos
│       SPRINT_4.md                Qué se hizo en el Sprint 4, diseño y pruebas
│       CHANGELOG.md               Historial de cambios
│
├── app/                           LA APLICACIÓN
│   │   __init__.py                Arma la aplicación y conecta las piezas
│   │   configuracion.py           Rutas de la base de datos y ajustes técnicos
│   │   seguridad.py               Sesión, permisos, menú y protección CSRF
│   │
│   ├── vistas/                    V · PANTALLAS (HTML)
│   │   │   base.html              Marco común: menú lateral y barra superior
│   │   ├── comunes/               Piezas que usan varias pantallas
│   │   │   │   componentes.html, iconos.html, mensajes.html
│   │   │   └── errores/           Páginas de error (403, 404, 413)
│   │   └── pantallas/             Una carpeta por módulo
│   │           alertas/  auditoria/  auth/  ayuda/  cuentas/  importacion/
│   │           indicadores/  informes/  marcaciones/  nomina/  novedades/
│   │           panel/  parametros/  perfil/  personal/
│   │
│   ├── recursos/                  ARCHIVOS QUE USAN LAS PANTALLAS
│   │       estilos/               CSS (nettplus.css, animaciones.css)
│   │       scripts/               JavaScript (nettplus.js, graficos.js)
│   │       imagenes/              Logos de Nettplus
│   │
│   ├── controladores/             C · RECIBEN EL CLIC (Python)
│   │       alertas_controlador.py        Alertas y campanita
│   │       auditoria_controlador.py      Trazabilidad: quién hizo qué y cuándo
│   │       auth_controlador.py           Iniciar y cerrar sesión
│   │       ayuda_controlador.py          Ayuda
│   │       buscar_controlador.py         Búsqueda rápida
│   │       cuentas_controlador.py        Cuentas, roles y permisos
│   │       filtros_comunes.py            Filtros compartidos
│   │       importacion_controlador.py    Carga de archivos Excel o CSV
│   │       indicadores_controlador.py    Tablero de indicadores
│   │       informes_controlador.py       Parte diario (Excel y PDF)
│   │       marcaciones_controlador.py    Historial y corrección de marcaciones
│   │       nomina_controlador.py         Resumen de nómina (Excel y PDF)
│   │       novedades_controlador.py      Permisos y horas extras · Horarios y turnos
│   │       panel_controlador.py          Pantalla de Inicio
│   │       parametros_controlador.py     Parámetros de negocio y feriados
│   │       perfil_controlador.py         Mi perfil
│   │       personal_controlador.py       Colaboradores y su ficha (Excel y PDF)
│   │       area_controlador.py           Mi área (supervisor) y horas extras
│   │       turnos_controlador.py         Crear y asignar turnos
│   │       cierre_controlador.py         Cierre de periodo
│   │       respaldos_controlador.py      Respaldos de la base
│   │
│   ├── servicios/                 REGLAS Y CÁLCULOS (Python, sin SQL)
│   │       alertas_servicio.py           Reglas de las alertas
│   │       asistencia_servicio.py        Parte diario y cálculo del atraso
│   │       correccion_servicio.py        Corregir marcaciones (Sprint 4)
│   │       cuentas_servicio.py           Reglas de las contraseñas
│   │       datos_demo_servicio.py        Usuarios y archivos de prueba
│   │       estadisticas_servicio.py      Estadísticas de asistencia
│   │       exportar_servicio.py          Exportar a Excel o PDF
│   │       horarios_servicio.py          Importar horarios y turnos
│   │       importacion_servicio.py       Importar marcaciones
│   │       lector_archivos_servicio.py   Leer Excel o CSV (Sprint 4)
│   │       novedades_servicio.py         Importar permisos, vacaciones y horas extras
│   │       parametros_servicio.py        Lee los parámetros de negocio
│   │       pdf_servicio.py               Arma los reportes en PDF (Sprint 4)
│   │       periodo_servicio.py           Periodo de corte 21–20
│   │       turnos_servicio.py            Reglas de los turnos
│   │       solicitudes_servicio.py       Registrar y aprobar permisos y horas extras
│   │       cierre_servicio.py            Cerrar y reabrir el corte
│   │       salidas_servicio.py           Salida y regreso de personal
│   │       respaldos_servicio.py         Copias de seguridad
│   │
│   └── modelos/                   M · BASE DE DATOS (SQL)
│           base_datos.py                 Conexión, tablas, vista de marcaciones vigentes y datos iniciales
│           alerta_modelo.py              Alertas que cada usuario ya vio
│           asistencia_modelo.py          Marcaciones
│           auditoria_modelo.py           Trazabilidad
│           colaborador_modelo.py         Colaboradores y departamentos
│           correccion_modelo.py          Correcciones de marcación (Sprint 4)
│           feriado_modelo.py             Feriados
│           horario_modelo.py             Horarios y turnos
│           importacion_modelo.py         Cargas de archivos y sus incidencias
│           nota_modelo.py                Notas internas de la ficha
│           novedad_modelo.py             Permisos, ausencias, vacaciones y horas extras
│           parametro_modelo.py           Parámetros de negocio
│           salida_modelo.py             Salidas de personal
│           turno_modelo.py              Catálogo de turnos
│           cierre_modelo.py             Cierres de periodo
│           respaldo_modelo.py           Copia de la base
│           usuario_modelo.py             Usuarios, roles y permisos
│
├── datos/                         DATOS
│   │   nettplus.db                La base de datos (se crea sola; no se sube a GitHub)
│   ├── ejemplos/                  Archivos de Z-BioTime para probar (Excel y CSV)
│   └── generadores/               Scripts que crean los archivos de ejemplo
│
└── pruebas/                       PRUEBAS AUTOMÁTICAS  (python -m pytest)
        conftest.py                Prepara una base temporal para cada prueba
        test_app.py                Pruebas del Sprint 2 y 3
        test_mejoras.py            Pruebas de las mejoras del 03/12
        test_sprint4.py            Pruebas del Sprint 4
```

## Tecnologías

| Capa | Tecnología | Para qué |
| --- | --- | --- |
| Backend | Python 3 + **Flask 3** | Servidor web, rutas, sesiones, Blueprints |
| Lectura de Excel y CSV | **pandas** + **openpyxl** (xlrd para .xls) + módulo `csv` | Leer el reporte de Z-BioTime |
| Reportes PDF | **ReportLab** | Generar los PDF de Parte diario, Nómina y Personal (Sprint 4) |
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

En el Sprint 4 se agregan la tabla `correcciones_marcacion` (solo inserción: cada corrección es una fila nueva) y la
vista `marcaciones_vigentes`, que une las marcaciones importadas con la última versión de cada corrección y deja fuera
las anuladas. Todas las consultas leen la vista; `registros_asistencia` nunca se modifica.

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
`app/servicios/horarios_servicio.py` y `app/servicios/novedades_servicio.py`; cuando llegue el archivo real basta con ajustarlos.
Los archivos de prueba se generan con `python datos/generadores/generar_horarios_solicitudes.py`:
`horarios_demo.xlsx`, `solicitudes_demo.xlsx` y `solicitudes_demo_actualizacion.xlsx` (la solicitud pendiente ya aprobada).

Demostración sugerida: cargar `marcaciones_demo_hoja_unica.xlsx`, luego `horarios_demo.xlsx` y `solicitudes_demo.xlsx`;
abrir el parte diario del 21/10/2026 (vacaciones justificadas) y del 27/10/2026 (ausencia pendiente); cargar
`solicitudes_demo_actualizacion.xlsx` y volver al 27/10/2026 (ahora aprobada); exportar a Excel.

## Requisitos implementados en el Sprint 4

Objetivo del sprint en Jira: *Reportes en PDF, adaptar la importación al archivo real de NetPlus y corrección de
marcaciones*. Detalle, diseño y pruebas en [SPRINT_4.md](docs/SPRINT_4.md).

| Historia | Requisito | Qué hace el programa |
| --- | --- | --- |
| SCRUM-40 Exportar reportes a PDF | RF-04-7 | Botón «Exportar a PDF» en Parte diario, Resumen de nómina y Personal. El PDF lleva logo, título, filtros, fecha y usuario, y «Página X de Y». Usa la misma consulta que la pantalla (respeta el área del Jefe) y deja el evento `EXPORTACION_PDF`. |
| SCRUM-41 Adaptar la importación al archivo real de NetPlus | RF-01-1, RF-01-9, RF-01-10 | Los tres reportes se aceptan en Excel o CSV (UTF-8 o Windows-1252; coma, punto y coma o tabulador). Se reconocen nombres de columna alternativos de Z-BioTime y el tipo de marcación se valida (Entrada / Salida, Check In / Check Out). El atraso se mide con el horario de cada persona o, si no tiene, con la hora general. Pruebas con la copia anonimizada del reporte real. |
| SCRUM-42 Registrar corrección de marcación | RF-05-5 | En Marcaciones (y desde la ficha) se agrega, modifica o anula una marcación con motivo obligatorio. La original se conserva; la corregida se ve con la etiqueta «Corregida» y en «Correcciones registradas». Permiso propio «Corregir marcaciones», protección CSRF y evento `CORRECCION_MARCACION` con el antes y el después. |

Plan de los próximos sprints (menú con su etiqueta):


## Mejoras del 03/12/2026

### 1. Se quitó lo que estaba «quemado» en el código

| Antes (en el código) | Ahora |
| --- | --- |
| Roles fijos `ASISTENTE, JEFE… = 1, 2, 3, 4` y listas de roles en cada ruta y en el menú | Cada pantalla pide un **permiso** (`importar`, `ver_personal`, `exportar`…). Qué rol tiene qué permiso está en las tablas `permisos` y `rol_permiso` y se cambia en **Cuentas y roles** |
| Plantillas con `session.id_rol == 1`, `in (1, 2)`, `!= 2` | `puede('importar')`, `puede('ver_todos_departamentos')` |
| «Solo su departamento» atado al rol Jefe | Permiso `ver_todos_departamentos`: quien no lo tiene ve solo el departamento asignado a su cuenta |
| Usuarios de prueba y el departamento 7 del jefe creados al arrancar | Solo se crea el administrador inicial; los de prueba con `python cargar_demo.py`. El departamento se asigna en Cuentas y roles |
| Contraseñas de prueba visibles en la pantalla de ingreso | Se quitaron |
| Hora 08:00, tolerancia 5 min, corte 21–20, inactividad 15 min dentro del código | Tabla `parametros`, editable en **Parámetros y feriados** |
| Catálogos de tipos y estados de novedades repetidos en dos archivos | Una sola definición en `novedades_servicio.py` |

La prueba `test_no_hay_roles_quemados_en_el_codigo` revisa que no vuelvan a aparecer.

### 2. Funcionalidades nuevas

- **Cuentas y roles:** crear, editar y desactivar cuentas; asignar rol y departamento; restablecer contraseña
  (temporal, se cambia en el primer ingreso); crear roles y marcar sus permisos con interruptores; matriz de permisos.
  Rol nuevo **Administrador del sistema**, que nunca pierde la administración.
- **Barra lateral propia de cada rol:** se arma con sus permisos, muestra el rol con su color y «Solo mi área» si aplica.
  Se puede contraer a solo íconos.
- **Estadísticas automáticas por colaborador** (`estadisticas_servicio.py`): para cada persona y día laborable con datos
  calcula a tiempo / atraso (horario vigente + tolerancia) / falta / justificado / marcación incompleta, horas
  trabajadas y horas extras aprobadas. Los feriados y los días no laborables no cuentan como falta.
- **Personal** con asistencia, puntualidad, atrasos y faltas de cada persona, y orden por esos valores.
- **Ficha del colaborador:** indicadores con comparación contra el corte anterior, calendario de colores, resumen
  en dona, evolución por corte, horario vigente, solicitudes, marcaciones y **notas internas**.
- **Inicio con más tableros:** tarjetas con números animados y flecha contra el corte anterior, dona del último día,
  línea de puntualidad y asistencia, ranking de puntuales y de atrasos, atrasos y faltas por departamento, alertas,
  «Hoy en mi área» para el Jefe, nómina para Contabilidad, cuentas y seguridad para el administrador.
- **Indicadores:** comparación de periodos, mapa de calor (colaborador × día), gráficos por día, rankings, tabla por
  departamento y evolución por corte.
- **Alertas** con campanita: faltas, atrasos, días incompletos, horas extras altas, solicitudes pendientes y carga
  fallida, con umbrales configurables y «marcar como vista».
- **Resumen de nómina** del corte con estado «Listo / Revisar» y exportación a Excel.
- **Trazabilidad** en línea de tiempo con filtros y exportación.
- **Parámetros y feriados** (feriados nacionales 2026 cargados).
- **Carga con vista previa:** arrastrar y soltar, barra de progreso, columnas reconocidas y muestra de filas antes de
  guardar; confeti cuando la carga sale perfecta.
- **Búsqueda rápida Ctrl + K**, **perfil** (cambiar contraseña, últimos accesos), **ayuda** y **recorrido guiado**.

### 3. Presentación visual

Fondo animado en el inicio de sesión (aurora con los colores de la marca, red de fibra con partículas que reaccionan
al mouse e hilos de fibra con pulsos de luz), entrada escalonada, temblor si la clave es incorrecta, botón con carga,
pantalla de bienvenida, modo oscuro, transiciones entre páginas, aparición al hacer scroll, gráficos que se dibujan,
avisos tipo toast, esqueletos de carga y página 404 ilustrada. Todo respeta la opción «reducir movimiento» del sistema
operativo. Los gráficos son SVG propios (`graficos.js`), sin librerías externas.

Pruebas: 37 (`python -m pytest`), entre ellas `pruebas/test_mejoras.py` con 20 pruebas nuevas.

**Pendiente:** el archivo real de NetPlus. Con él se confirman los nombres de columnas; el cálculo automático por
empleado ya funciona con el formato actual.
