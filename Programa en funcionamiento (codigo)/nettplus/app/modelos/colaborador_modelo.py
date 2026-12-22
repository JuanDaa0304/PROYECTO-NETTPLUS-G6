"""MODELO · Colaboradores y departamentos."""


def guardar_departamento(db, id_departamento, nombre):
    """Crea el departamento o actualiza su nombre."""
    db.execute(
        "INSERT INTO departamentos (id_departamento, nombre) VALUES (?, ?) "
        "ON CONFLICT(id_departamento) DO UPDATE SET nombre = excluded.nombre",
        (id_departamento, nombre),
    )


def guardar(db, id_colaborador, nombres, id_departamento, id_cargo):
    """RF-02-1: crea el colaborador o actualiza sus datos."""
    db.execute(
        "INSERT INTO colaboradores (id_colaborador, nombres, id_departamento, id_cargo) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(id_colaborador) DO UPDATE SET nombres = excluded.nombres, "
        "id_departamento = COALESCE(excluded.id_departamento, colaboradores.id_departamento), "
        "id_cargo = COALESCE(excluded.id_cargo, colaboradores.id_cargo)",
        (id_colaborador, nombres, id_departamento, id_cargo),
    )


def departamentos(db):
    """Todos los departamentos."""
    return db.execute("SELECT * FROM departamentos ORDER BY nombre").fetchall()


def listar(db, texto="", id_departamento=None):
    """Colaboradores filtrados (pantalla Personal)."""
    sql = ("SELECT c.*, d.nombre AS departamento, "
           "  (SELECT COUNT(*) FROM marcaciones_vigentes r WHERE r.id_colaborador = c.id_colaborador) AS marcaciones, "
           "  (SELECT MAX(fecha) FROM marcaciones_vigentes r WHERE r.id_colaborador = c.id_colaborador) AS ultima_fecha "
           "FROM colaboradores c LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE 1 = 1")
    params = []
    if texto:
        sql += " AND (c.id_colaborador = ? OR c.nombres LIKE ?)"
        params += [texto, f"%{texto}%"]
    if id_departamento:
        sql += " AND c.id_departamento = ?"
        params.append(id_departamento)
    sql += " ORDER BY c.nombres"
    return db.execute(sql, params).fetchall()


def obtener(db, id_colaborador):
    """Un colaborador por su código."""
    return db.execute(
        "SELECT c.*, d.nombre AS departamento FROM colaboradores c "
        "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE c.id_colaborador = ?",
        (id_colaborador,),
    ).fetchone()


def contar(db):
    """Cuántos colaboradores activos hay."""
    return db.execute("SELECT COUNT(*) FROM colaboradores WHERE estado_laboral = 'ACTIVO'").fetchone()[0]


def buscar_rapido(db, q, id_departamento=None):
    """Los 8 primeros que coinciden (búsqueda Ctrl + K)."""
    sql = ("SELECT c.id_colaborador, c.nombres, d.nombre AS departamento FROM colaboradores c "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
           "WHERE (c.id_colaborador = ? OR c.nombres LIKE ?)")
    params = [q, f"%{q}%"]
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    return db.execute(sql + " ORDER BY c.nombres LIMIT 8", params).fetchall()


def activos(db, id_departamento=None, id_colaborador=None):
    """Colaboradores activos que se van a evaluar (estadísticas). `id_colaborador`: un código o una lista."""
    sql = ("SELECT c.id_colaborador, c.nombres, c.id_departamento, d.nombre AS departamento FROM colaboradores c "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE c.estado_laboral = 'ACTIVO'")
    params = []
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    if id_colaborador:
        codigos = [id_colaborador] if isinstance(id_colaborador, str) else list(id_colaborador)
        sql += f" AND c.id_colaborador IN ({','.join('?' * len(codigos))})"; params += codigos
    return db.execute(sql + " ORDER BY c.nombres", params).fetchall()


def id_departamento_por_nombre(db, nombre):
    """Id de un departamento según su nombre, o None."""
    fila = db.execute("SELECT id_departamento FROM departamentos WHERE nombre = ?", (nombre,)).fetchone()
    return fila[0] if fila else None


def siguiente_id_departamento(db):
    """Id libre para un departamento nuevo."""
    return db.execute("SELECT COALESCE(MAX(id_departamento), 0) + 1 FROM departamentos").fetchone()[0]
