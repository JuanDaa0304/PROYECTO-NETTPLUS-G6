"""MODELO · Cierres del periodo de corte (tabla cierres_periodo) · SCRUM-43."""


def vigente(db, inicio):
    """El cierre del periodo que empieza en esa fecha, o None si está abierto."""
    return db.execute("SELECT * FROM cierres_periodo WHERE fecha_inicio = ? AND estado = 'CERRADO'", (str(inicio),)).fetchone()


def hay_cerrado(db, desde, hasta):
    """¿Alguna fecha del rango cae en un periodo cerrado?"""
    return db.execute("SELECT 1 FROM cierres_periodo WHERE estado = 'CERRADO' AND fecha_inicio <= ? AND fecha_fin >= ?",
                      (str(hasta), str(desde))).fetchone() is not None


def cerrar(db, inicio, fin, id_usuario, observacion, resumen):
    """Guarda el cierre con la nómina de ese momento (JSON)."""
    db.execute("INSERT INTO cierres_periodo (fecha_inicio, fecha_fin, id_usuario, observacion, resumen) VALUES (?, ?, ?, ?, ?)",
               (inicio, fin, id_usuario, observacion, resumen))


def reabrir(db, id_cierre, id_usuario, motivo):
    """Marca el cierre como reabierto (no se borra)."""
    db.execute("UPDATE cierres_periodo SET estado = 'REABIERTO', reabierto_por = ?, reabierto_el = datetime('now', 'localtime'), "
               "motivo_reapertura = ? WHERE id_cierre = ?", (id_usuario, motivo, id_cierre))


def historial(db):
    """Todos los cierres, con quién cerró y quién reabrió."""
    return db.execute("SELECT c.*, u.nombre AS usuario, r.nombre AS reabrio FROM cierres_periodo c "
                      "LEFT JOIN usuarios u ON u.id_usuario = c.id_usuario LEFT JOIN usuarios r ON r.id_usuario = c.reabierto_por "
                      "ORDER BY c.id_cierre DESC").fetchall()
