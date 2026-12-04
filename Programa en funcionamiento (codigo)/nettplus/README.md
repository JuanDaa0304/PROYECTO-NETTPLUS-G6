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

**Aplicación web monolítica con arquitectura en capas, siguiendo el patrón MVC** (Modelo-Vista-Controlador),
construida con Flask.

```
 Navegador (HTML + CSS + JS)
        │  petición HTTP
        ▼
 ┌─────────────────────────────┐
 │ Vista        templates/     │  Plantillas Jinja2: lo que ve el usuario
 ├─────────────────────────────┤
 │ Controlador  routes/        │  Blueprints de Flask: reciben la petición, revisan el permiso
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
│   ├── config.py               Configuración técnica (BD, límites, administrador inicial)
│   ├── db.py                   Conexión y esquema de la base de datos
│   ├── seguridad.py            Sesión, inactividad, permisos (desde la BD) y menú por rol
│   ├── demo.py                 Usuarios y archivos de demostración (python cargar_demo.py)
│   ├── routes/                 Controladores (un Blueprint por módulo)
│   │   ├── auth.py             M5 Iniciar / cerrar sesión
│   │   ├── panel.py            Inicio
│   │   ├── importacion.py      M1 Carga (marcaciones, horarios, solicitudes) y registro de cargas
│   │   ├── personal.py         M2 Colaboradores (+ exportar)
│   │   ├── marcaciones.py      M2 Historial de asistencia (+ exportar)
│   │   ├── novedades.py        Permisos y horas extras · Horarios y turnos (Sprint 3)
│   │   ├── informes.py         M4 Parte diario (+ exportar)
│   │   ├── indicadores.py      Mapa de calor, ranking, tendencia, comparación de periodos
│   │   ├── nomina.py           Resumen de nómina del corte (+ exportar)
│   │   ├── alertas.py          Alertas (pantalla y campanita)
│   │   ├── cuentas.py          Cuentas, roles y permisos (RF-05-4)
│   │   ├── parametros.py       Parámetros de negocio y feriados
│   │   ├── auditoria.py        Trazabilidad (+ exportar)
│   │   ├── perfil.py           Cambiar contraseña, últimos accesos
│   │   ├── buscar.py           Búsqueda rápida Ctrl + K
│   │   ├── ayuda.py            Preguntas frecuentes y recorrido guiado
│   │   └── sistema.py          Cierre de periodo (Sprint 5)
│   ├── services/               Lógica de negocio
│   │   ├── importacion_service.py
│   │   ├── horario_service.py  RF-01-10 (Sprint 3)
│   │   ├── novedad_service.py  RF-01-9 (Sprint 3)
│   │   ├── exportar_service.py RF-04-6 Excel (Sprint 3)
│   │   ├── asistencia_service.py
│   │   ├── estadisticas_service.py  Atrasos, faltas, justificados, horas por colaborador y día
│   │   ├── alertas_service.py  Reglas de alertas con umbrales configurables
│   │   ├── parametros.py       Lectura de la tabla parametros y feriados
│   │   └── periodo.py          Periodo de corte (día de inicio configurable)
│   ├── repositories/           Acceso a datos (SQL)
│   ├── templates/              Vistas HTML (Jinja2), una carpeta por módulo
│   └── static/                 CSS (nettplus.css, animaciones.css), JS (nettplus.js, graficos.js) e imágenes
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


## Mejoras del 03/12/2026

### 1. Se quitó lo que estaba «quemado» en el código

| Antes (en el código) | Ahora |
| --- | --- |
| Roles fijos `ASISTENTE, JEFE… = 1, 2, 3, 4` y listas de roles en cada ruta y en el menú | Cada pantalla pide un **permiso** (`importar`, `ver_personal`, `exportar`…). Qué rol tiene qué permiso está en las tablas `permisos` y `rol_permiso` y se cambia en **Cuentas y roles** |
| Plantillas con `session.id_rol == 1`, `in (1, 2)`, `!= 2` | `puede('importar')`, `puede('ver_todos_departamentos')` |
| «Solo su departamento» atado al rol Jefe | Permiso `ver_todos_departamentos`: quien no lo tiene ve solo el departamento asignado a su cuenta |
| Usuarios de prueba y el departamento 7 del jefe creados al arrancar | Solo se crea el administrador inicial; los de prueba con `python cargar_demo.py`. El departamento se asigna en Cuentas y roles |
| Contraseñas de prueba visibles en la pantalla de ingreso | Se quitaron |
| Hora 08:00, tolerancia 5 min, corte 21–20, inactividad 15 min en `config.py` / `periodo.py` | Tabla `parametros`, editable en **Parámetros y feriados** |
| Catálogos de tipos y estados de novedades repetidos en dos archivos | Una sola definición en `novedad_service.py` |

La prueba `test_no_hay_roles_quemados_en_el_codigo` revisa que no vuelvan a aparecer.

### 2. Funcionalidades nuevas

- **Cuentas y roles:** crear, editar y desactivar cuentas; asignar rol y departamento; restablecer contraseña
  (temporal, se cambia en el primer ingreso); crear roles y marcar sus permisos con interruptores; matriz de permisos.
  Rol nuevo **Administrador del sistema**, que nunca pierde la administración.
- **Barra lateral propia de cada rol:** se arma con sus permisos, muestra el rol con su color y «Solo mi área» si aplica.
  Se puede contraer a solo íconos.
- **Estadísticas automáticas por colaborador** (`estadisticas_service.py`): para cada persona y día laborable con datos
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

Pruebas: 37 (`python -m pytest`), entre ellas `tests/test_mejoras.py` con 20 pruebas nuevas.

**Pendiente:** el archivo real de NetPlus. Con él se confirman los nombres de columnas; el cálculo automático por
empleado ya funciona con el formato actual.
