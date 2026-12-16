"""MODELO · Feriados (tabla feriados)."""


def del_anio(db, anio):
    """Feriados de un año."""
    return db.execute("SELECT * FROM feriados WHERE fecha LIKE ? ORDER BY fecha", (f"{anio}-%",)).fetchall()


def anios(db):
    """Años que tienen feriados."""
    return [r[0] for r in db.execute("SELECT DISTINCT substr(fecha, 1, 4) FROM feriados ORDER BY 1 DESC")]


def del_rango(db, desde=None, hasta=None):
    """Feriados entre dos fechas: {fecha: motivo}."""
    sql, params = "SELECT fecha, descripcion FROM feriados WHERE 1 = 1", []
    if desde:
        sql += " AND fecha >= ?"; params.append(str(desde))
    if hasta:
        sql += " AND fecha <= ?"; params.append(str(hasta))
    return {f["fecha"]: f["descripcion"] for f in db.execute(sql, params).fetchall()}


def guardar(db, fecha, descripcion):
    """Agrega un feriado o cambia su motivo."""
    db.execute("INSERT INTO feriados (fecha, descripcion) VALUES (?, ?) "
               "ON CONFLICT(fecha) DO UPDATE SET descripcion = excluded.descripcion", (fecha, descripcion))


def eliminar(db, fecha):
    """Borra un feriado."""
    db.execute("DELETE FROM feriados WHERE fecha = ?", (fecha,))


def huella(db):
    """Código que cambia cuando cambian los feriados."""
    return db.execute("SELECT COUNT(*) || '-' || COALESCE(MAX(fecha), '') FROM feriados").fetchone()[0]
