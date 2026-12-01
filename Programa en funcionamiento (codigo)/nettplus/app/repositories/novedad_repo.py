"""Acceso a datos de novedades: permisos, ausencias, vacaciones y horas extras (RF-01-9). Clase Novedad."""


def buscar(db, id_colaborador, tipo, fecha_inicio, hora_inicio):
    return db.execute(
        "SELECT * FROM novedades WHERE id_colaborador = ? AND tipo_novedad = ? AND fecha_inicio = ? "
        "AND COALESCE(hora_inicio, '') = COALESCE(?, '')",
        (id_colaborador, tipo, fecha_inicio, hora_inicio),
    ).fetchone()


def insertar(db, id_importacion, n):
    db.execute(
        "INSERT INTO novedades (id_colaborador, tipo_novedad, fecha_inicio, fecha_fin, hora_inicio, hora_fin, horas, "
        "motivo, estado_aprobacion, id_importacion) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (n["id"], n["tipo"], n["desde"], n["hasta"], n["hora_inicio"], n["hora_fin"], n["horas"], n["motivo"],
         n["estado"], id_importacion),
    )


def actualizar_estado(db, id_novedad, estado, id_importacion):
    """Una solicitud que estaba pendiente y luego el líder aprobó o rechazó llega en un reporte nuevo."""
    db.execute("UPDATE novedades SET estado_aprobacion = ?, id_importacion = ? WHERE id_novedad = ?",
               (estado, id_importacion, id_novedad))


def del_dia(db, fecha):
    """Novedades que cubren la fecha, agrupadas por colaborador (aprobadas primero)."""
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
