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


def listar(db, texto="", id_departamento=None, tipo="", estado="", desde=None, hasta=None, revision=""):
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
    if revision:
        sql += " AND n.estado_revision = ?"; params.append(revision)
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


def obtener(db, id_novedad):
    """Una solicitud, con los datos de la persona."""
    return db.execute(
        "SELECT n.*, c.nombres, c.id_departamento FROM novedades n JOIN colaboradores c ON c.id_colaborador = n.id_colaborador "
        "WHERE n.id_novedad = ?", (id_novedad,)).fetchone()


def se_cruza(db, id_colaborador, tipo, desde, hasta, hora_inicio, hora_fin):
    """¿La persona ya tiene una solicitud de ese tipo (no rechazada) en esas fechas y horas?"""
    return db.execute(
        "SELECT 1 FROM novedades WHERE id_colaborador = ? AND tipo_novedad = ? AND estado_aprobacion <> 'RECHAZADO' "
        "AND fecha_inicio <= ? AND fecha_fin >= ? AND (hora_inicio IS NULL OR ? IS NULL OR (hora_inicio < ? AND hora_fin > ?))",
        (id_colaborador, tipo, hasta, desde, hora_inicio, hora_fin, hora_inicio)).fetchone() is not None


def registrar(db, n, origen, decidido_por=None):
    """Guarda una solicitud hecha en el sistema. origen: MANUAL o DETECTADA (horas extras)."""
    db.execute(
        "INSERT INTO novedades (id_colaborador, tipo_novedad, fecha_inicio, fecha_fin, hora_inicio, hora_fin, horas, motivo, "
        "estado_aprobacion, origen, decidido_por) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (n["id"], n["tipo"], n["desde"], n["hasta"], n["hora_inicio"], n["hora_fin"], n["horas"], n["motivo"], n["estado"],
         origen, decidido_por))


def decidir(db, id_novedad, estado, id_usuario):
    """Aprueba o rechaza una solicitud."""
    db.execute("UPDATE novedades SET estado_aprobacion = ?, decidido_por = ? WHERE id_novedad = ?", (estado, id_usuario, id_novedad))


def marcar_revisada(db, id_novedad, id_usuario):
    """RF-04-4: Recursos Humanos confirma que la revisó."""
    db.execute("UPDATE novedades SET estado_revision = 'REVISADA', revisado_por = ?, revisado_el = datetime('now', 'localtime') "
               "WHERE id_novedad = ?", (id_usuario, id_novedad))


def contar_sin_revisar(db, desde, hasta):
    """Solicitudes sin revisar en un rango de fechas (cierre de periodo)."""
    return db.execute("SELECT COUNT(*) FROM novedades WHERE estado_revision = 'SIN REVISAR' AND fecha_inicio <= ? AND fecha_fin >= ?",
                      (hasta, desde)).fetchone()[0]
