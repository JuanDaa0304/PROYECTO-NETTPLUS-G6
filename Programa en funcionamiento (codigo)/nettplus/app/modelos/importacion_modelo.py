"""MODELO · Cargas de archivos y sus incidencias."""


def crear(db, id_usuario, nombre_archivo, formato, tipo="MARCACIONES"):
    """Registra una carga nueva. tipo: MARCACIONES, HORARIOS o SOLICITUDES."""
    cur = db.execute(
        "INSERT INTO importaciones (id_usuario, nombre_archivo, tipo_importacion, formato_archivo, resultado) "
        "VALUES (?, ?, ?, ?, 'EN PROCESO')",
        (id_usuario, nombre_archivo, tipo, formato),
    )
    return cur.lastrowid


def guardar_incidencias(db, id_importacion, incidencias):
    """Guarda los problemas encontrados en el archivo."""
    db.executemany(
        "INSERT INTO incidencias_importacion (id_importacion, numero_fila, tipo_incidencia, descripcion) VALUES (?, ?, ?, ?)",
        [(id_importacion, fila, tipo, desc) for fila, tipo, desc in incidencias],
    )


def cerrar(db, id_importacion, leidos, cargados, errores, resultado):
    """Guarda el resultado final de la carga."""
    db.execute(
        "UPDATE importaciones SET registros_leidos = ?, registros_cargados = ?, registros_con_error = ?, resultado = ? "
        "WHERE id_importacion = ?",
        (leidos, cargados, errores, resultado, id_importacion),
    )


def listar(db, limite=50):
    """Últimas cargas."""
    return db.execute(
        "SELECT i.*, u.nombre AS usuario, "
        "  (SELECT COUNT(*) FROM incidencias_importacion x WHERE x.id_importacion = i.id_importacion) AS incidencias "
        "FROM importaciones i LEFT JOIN usuarios u ON u.id_usuario = i.id_usuario "
        "ORDER BY i.id_importacion DESC LIMIT ?",
        (limite,),
    ).fetchall()


def obtener(db, id_importacion):
    """Una carga por su id."""
    return db.execute(
        "SELECT i.*, u.nombre AS usuario FROM importaciones i LEFT JOIN usuarios u ON u.id_usuario = i.id_usuario "
        "WHERE i.id_importacion = ?",
        (id_importacion,),
    ).fetchone()


def incidencias(db, id_importacion):
    """Incidencias de una carga."""
    return db.execute(
        "SELECT * FROM incidencias_importacion WHERE id_importacion = ? ORDER BY tipo_incidencia, numero_fila",
        (id_importacion,),
    ).fetchall()


def ultima(db):
    """La carga más reciente."""
    return db.execute("SELECT * FROM importaciones ORDER BY id_importacion DESC LIMIT 1").fetchone()


def total_incidencias(db):
    """Total de incidencias."""
    return db.execute("SELECT COUNT(*) FROM incidencias_importacion").fetchone()[0]


def ultimo_id(db):
    """Id de la última carga."""
    return db.execute("SELECT COALESCE(MAX(id_importacion), 0) FROM importaciones").fetchone()[0]
