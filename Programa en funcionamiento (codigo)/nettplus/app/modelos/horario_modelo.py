"""MODELO · Horarios y turnos (tabla horarios)."""


def existe(db, id_colaborador, fecha_inicio, hora_inicio):
    """¿Ya está guardado ese horario? (duplicados)"""
    return db.execute(
        "SELECT 1 FROM horarios WHERE id_colaborador = ? AND fecha_inicio_vigencia = ? AND hora_inicio = ?",
        (id_colaborador, fecha_inicio, hora_inicio),
    ).fetchone() is not None


def insertar_lote(db, id_importacion, horarios):
    """Guarda los horarios de un Excel."""
    db.executemany(
        "INSERT INTO horarios (id_colaborador, tipo_horario, hora_inicio, hora_fin, fecha_inicio_vigencia, "
        "fecha_fin_vigencia, id_importacion) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(h["id"], h["tipo"], h["hora_inicio"], h["hora_fin"], h["desde"], h["hasta"], id_importacion) for h in horarios],
    )


def vigentes_del_dia(db, fecha):
    """Horario vigente de cada colaborador en una fecha. Un turno temporal prevalece sobre el fijo."""
    filas = db.execute(
        "SELECT * FROM horarios WHERE fecha_inicio_vigencia <= ? AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= ?) "
        "ORDER BY id_colaborador, fecha_inicio_vigencia, id_horario",
        (fecha, fecha),
    ).fetchall()
    return {f["id_colaborador"]: f for f in filas}  # el último de cada colaborador queda en el diccionario


def listar(db, texto="", id_departamento=None):
    """Horarios filtrados (pantalla Horarios y turnos)."""
    sql = ("SELECT h.*, c.nombres, d.nombre AS departamento FROM horarios h "
           "JOIN colaboradores c ON c.id_colaborador = h.id_colaborador "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE 1 = 1")
    params = []
    if texto:
        sql += " AND (c.id_colaborador = ? OR c.nombres LIKE ?)"; params += [texto, f"%{texto}%"]
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    sql += " ORDER BY c.nombres, h.fecha_inicio_vigencia DESC"
    return db.execute(sql, params).fetchall()


def vigente_o_ultimo(db, id_colaborador):
    """Horario vigente hoy de una persona o, si no tiene, el último (ficha)."""
    return db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? AND fecha_inicio_vigencia <= date('now') "
        "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= date('now')) ORDER BY fecha_inicio_vigencia DESC LIMIT 1",
        (id_colaborador,)).fetchone() or db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? ORDER BY fecha_inicio_vigencia DESC LIMIT 1", (id_colaborador,)).fetchone()


def del_rango(db, ids, desde, hasta):
    """Horarios que se cruzan con un rango de fechas (estadísticas)."""
    marcas_ids = ",".join("?" * len(ids))
    return db.execute(
        f"SELECT * FROM horarios WHERE id_colaborador IN ({marcas_ids}) AND fecha_inicio_vigencia <= ? "
        "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= ?) ORDER BY fecha_inicio_vigencia, id_horario",
        list(ids) + [hasta, desde]).fetchall()
