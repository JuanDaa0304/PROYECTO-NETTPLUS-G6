"""MODELO · Trazabilidad (tabla eventos_auditoria)."""


def registrar(db, id_usuario, accion, detalle=""):
    """Anota un evento: quién, qué hizo y el detalle."""
    db.execute(
        "INSERT INTO eventos_auditoria (id_usuario, accion, detalle) VALUES (?, ?, ?)",
        (id_usuario, accion, detalle),
    )


def _filtros(f):
    """Arma las condiciones WHERE de la consulta."""
    sql = "FROM eventos_auditoria e LEFT JOIN usuarios u ON u.id_usuario = e.id_usuario WHERE 1 = 1"
    params = []
    if f["accion"]:
        sql += " AND e.accion = ?"; params.append(f["accion"])
    if f["usuario"]:
        sql += " AND e.id_usuario = ?"; params.append(f["usuario"])
    if f["desde"]:
        sql += " AND e.fecha_hora >= ?"; params.append(f["desde"])
    if f["hasta"]:
        sql += " AND e.fecha_hora < date(?, '+1 day')"; params.append(f["hasta"])
    if f["q"]:
        sql += " AND e.detalle LIKE ?"; params.append(f"%{f['q']}%")
    return sql, params


def contar(db, f):
    """Cuántos eventos cumplen los filtros."""
    sql, params = _filtros(f)
    return db.execute("SELECT COUNT(*) " + sql, params).fetchone()[0]


def listar(db, f, limite=-1, desplazamiento=0):
    """Eventos filtrados, del más nuevo al más viejo (limite -1 = todos)."""
    sql, params = _filtros(f)
    return db.execute("SELECT e.*, u.nombre AS usuario, u.nombre_usuario " + sql +
                      " ORDER BY e.id_evento DESC LIMIT ? OFFSET ?", params + [limite, desplazamiento]).fetchall()


def contar_por_accion(db, f):
    """Cuántos eventos hay de cada tipo."""
    sql, params = _filtros(f)
    return db.execute("SELECT e.accion, COUNT(*) AS n " + sql + " GROUP BY e.accion ORDER BY n DESC", params).fetchall()


def contar_ingresos_desde(db, fecha):
    """Inicios de sesión desde una fecha."""
    return db.execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'INICIO_SESION' "
                      "AND fecha_hora >= ?", (fecha,)).fetchone()[0]


def contar_rechazados_7_dias(db):
    """Accesos rechazados en los últimos 7 días."""
    return db.execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'ACCESO_RECHAZADO' "
                      "AND fecha_hora >= date('now', '-7 day')").fetchone()[0]


def ultimo_cambio(db):
    """Id del último evento que cambió datos (sin contar ingresos ni descargas). Lo usan las alertas."""
    return db.execute("SELECT COALESCE(MAX(id_evento), 0) FROM eventos_auditoria WHERE accion NOT IN "
                      "('INICIO_SESION', 'CIERRE_SESION', 'ACCESO_RECHAZADO', 'EXPORTACION', 'EXPORTACION_PDF')").fetchone()[0]
