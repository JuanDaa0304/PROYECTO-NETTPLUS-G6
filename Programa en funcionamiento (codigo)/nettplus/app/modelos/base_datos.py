"""MODELO · Conexión con SQLite, creación de las tablas y datos iniciales.

- ESQUEMA ........ las tablas (siguen el diagrama de clases de Enterprise Architect)
- *_INICIALES .... roles, permisos, parámetros y feriados con los que arranca el sistema
- get_db() ....... la conexión que usan los controladores
- init_db() ...... se ejecuta al arrancar: crea o actualiza la base
"""
import os
import sqlite3

from flask import current_app, g
from werkzeug.security import generate_password_hash

ESQUEMA = """
CREATE TABLE IF NOT EXISTS roles (
    id_rol      INTEGER PRIMARY KEY,
    nombre      TEXT UNIQUE NOT NULL,
    descripcion TEXT,
    color       TEXT NOT NULL DEFAULT '#73B542',   -- acento de la barra lateral de ese rol
    es_sistema  INTEGER NOT NULL DEFAULT 0         -- 1 = rol Administrador: no se puede quedar sin permisos de administración
);

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_usuario     TEXT UNIQUE NOT NULL,
    nombre             TEXT NOT NULL,
    contrasena_hash    TEXT NOT NULL,
    id_rol             INTEGER NOT NULL REFERENCES roles(id_rol),
    estado_cuenta      TEXT NOT NULL DEFAULT 'ACTIVA',
    id_departamento    INTEGER REFERENCES departamentos(id_departamento),  -- alcance de quien no ve todos los departamentos (RF-02-3)
    debe_cambiar_clave INTEGER NOT NULL DEFAULT 0,
    ultimo_acceso      TEXT
);

-- Catálogo de permisos: cada uno corresponde a una función del sistema (RF-05-3)
CREATE TABLE IF NOT EXISTS permisos (
    codigo      TEXT PRIMARY KEY,
    nombre      TEXT NOT NULL,
    modulo      TEXT NOT NULL,
    descripcion TEXT,
    orden       INTEGER NOT NULL DEFAULT 0
);

-- Qué permisos tiene cada rol. Se administra en «Cuentas y roles» (RF-05-4)
CREATE TABLE IF NOT EXISTS rol_permiso (
    id_rol INTEGER NOT NULL REFERENCES roles(id_rol) ON DELETE CASCADE,
    codigo TEXT NOT NULL REFERENCES permisos(codigo) ON DELETE CASCADE,
    PRIMARY KEY (id_rol, codigo)
);

-- Reglas de negocio que antes estaban escritas en el código (RN-04, RN-10, RNF-16, alertas)
CREATE TABLE IF NOT EXISTS parametros (
    clave       TEXT PRIMARY KEY,
    valor       TEXT NOT NULL,
    nombre      TEXT NOT NULL,
    descripcion TEXT,
    tipo        TEXT NOT NULL DEFAULT 'entero',   -- entero · hora · texto · dias
    grupo       TEXT NOT NULL DEFAULT 'General'
);

CREATE TABLE IF NOT EXISTS feriados (
    fecha       TEXT PRIMARY KEY,
    descripcion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS departamentos (
    id_departamento INTEGER PRIMARY KEY,
    nombre          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS colaboradores (
    id_colaborador  TEXT PRIMARY KEY,
    nombres         TEXT NOT NULL,
    id_departamento INTEGER REFERENCES departamentos(id_departamento),
    id_cargo        TEXT,
    estado_laboral  TEXT NOT NULL DEFAULT 'ACTIVO'
);

CREATE TABLE IF NOT EXISTS importaciones (
    id_importacion      INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora          TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    id_usuario          INTEGER REFERENCES usuarios(id_usuario),
    nombre_archivo      TEXT NOT NULL,
    tipo_importacion    TEXT NOT NULL DEFAULT 'MARCACIONES',
    formato_archivo     TEXT,
    registros_leidos    INTEGER NOT NULL DEFAULT 0,
    registros_cargados  INTEGER NOT NULL DEFAULT 0,
    registros_con_error INTEGER NOT NULL DEFAULT 0,
    resultado           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS registros_asistencia (
    id_registro      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_colaborador   TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    fecha            TEXT NOT NULL,
    hora_marcacion   TEXT NOT NULL,
    tipo_marcacion   TEXT NOT NULL,
    forma_marcacion  TEXT,
    fuente           TEXT,
    id_importacion   INTEGER NOT NULL REFERENCES importaciones(id_importacion),
    UNIQUE (id_colaborador, fecha, hora_marcacion)
);

-- Sprint 4 · SCRUM-42 (RF-05-5): correcciones de marcación.
-- Es una tabla de solo inserción: nunca se modifica ni se borra una fila de registros_asistencia
-- ni de esta tabla. Cada corrección es una fila nueva; la última corrección de una marcación es la que vale.
--   id_marcacion: identificador de la marcación que se corrige.
--     · Si la marcación vino de Z-BioTime, es su id_registro (número positivo).
--     · Si la marcación se agregó a mano, es el id_correccion del AGREGAR con signo negativo.
--   valor_anterior: la marcación tal como estaba antes de la corrección (JSON), para la trazabilidad.
CREATE TABLE IF NOT EXISTS correcciones_marcacion (
    id_correccion   INTEGER PRIMARY KEY AUTOINCREMENT,
    id_marcacion    INTEGER,
    accion          TEXT NOT NULL CHECK (accion IN ('AGREGAR', 'MODIFICAR', 'ANULAR')),
    id_colaborador  TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    fecha           TEXT NOT NULL,
    hora_marcacion  TEXT NOT NULL,
    tipo_marcacion  TEXT NOT NULL,
    valor_anterior  TEXT,
    motivo          TEXT NOT NULL,
    id_usuario      INTEGER NOT NULL REFERENCES usuarios(id_usuario),
    fecha_hora      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS ix_correcciones_marcacion ON correcciones_marcacion (id_marcacion, id_correccion);
CREATE INDEX IF NOT EXISTS ix_correcciones_colaborador ON correcciones_marcacion (id_colaborador, fecha);

CREATE TABLE IF NOT EXISTS incidencias_importacion (
    id_incidencia   INTEGER PRIMARY KEY AUTOINCREMENT,
    id_importacion  INTEGER NOT NULL REFERENCES importaciones(id_importacion) ON DELETE CASCADE,
    numero_fila     INTEGER,
    tipo_incidencia TEXT NOT NULL,
    descripcion     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eventos_auditoria (
    id_evento  INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    id_usuario INTEGER REFERENCES usuarios(id_usuario),
    accion     TEXT NOT NULL,
    detalle    TEXT
);

-- Sprint 3 · RF-01-10: horarios y turnos por colaborador (clase Horario del diagrama de clases)
CREATE TABLE IF NOT EXISTS horarios (
    id_horario             INTEGER PRIMARY KEY AUTOINCREMENT,
    id_colaborador         TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    tipo_horario           TEXT NOT NULL,             -- FIJO · ROTATIVO · TEMPORAL
    hora_inicio            TEXT NOT NULL,
    hora_fin               TEXT NOT NULL,
    fecha_inicio_vigencia  TEXT NOT NULL,
    fecha_fin_vigencia     TEXT,                      -- NULL = vigente sin fecha de fin
    id_importacion         INTEGER REFERENCES importaciones(id_importacion),
    UNIQUE (id_colaborador, fecha_inicio_vigencia, hora_inicio)
);

-- Sprint 3 · RF-01-9: permisos, ausencias, vacaciones y horas extras (clase Novedad)
CREATE TABLE IF NOT EXISTS novedades (
    id_novedad         INTEGER PRIMARY KEY AUTOINCREMENT,
    id_colaborador     TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    tipo_novedad       TEXT NOT NULL,                 -- PERMISO · AUSENCIA · VACACIONES · HORAS EXTRAS
    fecha_inicio       TEXT NOT NULL,
    fecha_fin          TEXT NOT NULL,
    hora_inicio        TEXT,
    hora_fin           TEXT,
    horas              REAL,
    motivo             TEXT,
    estado_aprobacion  TEXT NOT NULL,                 -- APROBADO · PENDIENTE · RECHAZADO
    estado_revision    TEXT NOT NULL DEFAULT 'SIN REVISAR',
    id_importacion     INTEGER REFERENCES importaciones(id_importacion),
    UNIQUE (id_colaborador, tipo_novedad, fecha_inicio, hora_inicio)
);

-- Notas internas por colaborador (p. ej. «presentó certificado médico»)
CREATE TABLE IF NOT EXISTS notas_colaborador (
    id_nota        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_colaborador TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    id_usuario     INTEGER REFERENCES usuarios(id_usuario),
    fecha_hora     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    texto          TEXT NOT NULL
);

-- Alertas que cada usuario ya marcó como vistas
CREATE TABLE IF NOT EXISTS alertas_vistas (
    id_usuario INTEGER NOT NULL REFERENCES usuarios(id_usuario) ON DELETE CASCADE,
    clave      TEXT NOT NULL,
    fecha_hora TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (id_usuario, clave)
);

-- Catálogo de turnos (reunión con NetPlus): se crean una vez y se asignan a mano, sin Excel
CREATE TABLE IF NOT EXISTS turnos (
    id_turno         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre           TEXT UNIQUE NOT NULL,
    dias             TEXT NOT NULL,                 -- días ISO: 1 = lunes … 7 = domingo
    hora_inicio      TEXT NOT NULL,
    hora_fin         TEXT NOT NULL,
    regreso_almuerzo TEXT,                          -- NULL = turno sin almuerzo
    adicional        INTEGER NOT NULL DEFAULT 0,    -- 1 = se suma a la jornada normal · 0 = la reemplaza
    activo           INTEGER NOT NULL DEFAULT 1
);

-- RF-04-2 / RF-04-3: cierre formal del periodo de corte (SCRUM-43). `resumen` guarda la nómina tal como se cerró
CREATE TABLE IF NOT EXISTS cierres_periodo (
    id_cierre      INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_inicio   TEXT NOT NULL,
    fecha_fin      TEXT NOT NULL,
    estado         TEXT NOT NULL DEFAULT 'CERRADO',   -- CERRADO · REABIERTO
    id_usuario     INTEGER REFERENCES usuarios(id_usuario),
    fecha_hora     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    observacion    TEXT,
    resumen        TEXT NOT NULL,
    reabierto_por  INTEGER REFERENCES usuarios(id_usuario),
    reabierto_el   TEXT,
    motivo_reapertura TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_cierre_vigente ON cierres_periodo(fecha_inicio) WHERE estado = 'CERRADO';

-- Personal que deja la empresa (y si vuelve). Está fuera desde el día siguiente a fecha_salida hasta el
-- día anterior a fecha_regreso. No se borra al colaborador: se conservan su historial y sus nóminas.
CREATE TABLE IF NOT EXISTS salidas_colaborador (
    id_salida      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_colaborador TEXT NOT NULL REFERENCES colaboradores(id_colaborador),
    fecha_salida   TEXT NOT NULL,                   -- último día de trabajo
    motivo         TEXT NOT NULL,
    id_usuario     INTEGER REFERENCES usuarios(id_usuario),
    registrado_el  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    fecha_regreso  TEXT,                            -- NULL = no ha vuelto
    reactivado_por INTEGER REFERENCES usuarios(id_usuario),
    reactivado_el  TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_salida_abierta ON salidas_colaborador(id_colaborador) WHERE fecha_regreso IS NULL;

CREATE INDEX IF NOT EXISTS ix_horario_colab ON horarios(id_colaborador, fecha_inicio_vigencia);
CREATE INDEX IF NOT EXISTS ix_novedad_colab ON novedades(id_colaborador, fecha_inicio, fecha_fin);
CREATE INDEX IF NOT EXISTS ix_registro_fecha ON registros_asistencia(fecha);
CREATE INDEX IF NOT EXISTS ix_registro_colab ON registros_asistencia(id_colaborador);
CREATE INDEX IF NOT EXISTS ix_auditoria_fecha ON eventos_auditoria(fecha_hora);
"""

# ---------------------------------------------------------------------------
# Datos iniciales. Solo se insertan si no existen: después se cambian desde el sistema
# («Cuentas y roles» y «Parámetros y feriados»), no editando este archivo.
# ---------------------------------------------------------------------------

ROLES_INICIALES = [
    # (id, nombre, descripción, color, es_sistema)
    (1, "Asistente de RR.HH.", "Importa archivos, consulta y genera reportes", "#73B542", 0),
    (2, "Jefe de área", "Consulta la asistencia de su área", "#FDEA18", 0),
    (3, "Contabilidad", "Consulta reportes mensuales para nómina", "#4FC3F7", 0),
    (4, "Desarrollo organizacional", "Indicadores, trazabilidad y administración de cuentas", "#B39DDB", 0),
    (5, "Administrador del sistema", "Administra usuarios, roles, permisos y parámetros", "#FF8A65", 1),
]

# Catálogo de permisos: (código, nombre, módulo, descripción). Cada código lo usa una pantalla del sistema.
PERMISOS = [
    ("importar", "Cargar archivos", "Importación", "Subir reportes de marcaciones, horarios y solicitudes"),
    ("ver_cargas", "Ver registro de cargas", "Importación", "Consultar las cargas realizadas y sus incidencias"),
    ("ver_personal", "Ver personal", "Consultas", "Lista de colaboradores y su ficha con estadísticas"),
    ("gestionar_salidas", "Registrar salidas de personal", "Consultas",
     "Registrar el último día de quien deja la empresa y reactivarlo si vuelve"),
    ("ver_marcaciones", "Ver marcaciones", "Consultas", "Historial de marcaciones"),
    ("corregir_marcaciones", "Corregir marcaciones", "Consultas",
     "Agregar, modificar o anular marcaciones con un motivo; la marcación original se conserva (RF-05-5)"),
    ("ver_novedades", "Ver permisos y horas extras", "Consultas", "Solicitudes importadas de Z-BioTime"),
    ("ver_horarios", "Ver horarios y turnos", "Consultas", "Horarios vigentes por colaborador"),
    ("gestionar_notas", "Escribir notas internas", "Consultas", "Agregar notas a la ficha de un colaborador"),
    ("ver_parte_diario", "Ver parte diario", "Informes", "Asistencia, atrasos y faltas de un día"),
    ("ver_indicadores", "Ver indicadores", "Informes", "Mapa de calor, ranking, tendencias y comparación de periodos"),
    ("ver_nomina", "Ver resumen de nómina", "Informes", "Consolidado del corte para Contabilidad"),
    ("exportar", "Exportar reportes", "Informes", "Descargar las consultas en Excel y los reportes en PDF"),
    ("ver_alertas", "Ver alertas", "Alertas", "Faltas, atrasos, marcaciones incompletas y horas extras fuera de lo normal"),
    ("ver_mi_area", "Ver tablero del área", "Consultas", "Asistencia de cada persona del área en un día, con sus pendientes"),
    ("gestionar_turnos", "Asignar turnos", "Turnos y solicitudes", "Asignar turnos a las personas; con «Ver todos los departamentos» también crea turnos"),
    ("registrar_novedades", "Registrar permisos y ausencias", "Turnos y solicitudes", "Ingresar a mano permisos, ausencias, vacaciones y horas extras"),
    ("aprobar_novedades", "Aprobar solicitudes y horas extras", "Turnos y solicitudes", "Aprobar o rechazar solicitudes y las horas extras detectadas"),
    ("revisar_novedades", "Marcar novedades como revisadas", "Turnos y solicitudes", "Control de Recursos Humanos antes del cierre (RF-04-4)"),
    ("cerrar_periodo", "Cerrar y reabrir periodos", "Informes", "Cierre formal del corte: bloquea los cambios (RF-04-2, RF-04-3)"),
    ("administrar_respaldos", "Administrar respaldos", "Sistema", "Crear y descargar copias de la base de datos"),
    ("ver_todos_departamentos", "Ver todos los departamentos", "Alcance", "Sin este permiso el usuario solo ve el departamento asignado a su cuenta"),
    ("ver_auditoria", "Ver trazabilidad", "Sistema", "Línea de tiempo de cargas, exportaciones y accesos"),
    ("administrar_usuarios", "Administrar usuarios", "Sistema", "Crear, editar y desactivar cuentas y asignar rol y departamento"),
    ("administrar_roles", "Administrar roles y permisos", "Sistema", "Crear roles y decidir qué puede hacer cada uno"),
    ("administrar_parametros", "Administrar parámetros y feriados", "Sistema", "Hora de entrada, tolerancia, corte, umbrales de alertas y feriados"),
]

# Permisos con los que arranca cada rol la primera vez. Luego se cambian en «Cuentas y roles».
PERMISOS_INICIALES = {
    1: ["importar", "ver_cargas", "ver_personal", "ver_marcaciones", "ver_novedades", "ver_horarios",
        "ver_parte_diario", "ver_indicadores", "exportar", "ver_alertas", "gestionar_notas",
        "ver_todos_departamentos", "ver_auditoria", "corregir_marcaciones"],
    2: ["ver_personal", "ver_marcaciones", "ver_novedades", "ver_horarios", "ver_parte_diario",
        "ver_indicadores", "exportar", "ver_alertas"],
    3: ["ver_novedades", "ver_nomina", "exportar", "ver_todos_departamentos"],
    4: ["ver_cargas", "ver_personal", "ver_marcaciones", "ver_novedades", "ver_horarios", "ver_indicadores",
        "ver_nomina", "exportar", "ver_alertas", "ver_todos_departamentos", "ver_auditoria", "administrar_usuarios"],
    5: [p[0] for p in PERMISOS],
}

# Turnos de ejemplo: las horas están POR CONFIRMAR con NetPlus y se editan en «Horarios y turnos»
TURNOS_INICIALES = [
    # (nombre, días, inicio, fin, regreso del almuerzo, adicional)
    ("Sábado", "6", "08:00", "13:00", None, 1),
    ("Noche (lunes a viernes)", "1,2,3,4,5", "18:00", "23:00", None, 1),
]

PARAMETROS_INICIALES = [
    # (clave, valor, nombre, descripción, tipo, grupo)
    ("hora_entrada_defecto", "08:00", "Hora de entrada general",
     "Se usa para medir el atraso de quien no tiene un horario importado (RN-10)", "hora", "Asistencia"),
    ("tolerancia_minutos", "5", "Tolerancia de atraso (minutos)",
     "Una entrada hasta estos minutos después de la hora de inicio no cuenta como atraso", "entero", "Asistencia"),
    ("tolerancia_dias", "3", "Días de tolerancia permitidos",
     "Llegar tarde dentro de la tolerancia se perdona estos días; desde el siguiente ya cuenta como atraso (0 = sin límite)", "entero", "Asistencia"),
    ("tolerancia_periodo", "corte", "Los días de tolerancia se cuentan por",
     "Al empezar un nuevo corte o una nueva semana el conteo vuelve a cero", "opcion", "Asistencia"),
    ("hora_salida_defecto", "19:00", "Hora de salida general",
     "Se usa para detectar horas extras de quien no tiene un turno asignado", "hora", "Asistencia"),
    ("regreso_almuerzo_defecto", "15:00", "Hora de regreso del almuerzo",
     "Volver después de esta hora más la tolerancia se muestra como regreso tarde", "hora", "Asistencia"),
    ("minimo_horas_extras", "30", "Mínimo para detectar horas extras (minutos)",
     "Quedarse menos de este tiempo después de la salida no se propone como hora extra", "entero", "Asistencia"),
    ("dia_inicio_corte", "21", "Día de inicio del periodo de corte",
     "El periodo va de este día al día anterior del mes siguiente (RN-04: del 21 al 20)", "entero", "Asistencia"),
    ("dias_laborables", "1,2,3,4,5", "Días laborables",
     "Días de la semana que se evalúan (1 = lunes … 7 = domingo). Los demás no cuentan como falta", "dias", "Asistencia"),
    ("minutos_inactividad", "15", "Cierre de sesión por inactividad (minutos)", "RNF-16", "entero", "Seguridad"),
    ("alerta_faltas", "2", "Alerta por faltas en el periodo",
     "Se avisa cuando un colaborador acumula esta cantidad de faltas sin justificar", "entero", "Alertas"),
    ("alerta_atrasos", "3", "Alerta por atrasos en el periodo",
     "Se avisa cuando un colaborador acumula esta cantidad de atrasos", "entero", "Alertas"),
    ("alerta_incompletas", "2", "Alerta por días con marcación incompleta",
     "Entrada sin salida o marcaciones repetidas", "entero", "Alertas"),
    ("alerta_almuerzo", "3", "Alerta por regresos tarde del almuerzo",
     "Se avisa cuando un colaborador acumula esta cantidad en el corte (0 = sin alerta)", "entero", "Alertas"),
    ("alerta_horas_extras", "20", "Alerta por horas extras aprobadas en el periodo",
     "Se avisa cuando un colaborador supera estas horas extras", "entero", "Alertas"),
    ("alerta_dias_pendiente", "5", "Alerta por solicitud pendiente (días)",
     "Se avisa cuando una solicitud sigue pendiente después de estos días", "entero", "Alertas"),
]

# Calendario oficial de feriados nacionales 2026 (Viceministerio de Turismo, con traslados)
FERIADOS_INICIALES = [
    ("2026-01-01", "Año Nuevo"), ("2026-01-02", "Año Nuevo (puente)"),
    ("2026-02-16", "Carnaval"), ("2026-02-17", "Carnaval"),
    ("2026-04-03", "Viernes Santo"), ("2026-05-01", "Día del Trabajo"),
    ("2026-05-25", "Batalla de Pichincha"), ("2026-08-10", "Primer Grito de Independencia"),
    ("2026-10-09", "Independencia de Guayaquil"), ("2026-11-02", "Día de los Difuntos"),
    ("2026-11-03", "Independencia de Cuenca"), ("2026-12-25", "Navidad"),
]


def get_db():
    """Conexión a la base de datos (una por petición)."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def ruta(db):
    """Ubicación del archivo de la base de datos."""
    return db.execute("PRAGMA database_list").fetchone()[2]


def close_db(_exc=None):
    """Cierra la conexión al terminar la petición."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _agregar_columna(conn, tabla, columna, definicion):
    """Agrega una columna a una base antigua, si le falta."""
    columnas = [fila[1] for fila in conn.execute(f"PRAGMA table_info({tabla})")]
    if columna not in columnas:
        conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def _datos_iniciales(conn, app):
    """Inserta roles, permisos, parámetros y el administrador. Solo si no existen."""
    conn.executemany("INSERT OR IGNORE INTO roles (id_rol, nombre, descripcion, color, es_sistema) VALUES (?, ?, ?, ?, ?)",
                     ROLES_INICIALES)
    for orden, (codigo, nombre, modulo, descripcion) in enumerate(PERMISOS):
        conn.execute("INSERT INTO permisos (codigo, nombre, modulo, descripcion, orden) VALUES (?, ?, ?, ?, ?) "
                     "ON CONFLICT(codigo) DO UPDATE SET nombre = excluded.nombre, modulo = excluded.modulo, "
                     "descripcion = excluded.descripcion, orden = excluded.orden",
                     (codigo, nombre, modulo, descripcion, orden))
    conn.executemany("INSERT OR IGNORE INTO parametros (clave, valor, nombre, descripcion, tipo, grupo) VALUES (?, ?, ?, ?, ?, ?)",
                     PARAMETROS_INICIALES)

    # Los permisos iniciales se cargan una sola vez; después manda lo que se configure en el sistema
    if not conn.execute("SELECT 1 FROM parametros WHERE clave = '_permisos_cargados'").fetchone():
        for id_rol, codigos in PERMISOS_INICIALES.items():
            conn.executemany("INSERT OR IGNORE INTO rol_permiso (id_rol, codigo) VALUES (?, ?)",
                             [(id_rol, c) for c in codigos])
        conn.executemany("INSERT OR IGNORE INTO feriados (fecha, descripcion) VALUES (?, ?)", FERIADOS_INICIALES)
        conn.execute("INSERT INTO parametros (clave, valor, nombre, tipo, grupo) "
                     "VALUES ('_permisos_cargados', '1', 'Control interno', 'texto', '_interno')")

    # Un rol de sistema (Administrador) siempre conserva todos los permisos de administración
    for (id_rol,) in conn.execute("SELECT id_rol FROM roles WHERE es_sistema = 1").fetchall():
        conn.executemany("INSERT OR IGNORE INTO rol_permiso (id_rol, codigo) VALUES (?, ?)",
                         [(id_rol, c) for c in ("administrar_usuarios", "administrar_roles", "administrar_parametros")])

    # Cuenta de administrador inicial: solo si no hay ningún usuario activo que pueda administrar roles.
    # El usuario y la clave salen de variables de entorno; la clave se debe cambiar en el primer ingreso.
    hay_admin = conn.execute(
        "SELECT 1 FROM usuarios u JOIN rol_permiso rp ON rp.id_rol = u.id_rol "
        "WHERE rp.codigo = 'administrar_roles' AND u.estado_cuenta = 'ACTIVA'").fetchone()
    if not hay_admin:
        usuario = app.config.get("ADMIN_USUARIO", "administrador")
        if not conn.execute("SELECT 1 FROM usuarios WHERE nombre_usuario = ?", (usuario,)).fetchone():
            id_rol = conn.execute("SELECT id_rol FROM roles WHERE es_sistema = 1 ORDER BY id_rol LIMIT 1").fetchone()[0]
            conn.execute(
                "INSERT INTO usuarios (nombre_usuario, nombre, contrasena_hash, id_rol, debe_cambiar_clave) VALUES (?, ?, ?, ?, 1)",
                (usuario, "Administrador del sistema", generate_password_hash(app.config.get("ADMIN_CLAVE", "Nettplus2026")), id_rol))


# Sprint 4 · SCRUM-42: lo que el resto del sistema entiende por «marcación».
# Une las marcaciones importadas que nunca se corrigieron con la última versión de cada marcación
# corregida o agregada a mano, y deja fuera las anuladas. Todas las consultas, indicadores,
# alertas, parte diario y nómina leen esta vista; registros_asistencia queda intacta.
# Se vuelve a crear en cada arranque para que siempre tenga la definición actual.
VISTA_MARCACIONES_VIGENTES = """
DROP VIEW IF EXISTS marcaciones_vigentes;
CREATE VIEW marcaciones_vigentes AS
SELECT r.id_registro, r.id_colaborador, r.fecha, r.hora_marcacion, r.tipo_marcacion,
       r.forma_marcacion, r.fuente, r.id_importacion,
       0 AS corregida, NULL AS motivo_correccion
FROM registros_asistencia r
WHERE NOT EXISTS (SELECT 1 FROM correcciones_marcacion c WHERE c.id_marcacion = r.id_registro)
UNION ALL
SELECT c.id_marcacion, c.id_colaborador, c.fecha, c.hora_marcacion, c.tipo_marcacion,
       'Corrección manual', 'NettPlus', NULL,
       1 AS corregida, c.motivo AS motivo_correccion
FROM correcciones_marcacion c
WHERE c.accion <> 'ANULAR'
  AND c.id_correccion = (SELECT MAX(ultima.id_correccion) FROM correcciones_marcacion ultima
                         WHERE ultima.id_marcacion = c.id_marcacion);
"""

# Permisos nuevos que se agregan una sola vez a bases ya existentes (después, manda lo que se
# configure en «Cuentas y roles»). (marca de control, id del rol, código del permiso)
PERMISOS_NUEVOS_POR_SPRINT = [
    ("_permisos_sprint4", 1, "corregir_marcaciones"),  # Asistente de RR.HH. (SCRUM-42)
]
# Sprint 5 y reunión con NetPlus: {id del rol: permisos}
PERMISOS_SPRINT5 = {
    1: ["ver_mi_area", "gestionar_turnos", "registrar_novedades", "aprobar_novedades", "revisar_novedades", "cerrar_periodo",
        "gestionar_salidas"],
    2: ["ver_mi_area", "gestionar_turnos", "registrar_novedades", "aprobar_novedades"],
    4: ["ver_mi_area", "cerrar_periodo"],
    5: ["ver_mi_area", "gestionar_turnos", "registrar_novedades", "aprobar_novedades", "revisar_novedades",
        "cerrar_periodo", "administrar_respaldos", "gestionar_salidas"],
}
PERMISOS_NUEVOS_POR_SPRINT += [(f"_sprint5_{rol}_{codigo}", rol, codigo)
                               for rol, codigos in PERMISOS_SPRINT5.items() for codigo in codigos]


def _agregar_permisos_nuevos(conn):
    for marca, id_rol, codigo in PERMISOS_NUEVOS_POR_SPRINT:
        if conn.execute("SELECT 1 FROM parametros WHERE clave = ?", (marca,)).fetchone():
            continue
        if conn.execute("SELECT 1 FROM roles WHERE id_rol = ?", (id_rol,)).fetchone():
            conn.execute("INSERT OR IGNORE INTO rol_permiso (id_rol, codigo) VALUES (?, ?)", (id_rol, codigo))
        conn.execute("INSERT INTO parametros (clave, valor, nombre, tipo, grupo) VALUES (?, '1', 'Control interno', 'texto', '_interno')",
                     (marca,))


def _agregar_turnos_iniciales(conn):
    """Crea los turnos de ejemplo una sola vez."""
    if conn.execute("SELECT 1 FROM parametros WHERE clave = '_turnos_iniciales'").fetchone():
        return
    conn.executemany("INSERT OR IGNORE INTO turnos (nombre, dias, hora_inicio, hora_fin, regreso_almuerzo, adicional) "
                     "VALUES (?, ?, ?, ?, ?, ?)", TURNOS_INICIALES)
    conn.execute("INSERT INTO parametros (clave, valor, nombre, tipo, grupo) "
                 "VALUES ('_turnos_iniciales', '1', 'Control interno', 'texto', '_interno')")


def init_db(app):
    """Crea la carpeta datos/ y las tablas, actualiza bases antiguas y carga los datos iniciales."""
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    with sqlite3.connect(app.config["DATABASE"]) as conn:
        conn.executescript(ESQUEMA)
        # Bases creadas antes del 03/12/2026
        _agregar_columna(conn, "usuarios", "id_departamento", "INTEGER REFERENCES departamentos(id_departamento)")
        _agregar_columna(conn, "usuarios", "debe_cambiar_clave", "INTEGER NOT NULL DEFAULT 0")
        _agregar_columna(conn, "usuarios", "ultimo_acceso", "TEXT")
        _agregar_columna(conn, "roles", "color", "TEXT NOT NULL DEFAULT '#73B542'")
        _agregar_columna(conn, "roles", "es_sistema", "INTEGER NOT NULL DEFAULT 0")
        # Turnos asignados a mano (22/12/2026): se copian los datos del turno, así editarlo no cambia el historial
        for columna, definicion in (("id_turno", "INTEGER REFERENCES turnos(id_turno)"), ("nombre_turno", "TEXT"),
                                    ("dias", "TEXT"), ("regreso_almuerzo", "TEXT"),
                                    ("adicional", "INTEGER NOT NULL DEFAULT 0"),
                                    ("id_usuario", "INTEGER REFERENCES usuarios(id_usuario)")):
            _agregar_columna(conn, "horarios", columna, definicion)
        for columna, definicion in (("origen", "TEXT NOT NULL DEFAULT 'IMPORTADA'"),   # IMPORTADA · MANUAL · DETECTADA
                                    ("decidido_por", "INTEGER REFERENCES usuarios(id_usuario)"),
                                    ("revisado_por", "INTEGER REFERENCES usuarios(id_usuario)"),
                                    ("revisado_el", "TEXT")):
            _agregar_columna(conn, "novedades", columna, definicion)
        _datos_iniciales(conn, app)
        _agregar_permisos_nuevos(conn)
        _agregar_turnos_iniciales(conn)
        conn.executescript(VISTA_MARCACIONES_VIGENTES)
        # Colores de los roles base en bases migradas (antes no tenían color)
        for id_rol, _n, _d, color, es_sistema in ROLES_INICIALES:
            conn.execute("UPDATE roles SET color = ?, es_sistema = MAX(es_sistema, ?) WHERE id_rol = ? AND color = '#73B542'",
                         (color, es_sistema, id_rol))
    app.teardown_appcontext(close_db)
