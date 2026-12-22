"""MODELO · Catálogo de turnos (tabla turnos). Las asignaciones a personas están en horario_modelo.py."""


def listar(db):
    """Todos los turnos, primero los activos."""
    return db.execute("SELECT * FROM turnos ORDER BY activo DESC, nombre").fetchall()


def obtener(db, id_turno):
    """Un turno, o None."""
    return db.execute("SELECT * FROM turnos WHERE id_turno = ?", (id_turno,)).fetchone()


def guardar(db, valores, id_turno=None):
    """Crea o edita un turno. valores: nombre, días, inicio, fin, regreso del almuerzo y adicional."""
    if id_turno:
        db.execute("UPDATE turnos SET nombre = ?, dias = ?, hora_inicio = ?, hora_fin = ?, regreso_almuerzo = ?, adicional = ? "
                   "WHERE id_turno = ?", valores + (id_turno,))
    else:
        db.execute("INSERT INTO turnos (nombre, dias, hora_inicio, hora_fin, regreso_almuerzo, adicional) VALUES (?, ?, ?, ?, ?, ?)", valores)


def cambiar_estado(db, id_turno):
    """Activa o desactiva un turno."""
    db.execute("UPDATE turnos SET activo = 1 - activo WHERE id_turno = ?", (id_turno,))
