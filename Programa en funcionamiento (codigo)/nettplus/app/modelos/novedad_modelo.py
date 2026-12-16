"""MODELO · Permisos, ausencias, vacaciones y horas extras (tabla novedades)."""


def buscar(db, id_colaborador, tipo, fecha_inicio, hora_inicio):
    """¿Ya existe esa solicitud?"""
    return db.execute(
        "SELECT * FROM novedades WHERE id_colaborador = ? AND tipo_novedad = ? AND fecha_inicio = ? "
        "AND COALESCE(hora_inicio, '') = COALESCE(?, '')",
        (id_colaborador, tipo, fecha_inicio, hora_inicio),
    ).fetchone()


def insertar(db, id_importacion, n):
    """Guarda una solicitud."""
    db.execute(
        "INSERT INTO novedades (id_colaborador, tipo_novedad, fecha_inicio, fecha_fin, hora_inicio, hora_fin, horas, "
        "motivo, estado_aprobacion, id_importacion) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (n["id"], n["tipo"], n["desde"], n["hasta"], n["hora_inicio"], n["hora_fin"], n["horas"], n["motivo"],
         n["estado"], id_importacion),
    )


def actualizar_estado(db, id_novedad, estado, id_importacion):
    """Cambia el estado de una solicitud que ya estaba cargada."""
    db.execute("UPDATE novedades SET estado_aprobacion = ?, id_importacion = ? WHERE id_novedad = ?",
               (estado, id_importacion, id_novedad))


def del_dia(db, fecha):
    """Solicitud de cada colaborador en una fecha (las aprobadas primero)."""
    filas = db.execute(
        "SELECT * FROM novedades WHERE fecha_inicio <= ? AND fecha_fin >= ? AND tipo_novedad <> 'HORAS EXTRAS' "
        "ORDER BY CASE estado_aprobacion WHEN 'APROBADO' THEN 0 WHEN 'PENDIENTE' THEN 1 ELSE 2 END",
        (fecha, fecha),
    ).fetchall()
    salida = {}
    for f in filas:
        salida.setdefault(f["id_colaborador"], f)
    return salida


def listar(db, texto="", id_departamento=None, tipo="", estado="", desde=None, hasta=None):
    """Solicitudes filtradas (pantalla Permisos y horas extras)."""
    sql = ("SELECT n.*, c.nombres, d.nombre AS departamento FROM novedades n "
           "JOIN colaboradores c ON c.id_colaborador = n.id_colaborador "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE 1 = 1")
    params = []
    if texto:
        sql += " AND (c.id_colaborador = ? OR c.nombres LIKE ?)"; params += [texto, f"%{texto}%"]
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    if tipo:
        sql += " AND n.tipo_novedad = ?"; params.append(tipo)
    if estado:
        sql += " AND n.estado_aprobacion = ?"; params.append(estado)
    if desde:
        sql += " AND n.fecha_fin >= ?"; params.append(desde)
    if hasta:
        sql += " AND n.fecha_inicio <= ?"; params.append(hasta)
    sql += " ORDER BY n.fecha_inicio DESC, c.nombres"
    return db.execute(sql, params).fetchall()


def contar_pendientes(db, desde, hasta):
    """Solicitudes pendientes en un rango de fechas."""
    return db.execute("SELECT COUNT(*) FROM novedades WHERE estado_aprobacion = 'PENDIENTE' AND fecha_inicio <= ? "
                      "AND fecha_fin >= ?", (hasta, desde)).fetchone()[0]


def pendientes_antiguas(db, limite, id_departamento=None):
    """Solicitudes pendientes desde antes de una fecha (alertas)."""
    sql = ("SELECT n.*, c.nombres, d.nombre AS departamento FROM novedades n JOIN colaboradores c ON c.id_colaborador = n.id_colaborador "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
           "WHERE n.estado_aprobacion = 'PENDIENTE' AND n.fecha_inicio <= ?")
    params = [limite]
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    return db.execute(sql + " ORDER BY n.fecha_inicio", params).fetchall()


def del_rango(db, ids, desde, hasta):
    """Solicitudes que se cruzan con un rango de fechas (estadísticas)."""
    marcas_ids = ",".join("?" * len(ids))
    return db.execute(
        f"SELECT * FROM novedades WHERE id_colaborador IN ({marcas_ids}) AND fecha_inicio <= ? AND fecha_fin >= ?",
        list(ids) + [hasta, desde]).fetchall()


def huella(db):
    """Código que cambia cuando hay solicitudes nuevas."""
    return db.execute("SELECT COALESCE(MAX(id_novedad), 0) || '-' || COUNT(*) FROM novedades").fetchone()[0]
