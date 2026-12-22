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
        "SELECT * FROM horarios WHERE id_colaborador = ? AND id_turno IS NULL AND fecha_inicio_vigencia <= date('now') "
        "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= date('now')) ORDER BY fecha_inicio_vigencia DESC LIMIT 1",
        (id_colaborador,)).fetchone() or db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? AND id_turno IS NULL ORDER BY fecha_inicio_vigencia DESC LIMIT 1", (id_colaborador,)).fetchone()


def del_rango(db, ids, desde, hasta):
    """Horarios que se cruzan con un rango de fechas (estadísticas)."""
    marcas_ids = ",".join("?" * len(ids))
    return db.execute(
        f"SELECT * FROM horarios WHERE id_colaborador IN ({marcas_ids}) AND fecha_inicio_vigencia <= ? "
        "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= ?) ORDER BY fecha_inicio_vigencia, id_horario",
        list(ids) + [hasta, desde]).fetchall()


def turnos_de(db, id_colaborador, desde):
    """Turnos asignados a una persona que siguen vigentes desde una fecha (ficha)."""
    return db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? AND id_turno IS NOT NULL AND (fecha_fin_vigencia IS NULL "
        "OR fecha_fin_vigencia >= ?) ORDER BY fecha_inicio_vigencia", (id_colaborador, desde)).fetchall()


def obtener(db, id_horario):
    """Un horario o turno asignado, con los datos de la persona."""
    return db.execute(
        "SELECT h.*, c.nombres, c.id_departamento FROM horarios h JOIN colaboradores c ON c.id_colaborador = h.id_colaborador "
        "WHERE h.id_horario = ?", (id_horario,)).fetchone()


def choca_con_turno(db, id_colaborador, turno, desde, hasta):
    """¿Ya tiene ese turno en esas fechas, u otro horario con el mismo inicio?"""
    return db.execute(
        "SELECT 1 FROM horarios WHERE id_colaborador = ? AND ((id_turno = ? AND fecha_inicio_vigencia <= ? "
        "AND COALESCE(fecha_fin_vigencia, '9999-12-31') >= ?) OR (fecha_inicio_vigencia = ? AND hora_inicio = ?))",
        (id_colaborador, turno["id_turno"], hasta or "9999-12-31", desde, desde, turno["hora_inicio"])).fetchone() is not None


def asignar_turno(db, id_colaborador, turno, desde, hasta, id_usuario):
    """Asigna un turno copiando sus horas, así editarlo después no cambia el historial."""
    db.execute(
        "INSERT INTO horarios (id_colaborador, tipo_horario, hora_inicio, hora_fin, fecha_inicio_vigencia, fecha_fin_vigencia, "
        "id_turno, nombre_turno, dias, regreso_almuerzo, adicional, id_usuario) VALUES (?, 'TURNO', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (id_colaborador, turno["hora_inicio"], turno["hora_fin"], desde, hasta, turno["id_turno"], turno["nombre"], turno["dias"],
         turno["regreso_almuerzo"], turno["adicional"], id_usuario))


def cambiar_fin(db, id_horario, hasta):
    """Cambia la última fecha de un horario."""
    db.execute("UPDATE horarios SET fecha_fin_vigencia = ? WHERE id_horario = ?", (hasta, id_horario))


def eliminar(db, id_horario):
    """Quita un horario asignado."""
    db.execute("DELETE FROM horarios WHERE id_horario = ?", (id_horario,))
