"""Acceso a datos de usuarios, roles y permisos (RF-05-4)."""


def por_nombre_usuario(db, nombre_usuario):
    return db.execute(
        "SELECT u.*, r.nombre AS rol FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol WHERE u.nombre_usuario = ?",
        (nombre_usuario,),
    ).fetchone()


def obtener(db, id_usuario):
    return db.execute(
        "SELECT u.*, r.nombre AS rol, d.nombre AS departamento FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol "
        "LEFT JOIN departamentos d ON d.id_departamento = u.id_departamento WHERE u.id_usuario = ?",
        (id_usuario,),
    ).fetchone()


def listar(db, texto="", id_rol=None, estado=""):
    sql = ("SELECT u.*, r.nombre AS rol, r.color AS color_rol, d.nombre AS departamento FROM usuarios u "
           "JOIN roles r ON r.id_rol = u.id_rol LEFT JOIN departamentos d ON d.id_departamento = u.id_departamento WHERE 1 = 1")
    params = []
    if texto:
        sql += " AND (u.nombre_usuario LIKE ? OR u.nombre LIKE ?)"; params += [f"%{texto}%", f"%{texto}%"]
    if id_rol:
        sql += " AND u.id_rol = ?"; params.append(id_rol)
    if estado:
        sql += " AND u.estado_cuenta = ?"; params.append(estado)
    return db.execute(sql + " ORDER BY u.estado_cuenta, u.nombre", params).fetchall()


def crear(db, nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento, debe_cambiar=1):
    cur = db.execute(
        "INSERT INTO usuarios (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento, debe_cambiar_clave) "
        "VALUES (?, ?, ?, ?, ?, ?)", (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento, debe_cambiar))
    return cur.lastrowid


def actualizar(db, id_usuario, nombre, id_rol, id_departamento, estado):
    db.execute("UPDATE usuarios SET nombre = ?, id_rol = ?, id_departamento = ?, estado_cuenta = ? WHERE id_usuario = ?",
               (nombre, id_rol, id_departamento, estado, id_usuario))


def cambiar_clave(db, id_usuario, contrasena_hash, debe_cambiar=0):
    db.execute("UPDATE usuarios SET contrasena_hash = ?, debe_cambiar_clave = ? WHERE id_usuario = ?",
               (contrasena_hash, debe_cambiar, id_usuario))


def roles(db):
    return db.execute(
        "SELECT r.*, (SELECT COUNT(*) FROM usuarios u WHERE u.id_rol = r.id_rol) AS usuarios, "
        "(SELECT COUNT(*) FROM rol_permiso rp WHERE rp.id_rol = r.id_rol) AS permisos FROM roles r ORDER BY r.id_rol"
    ).fetchall()


def rol(db, id_rol):
    return db.execute("SELECT * FROM roles WHERE id_rol = ?", (id_rol,)).fetchone()


def permisos(db):
    return db.execute("SELECT * FROM permisos ORDER BY orden").fetchall()


def permisos_de_rol(db, id_rol):
    return {f[0] for f in db.execute("SELECT codigo FROM rol_permiso WHERE id_rol = ?", (id_rol,))}


def guardar_permisos(db, id_rol, codigos):
    db.execute("DELETE FROM rol_permiso WHERE id_rol = ?", (id_rol,))
    db.executemany("INSERT INTO rol_permiso (id_rol, codigo) VALUES (?, ?)", [(id_rol, c) for c in codigos])


def ultimos_accesos(db, id_usuario, limite=8):
    return db.execute(
        "SELECT * FROM eventos_auditoria WHERE id_usuario = ? AND accion IN ('INICIO_SESION', 'CIERRE_SESION', 'CAMBIO_CLAVE') "
        "ORDER BY id_evento DESC LIMIT ?", (id_usuario, limite)).fetchall()
