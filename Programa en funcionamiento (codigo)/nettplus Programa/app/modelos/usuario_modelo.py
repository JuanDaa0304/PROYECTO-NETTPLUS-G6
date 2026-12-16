"""MODELO · Usuarios, roles y permisos (RF-05-4)."""


def por_nombre_usuario(db, nombre_usuario):
    """Busca la cuenta al iniciar sesión."""
    return db.execute(
        "SELECT u.*, r.nombre AS rol FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol WHERE u.nombre_usuario = ?",
        (nombre_usuario,),
    ).fetchone()


def obtener(db, id_usuario):
    """Una cuenta por su id."""
    return db.execute(
        "SELECT u.*, r.nombre AS rol, d.nombre AS departamento FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol "
        "LEFT JOIN departamentos d ON d.id_departamento = u.id_departamento WHERE u.id_usuario = ?",
        (id_usuario,),
    ).fetchone()


def listar(db, texto="", id_rol=None, estado=""):
    """Cuentas filtradas (pantalla Cuentas y roles)."""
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
    """Crea una cuenta."""
    cur = db.execute(
        "INSERT INTO usuarios (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento, debe_cambiar_clave) "
        "VALUES (?, ?, ?, ?, ?, ?)", (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento, debe_cambiar))
    return cur.lastrowid


def actualizar(db, id_usuario, nombre, id_rol, id_departamento, estado):
    """Guarda los cambios de una cuenta."""
    db.execute("UPDATE usuarios SET nombre = ?, id_rol = ?, id_departamento = ?, estado_cuenta = ? WHERE id_usuario = ?",
               (nombre, id_rol, id_departamento, estado, id_usuario))


def cambiar_clave(db, id_usuario, contrasena_hash, debe_cambiar=0):
    """Guarda la contraseña nueva (cifrada con hash)."""
    db.execute("UPDATE usuarios SET contrasena_hash = ?, debe_cambiar_clave = ? WHERE id_usuario = ?",
               (contrasena_hash, debe_cambiar, id_usuario))


def roles(db):
    """Todos los roles, con cuántos usuarios y permisos tienen."""
    return db.execute(
        "SELECT r.*, (SELECT COUNT(*) FROM usuarios u WHERE u.id_rol = r.id_rol) AS usuarios, "
        "(SELECT COUNT(*) FROM rol_permiso rp WHERE rp.id_rol = r.id_rol) AS permisos FROM roles r ORDER BY r.id_rol"
    ).fetchall()


def rol(db, id_rol):
    """Un rol por su id."""
    return db.execute("SELECT * FROM roles WHERE id_rol = ?", (id_rol,)).fetchone()


def permisos(db):
    """Catálogo de permisos."""
    return db.execute("SELECT * FROM permisos ORDER BY orden").fetchall()


def permisos_de_rol(db, id_rol):
    """Códigos de los permisos que tiene un rol."""
    return {f[0] for f in db.execute("SELECT codigo FROM rol_permiso WHERE id_rol = ?", (id_rol,))}


def guardar_permisos(db, id_rol, codigos):
    """Reemplaza los permisos de un rol."""
    db.execute("DELETE FROM rol_permiso WHERE id_rol = ?", (id_rol,))
    db.executemany("INSERT INTO rol_permiso (id_rol, codigo) VALUES (?, ?)", [(id_rol, c) for c in codigos])


def ultimos_accesos(db, id_usuario, limite=8):
    """Últimos accesos de un usuario (Mi perfil)."""
    return db.execute(
        "SELECT * FROM eventos_auditoria WHERE id_usuario = ? AND accion IN ('INICIO_SESION', 'CIERRE_SESION', 'CAMBIO_CLAVE') "
        "ORDER BY id_evento DESC LIMIT ?", (id_usuario, limite)).fetchall()


def de_la_sesion(db, id_usuario):
    """Cuenta del usuario que tiene la sesión abierta, con su rol."""
    return db.execute(
        "SELECT u.*, r.nombre AS rol, r.color AS color_rol FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol "
        "WHERE u.id_usuario = ?", (id_usuario,)).fetchone()


def registrar_ingreso(db, id_usuario):
    """Guarda la fecha del último acceso."""
    db.execute("UPDATE usuarios SET ultimo_acceso = datetime('now', 'localtime') WHERE id_usuario = ?", (id_usuario,))


def desactivar(db, nombre_usuario):
    """Desactiva una cuenta."""
    db.execute("UPDATE usuarios SET estado_cuenta = 'INACTIVA' WHERE nombre_usuario = ?", (nombre_usuario,))


def nombres(db):
    """Id y nombre de los usuarios (filtro de Trazabilidad)."""
    return db.execute("SELECT id_usuario, nombre FROM usuarios ORDER BY nombre").fetchall()


def contar_activas(db):
    """Cuentas activas."""
    return db.execute("SELECT COUNT(*) FROM usuarios WHERE estado_cuenta = 'ACTIVA'").fetchone()[0]


def contar_inactivas(db):
    """Cuentas desactivadas."""
    return db.execute("SELECT COUNT(*) FROM usuarios WHERE estado_cuenta <> 'ACTIVA'").fetchone()[0]


def contar_roles(db):
    """Cantidad de roles."""
    return db.execute("SELECT COUNT(*) FROM roles").fetchone()[0]


def contar_usuarios_del_rol(db, id_rol):
    """Cuántos usuarios tienen ese rol."""
    return db.execute("SELECT COUNT(*) FROM usuarios WHERE id_rol = ?", (id_rol,)).fetchone()[0]


def existe_otro_rol(db, nombre, id_rol):
    """¿Hay otro rol con ese nombre?"""
    return db.execute("SELECT 1 FROM roles WHERE nombre = ? AND id_rol <> ?", (nombre, id_rol or 0)).fetchone() is not None


def crear_rol(db, nombre, descripcion, color):
    """Crea un rol y devuelve su id."""
    db.execute("INSERT INTO roles (id_rol, nombre, descripcion, color) VALUES "
               "((SELECT COALESCE(MAX(id_rol), 0) + 1 FROM roles), ?, ?, ?)", (nombre, descripcion, color))
    return db.execute("SELECT id_rol FROM roles WHERE nombre = ?", (nombre,)).fetchone()[0]


def actualizar_rol(db, id_rol, nombre, descripcion, color):
    """Guarda nombre, descripción y color de un rol."""
    db.execute("UPDATE roles SET nombre = ?, descripcion = ?, color = ? WHERE id_rol = ?",
               (nombre, descripcion, color, id_rol))


def eliminar_rol(db, id_rol):
    """Elimina un rol y sus permisos."""
    db.execute("DELETE FROM rol_permiso WHERE id_rol = ?", (id_rol,))
    db.execute("DELETE FROM roles WHERE id_rol = ?", (id_rol,))
