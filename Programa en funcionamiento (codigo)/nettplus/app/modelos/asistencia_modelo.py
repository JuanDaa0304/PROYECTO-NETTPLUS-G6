"""MODELO · Marcaciones.

Sprint 4 · SCRUM-42: las consultas leen la vista `marcaciones_vigentes` (ver base_datos.py), que ya
aplica las correcciones manuales. La tabla `registros_asistencia` solo se usa para insertar lo que
llega de Z-BioTime y para detectar duplicados al importar.
"""


def existe(db, id_colaborador, fecha, hora):
    """True si ya hay una marcación a esa hora: importada (aunque después se haya corregido o anulado)
    o vigente (por ejemplo, una agregada a mano). Así, volver a importar un archivo no revive una
    marcación anulada ni duplica una corregida."""
    consulta = ("SELECT 1 FROM registros_asistencia WHERE id_colaborador = ? AND fecha = ? AND hora_marcacion = ? "
                "UNION ALL "
                "SELECT 1 FROM marcaciones_vigentes WHERE id_colaborador = ? AND fecha = ? AND hora_marcacion = ? "
                "LIMIT 1")
    return db.execute(consulta, (id_colaborador, fecha, hora) * 2).fetchone() is not None


def insertar_lote(db, id_importacion, registros):
    """Guarda las marcaciones de un Excel."""
    db.executemany(
        "INSERT INTO registros_asistencia (id_colaborador, fecha, hora_marcacion, tipo_marcacion, forma_marcacion, fuente, id_importacion) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(r["id"], r["fecha"], r["hora"], r["tipo"], r["forma"], r["fuente"], id_importacion) for r in registros],
    )


def tipos_del_dia(db, id_colaborador, fecha):
    """Entradas y salidas de una persona en un día, en orden."""
    filas = db.execute(
        "SELECT tipo_marcacion FROM marcaciones_vigentes WHERE id_colaborador = ? AND fecha = ? ORDER BY hora_marcacion",
        (id_colaborador, fecha),
    ).fetchall()
    return [f[0] for f in filas]


def _filtros(desde, hasta, id_departamento, texto):
    """Arma las condiciones WHERE de la consulta."""
    sql, params = "", []
    if desde:
        sql += " AND r.fecha >= ?"; params.append(desde)
    if hasta:
        sql += " AND r.fecha <= ?"; params.append(hasta)
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    if texto:
        sql += " AND (c.id_colaborador = ? OR c.nombres LIKE ?)"; params += [texto, f"%{texto}%"]
    return sql, params


def historial(db, desde=None, hasta=None, id_departamento=None, texto="", limite=25, desplazamiento=0):
    """Marcaciones filtradas y cuántas son en total (pantalla Marcaciones)."""
    filtro, params = _filtros(desde, hasta, id_departamento, texto)
    base = ("FROM marcaciones_vigentes r JOIN colaboradores c ON c.id_colaborador = r.id_colaborador "
            "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE 1 = 1" + filtro)
    total = db.execute("SELECT COUNT(*) " + base, params).fetchone()[0]
    filas = db.execute(
        "SELECT r.*, c.nombres, d.nombre AS departamento " + base +
        " ORDER BY r.fecha DESC, c.nombres, r.hora_marcacion LIMIT ? OFFSET ?",
        params + [limite, desplazamiento],
    ).fetchall()
    return filas, total


def marcaciones_del_dia(db, fecha, id_departamento=None):
    """Primera entrada y última salida de cada persona en una fecha (parte diario)."""
    sql = ("SELECT c.id_colaborador, c.nombres, d.nombre AS departamento, "
           "  MIN(CASE WHEN r.tipo_marcacion = 'Entrada' THEN r.hora_marcacion END) AS primera_entrada, "
           "  MAX(CASE WHEN r.tipo_marcacion = 'Salida' THEN r.hora_marcacion END) AS ultima_salida, "
           "  COUNT(r.id_registro) AS marcaciones "
           "FROM colaboradores c LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
           "LEFT JOIN marcaciones_vigentes r ON r.id_colaborador = c.id_colaborador AND r.fecha = ? "
           "WHERE c.estado_laboral = 'ACTIVO'")
    params = [fecha]
    if id_departamento:
        sql += " AND c.id_departamento = ?"
        params.append(id_departamento)
    sql += " GROUP BY c.id_colaborador ORDER BY d.nombre, c.nombres"
    return db.execute(sql, params).fetchall()


def ultima_fecha(db):
    """Última fecha con marcaciones."""
    return db.execute("SELECT MAX(fecha) FROM marcaciones_vigentes").fetchone()[0]


def contar(db):
    """Total de marcaciones."""
    return db.execute("SELECT COUNT(*) FROM marcaciones_vigentes").fetchone()[0]


def por_dia(db, dias=10):
    """Marcaciones por día (gráfico de barras del Inicio)."""
    return db.execute(
        "SELECT fecha, COUNT(*) AS total, COUNT(DISTINCT id_colaborador) AS personas FROM marcaciones_vigentes "
        "GROUP BY fecha ORDER BY fecha DESC LIMIT ?",
        (dias,),
    ).fetchall()[::-1]


def fechas_con_datos(db, desde, hasta):
    """Fechas del rango que tienen marcaciones."""
    return {f[0] for f in db.execute("SELECT DISTINCT fecha FROM marcaciones_vigentes WHERE fecha BETWEEN ? AND ?",
                                     (desde, hasta))}


def marcas_por_dia(db, ids, desde, hasta):
    """Entrada, salida y cantidad por colaborador y día (estadísticas)."""
    marcas_ids = ",".join("?" * len(ids))
    return db.execute(
        "SELECT id_colaborador, fecha, "
        " MIN(CASE WHEN tipo_marcacion = 'Entrada' THEN hora_marcacion END) AS entrada, "
        " MAX(CASE WHEN tipo_marcacion = 'Salida' THEN hora_marcacion END) AS salida, "
        " COUNT(*) AS total, GROUP_CONCAT(tipo_marcacion, '|') AS tipos "
        f"FROM marcaciones_vigentes WHERE fecha BETWEEN ? AND ? AND id_colaborador IN ({marcas_ids}) "
        "GROUP BY id_colaborador, fecha", [desde, hasta] + list(ids)).fetchall()
