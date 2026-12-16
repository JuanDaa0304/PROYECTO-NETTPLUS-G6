"""MODELO · Correcciones de marcación (tabla correcciones_marcacion) · Sprint 4 · SCRUM-42 (RF-05-5).

La tabla `correcciones_marcacion` es de solo inserción (ver base_datos.py). Aquí no hay UPDATE ni DELETE
sobre marcaciones: corregir es agregar una fila nueva que la vista `marcaciones_vigentes` toma como
la versión actual.
"""


def iniciar_transaccion(db):
    """BEGIN IMMEDIATE reserva la escritura desde la primera lectura, así dos personas que corrigen
    la misma marcación a la vez no pueden pisarse."""
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")


def obtener_marcacion_vigente(db, id_marcacion):
    """La marcación tal como se ve hoy (ya con sus correcciones), o None si no existe o fue anulada."""
    return db.execute("SELECT * FROM marcaciones_vigentes WHERE id_registro = ?", (id_marcacion,)).fetchone()


def hay_otra_marcacion_a_esa_hora(db, id_colaborador, fecha, hora, excepto_id_marcacion=None):
    """True si el colaborador ya tiene otra marcación vigente el mismo día a la misma hora."""
    return db.execute(
        "SELECT 1 FROM marcaciones_vigentes WHERE id_colaborador = ? AND fecha = ? AND hora_marcacion = ? "
        "AND id_registro IS NOT ?",
        (id_colaborador, fecha, hora, excepto_id_marcacion),
    ).fetchone() is not None


def insertar(db, id_marcacion, accion, id_colaborador, fecha, hora, tipo, valor_anterior, motivo, id_usuario):
    """Guarda una corrección y devuelve su id_correccion.
    En un AGREGAR todavía no existe la marcación: se le asigna como id el id_correccion en negativo."""
    cursor = db.execute(
        "INSERT INTO correcciones_marcacion (id_marcacion, accion, id_colaborador, fecha, hora_marcacion, "
        "tipo_marcacion, valor_anterior, motivo, id_usuario) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (id_marcacion, accion, id_colaborador, fecha, hora, tipo, valor_anterior, motivo, id_usuario),
    )
    id_correccion = cursor.lastrowid
    if id_marcacion is None:
        db.execute("UPDATE correcciones_marcacion SET id_marcacion = ? WHERE id_correccion = ?",
                   (-id_correccion, id_correccion))
    return id_correccion


def listar_por_colaborador(db, id_colaborador, desde=None, hasta=None, limite=50):
    """Correcciones de un colaborador, de la más reciente a la más antigua, con quién las hizo."""
    sql = ("SELECT c.*, u.nombre AS usuario FROM correcciones_marcacion c "
           "LEFT JOIN usuarios u ON u.id_usuario = c.id_usuario WHERE c.id_colaborador = ?")
    parametros = [id_colaborador]
    if desde:
        sql += " AND c.fecha >= ?"
        parametros.append(desde)
    if hasta:
        sql += " AND c.fecha <= ?"
        parametros.append(hasta)
    sql += " ORDER BY c.id_correccion DESC LIMIT ?"
    parametros.append(limite)
    return db.execute(sql, parametros).fetchall()
