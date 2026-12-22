"""MODELO · Salidas de personal (tabla salidas_colaborador).

Una persona está fuera desde el día siguiente a `fecha_salida` (su último día) hasta el día anterior a
`fecha_regreso`. Nunca se borra: así el historial y las nóminas anteriores se conservan.
"""


def esta_fuera(db, id_colaborador, fecha):
    """¿La persona ya no trabajaba ese día?"""
    return db.execute("SELECT 1 FROM salidas_colaborador WHERE id_colaborador = ? AND fecha_salida < ? "
                      "AND (fecha_regreso IS NULL OR fecha_regreso > ?)", (id_colaborador, fecha, fecha)).fetchone() is not None


def abierta(db, id_colaborador):
    """La salida sin regreso, o None."""
    return db.execute("SELECT * FROM salidas_colaborador WHERE id_colaborador = ? AND fecha_regreso IS NULL",
                      (id_colaborador,)).fetchone()


def listar(db, id_colaborador):
    """Historial de salidas y regresos de la persona, con quién los registró."""
    return db.execute("SELECT s.*, u.nombre AS usuario, r.nombre AS reactivo FROM salidas_colaborador s "
                      "LEFT JOIN usuarios u ON u.id_usuario = s.id_usuario LEFT JOIN usuarios r ON r.id_usuario = s.reactivado_por "
                      "WHERE s.id_colaborador = ? ORDER BY s.id_salida DESC", (id_colaborador,)).fetchall()


def de_personas(db, ids):
    """Salidas de varias personas (estadísticas)."""
    return db.execute(f"SELECT id_colaborador, fecha_salida, fecha_regreso FROM salidas_colaborador "
                      f"WHERE id_colaborador IN ({','.join('?' * len(ids))})", list(ids)).fetchall()


def registrar(db, id_colaborador, fecha_salida, motivo, id_usuario):
    """Guarda la salida."""
    db.execute("INSERT INTO salidas_colaborador (id_colaborador, fecha_salida, motivo, id_usuario) VALUES (?, ?, ?, ?)",
               (id_colaborador, fecha_salida, motivo, id_usuario))


def reactivar(db, id_salida, fecha_regreso, id_usuario):
    """Anota desde qué día vuelve a trabajar."""
    db.execute("UPDATE salidas_colaborador SET fecha_regreso = ?, reactivado_por = ?, reactivado_el = datetime('now', 'localtime') "
               "WHERE id_salida = ?", (fecha_regreso, id_usuario, id_salida))


def ultima_marcacion(db, id_colaborador):
    """Fecha de la última marcación vigente de la persona, o None."""
    return db.execute("SELECT MAX(fecha) FROM marcaciones_vigentes WHERE id_colaborador = ?", (id_colaborador,)).fetchone()[0]


def con_marcas_posteriores(db, id_departamento=None):
    """Personas que marcaron después de su salida (alertas)."""
    sql = ("SELECT c.id_colaborador, c.nombres, d.nombre AS departamento, s.fecha_salida, MAX(m.fecha) AS ultima, COUNT(DISTINCT m.fecha) AS dias "
           "FROM salidas_colaborador s JOIN colaboradores c ON c.id_colaborador = s.id_colaborador "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
           "JOIN marcaciones_vigentes m ON m.id_colaborador = s.id_colaborador AND m.fecha > s.fecha_salida WHERE s.fecha_regreso IS NULL")
    params = []
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    return db.execute(sql + " GROUP BY s.id_salida ORDER BY c.nombres", params).fetchall()
