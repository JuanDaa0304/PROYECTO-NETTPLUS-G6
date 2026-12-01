"""Capa de acceso a datos: conexión SQLite y creación del esquema.

El esquema sigue el diagrama de clases de Enterprise Architect (paquete 05).
"""
import os
import sqlite3

from flask import current_app, g
from werkzeug.security import generate_password_hash

ESQUEMA = """
CREATE TABLE IF NOT EXISTS roles (
    id_rol      INTEGER PRIMARY KEY,
    nombre      TEXT UNIQUE NOT NULL,
    descripcion TEXT
);

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_usuario  TEXT UNIQUE NOT NULL,
    nombre          TEXT NOT NULL,
    contrasena_hash TEXT NOT NULL,
    id_rol          INTEGER NOT NULL REFERENCES roles(id_rol),
    estado_cuenta   TEXT NOT NULL DEFAULT 'ACTIVA',
    id_departamento INTEGER REFERENCES departamentos(id_departamento)  -- solo Jefe de área (RF-02-3)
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

CREATE INDEX IF NOT EXISTS ix_horario_colab ON horarios(id_colaborador, fecha_inicio_vigencia);
CREATE INDEX IF NOT EXISTS ix_novedad_colab ON novedades(id_colaborador, fecha_inicio, fecha_fin);
CREATE INDEX IF NOT EXISTS ix_registro_fecha ON registros_asistencia(fecha);
CREATE INDEX IF NOT EXISTS ix_registro_colab ON registros_asistencia(id_colaborador);
"""

ROLES = [
    (1, "Asistente de RR.HH.", "Importa archivos, consulta y genera reportes"),
    (2, "Jefe de área", "Consulta la asistencia de su área"),
    (3, "Contabilidad", "Consulta reportes mensuales para nómina"),
    (4, "Desarrollo organizacional", "Indicadores, trazabilidad y administración de cuentas"),
]

# Usuarios de prueba (cambiar las contraseñas antes de usar en producción)
# (usuario, nombre, clave, rol, departamento). El departamento del jefe es el código de Z-BioTime
# (7 = Logística en los archivos de ejemplo); en el Sprint 5 se asignará en "Cuentas y roles" (RF-05-4).
USUARIOS_DEMO = [
    ("admin", "Administrador RR.HH.", "admin123", 1, None),
    ("desarrollo", "Desarrollo Organizacional", "desarrollo123", 4, None),
    ("jefe", "Jefe de Logística", "jefe123", 2, 7),
    ("contabilidad", "Contabilidad", "conta123", 3, None),
]


def get_db():
    """Devuelve la conexión de la petición actual (una por petición)."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Crea la carpeta data/, las tablas y los datos iniciales."""
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    with sqlite3.connect(app.config["DATABASE"]) as conn:
        conn.executescript(ESQUEMA)
        # Bases creadas antes del 30/11/2026: agregar la columna del departamento del jefe
        columnas = [fila[1] for fila in conn.execute("PRAGMA table_info(usuarios)")]
        if "id_departamento" not in columnas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN id_departamento INTEGER REFERENCES departamentos(id_departamento)")
        conn.executemany("INSERT OR IGNORE INTO roles VALUES (?, ?, ?)", ROLES)
        for usuario, nombre, clave, rol, depto in USUARIOS_DEMO:
            existe = conn.execute(
                "SELECT 1 FROM usuarios WHERE nombre_usuario = ?", (usuario,)
            ).fetchone()
            if not existe:
                conn.execute(
                    "INSERT INTO usuarios (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento) VALUES (?, ?, ?, ?, ?)",
                    (usuario, nombre, generate_password_hash(clave), rol, depto),
                )
            elif depto:
                conn.execute("UPDATE usuarios SET id_departamento = ? WHERE nombre_usuario = ? AND id_departamento IS NULL",
                             (depto, usuario))
    app.teardown_appcontext(close_db)
