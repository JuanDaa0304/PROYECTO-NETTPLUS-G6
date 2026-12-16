"""M5 Cuentas y roles (RF-05-4): usuarios, roles y permisos de cada rol.

Aquí se decide qué puede hacer cada rol (tabla rol_permiso) y a qué departamento está limitado
un usuario que no ve todos los departamentos (p. ej. el Jefe de área, RF-02-3).
"""
import secrets

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from app.db import get_db
from app.repositories import auditoria_repo, colaborador_repo, usuario_repo
from app.seguridad import login_requerido, tiene_permiso

bp = Blueprint("cuentas", __name__, url_prefix="/cuentas")

ADMIN_CUENTAS = ("administrar_usuarios", "administrar_roles")
ESENCIALES_SISTEMA = ("administrar_usuarios", "administrar_roles", "administrar_parametros")


def _clave_temporal():
    return "Np-" + secrets.token_urlsafe(6)


def _validar_clave(clave):
    if len(clave) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if clave.isalpha() or clave.isdigit():
        return "La contraseña debe combinar letras y números."
    return None


# ---------------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------------

@bp.route("/")
@login_requerido(ADMIN_CUENTAS)
def usuarios():
    db = get_db()
    if not tiene_permiso("administrar_usuarios"):
        return redirect(url_for("cuentas.roles"))
    q, id_rol, estado = request.args.get("q", "").strip(), request.args.get("rol", type=int), request.args.get("estado", "")
    lista = usuario_repo.listar(db, q, id_rol, estado)
    return render_template("cuentas/usuarios.html", usuarios=lista, roles=usuario_repo.roles(db), q=q, rol=id_rol,
                           estado=estado, pestana="usuarios",
                           activos=sum(1 for u in lista if u["estado_cuenta"] == "ACTIVA"))


@bp.route("/nuevo", methods=["GET", "POST"])
@bp.route("/<int:id_usuario>", methods=["GET", "POST"])
@login_requerido("administrar_usuarios")
def editar(id_usuario=None):
    db = get_db()
    usuario = usuario_repo.obtener(db, id_usuario) if id_usuario else None
    if id_usuario and usuario is None:
        abort(404)
    roles = usuario_repo.roles(db)
    departamentos = colaborador_repo.departamentos(db)
    if request.method == "POST":
        f = request.form
        nombre = f.get("nombre", "").strip()
        nombre_usuario = f.get("nombre_usuario", "").strip().lower()
        id_rol = f.get("id_rol", type=int)
        id_depto = f.get("id_departamento", type=int) or None
        estado = "ACTIVA" if f.get("activa") else "INACTIVA"
        errores = []
        if not nombre:
            errores.append("Escribe el nombre de la persona.")
        if not usuario and (not nombre_usuario or not nombre_usuario.replace(".", "").replace("_", "").isalnum()):
            errores.append("El usuario solo puede tener letras, números, punto o guion bajo.")
        if not usuario and usuario_repo.por_nombre_usuario(db, nombre_usuario):
            errores.append(f"Ya existe una cuenta con el usuario «{nombre_usuario}».")
        if not usuario_repo.rol(db, id_rol):
            errores.append("Elige un rol.")
        if usuario and usuario["id_usuario"] == session["id_usuario"] and estado != "ACTIVA":
            errores.append("No puedes desactivar tu propia cuenta.")
        # Quien no ve todos los departamentos necesita uno asignado
        sin_todos = "ver_todos_departamentos" not in usuario_repo.permisos_de_rol(db, id_rol) if id_rol else False
        if sin_todos and not id_depto:
            errores.append("Ese rol solo ve un departamento: asígnale uno.")
        if errores:
            for e in errores:
                flash(e, "error")
            return render_template("cuentas/editar_usuario.html", u=usuario, roles=roles, departamentos=departamentos,
                                   form=f, pestana="usuarios")
        if usuario:
            usuario_repo.actualizar(db, usuario["id_usuario"], nombre, id_rol, id_depto, estado)
            auditoria_repo.registrar(db, session["id_usuario"], "USUARIO_EDITADO",
                                     f"{usuario['nombre_usuario']}: rol {id_rol}, departamento {id_depto or '—'}, {estado.lower()}")
            db.commit()
            flash(f"Se guardaron los cambios de {nombre}.", "exito")
            return redirect(url_for("cuentas.usuarios"))
        clave = f.get("clave", "").strip() or _clave_temporal()
        error_clave = _validar_clave(clave)
        if error_clave:
            flash(error_clave, "error")
            return render_template("cuentas/editar_usuario.html", u=None, roles=roles, departamentos=departamentos,
                                   form=f, pestana="usuarios")
        usuario_repo.crear(db, nombre_usuario, nombre, generate_password_hash(clave), id_rol, id_depto, 1)
        if estado != "ACTIVA":
            db.execute("UPDATE usuarios SET estado_cuenta = 'INACTIVA' WHERE nombre_usuario = ?", (nombre_usuario,))
        auditoria_repo.registrar(db, session["id_usuario"], "USUARIO_CREADO", f"{nombre_usuario} ({nombre}), rol {id_rol}")
        db.commit()
        flash(f"Cuenta creada. Usuario: {nombre_usuario} · contraseña temporal: {clave} "
              "(se pedirá cambiarla en el primer ingreso).", "exito")
        return redirect(url_for("cuentas.usuarios"))
    return render_template("cuentas/editar_usuario.html", u=usuario, roles=roles, departamentos=departamentos,
                           form={}, pestana="usuarios")


@bp.route("/<int:id_usuario>/restablecer", methods=["POST"])
@login_requerido("administrar_usuarios")
def restablecer_clave(id_usuario):
    db = get_db()
    usuario = usuario_repo.obtener(db, id_usuario)
    if usuario is None:
        abort(404)
    clave = _clave_temporal()
    usuario_repo.cambiar_clave(db, id_usuario, generate_password_hash(clave), 1)
    auditoria_repo.registrar(db, session["id_usuario"], "CLAVE_RESTABLECIDA", usuario["nombre_usuario"])
    db.commit()
    flash(f"Nueva contraseña temporal de {usuario['nombre_usuario']}: {clave}", "exito")
    return redirect(url_for("cuentas.editar", id_usuario=id_usuario))


# ---------------------------------------------------------------------------
# Roles y permisos
# ---------------------------------------------------------------------------

@bp.route("/roles")
@login_requerido(ADMIN_CUENTAS)
def roles():
    db = get_db()
    permisos = usuario_repo.permisos(db)
    lista = usuario_repo.roles(db)
    matriz = {r["id_rol"]: usuario_repo.permisos_de_rol(db, r["id_rol"]) for r in lista}
    return render_template("cuentas/roles.html", roles=lista, permisos=permisos, matriz=matriz, pestana="roles")


@bp.route("/roles/nuevo", methods=["GET", "POST"])
@bp.route("/roles/<int:id_rol>", methods=["GET", "POST"])
@login_requerido("administrar_roles")
def editar_rol(id_rol=None):
    db = get_db()
    rol = usuario_repo.rol(db, id_rol) if id_rol else None
    if id_rol and rol is None:
        abort(404)
    permisos = usuario_repo.permisos(db)
    actuales = usuario_repo.permisos_de_rol(db, id_rol) if rol else set()
    if request.method == "POST":
        f = request.form
        nombre = f.get("nombre", "").strip()
        descripcion = f.get("descripcion", "").strip()
        color = f.get("color", "#73B542").strip()[:7]
        elegidos = {c for c in f.getlist("permisos") if c in {p["codigo"] for p in permisos}}
        if rol and rol["es_sistema"]:
            elegidos |= set(ESENCIALES_SISTEMA)  # el Administrador nunca pierde la administración
        if not nombre:
            flash("Escribe el nombre del rol.", "error")
            return render_template("cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=elegidos, pestana="roles")
        repetido = db.execute("SELECT 1 FROM roles WHERE nombre = ? AND id_rol <> ?", (nombre, id_rol or 0)).fetchone()
        if repetido:
            flash("Ya existe un rol con ese nombre.", "error")
            return render_template("cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=elegidos, pestana="roles")
        if rol:
            db.execute("UPDATE roles SET nombre = ?, descripcion = ?, color = ? WHERE id_rol = ?",
                       (nombre, descripcion, color, id_rol))
        else:
            id_rol = db.execute("INSERT INTO roles (id_rol, nombre, descripcion, color) VALUES "
                                "((SELECT COALESCE(MAX(id_rol), 0) + 1 FROM roles), ?, ?, ?)",
                                (nombre, descripcion, color)).lastrowid
            id_rol = db.execute("SELECT id_rol FROM roles WHERE nombre = ?", (nombre,)).fetchone()[0]
        usuario_repo.guardar_permisos(db, id_rol, sorted(elegidos))
        quitados, agregados = actuales - elegidos, elegidos - actuales
        auditoria_repo.registrar(db, session["id_usuario"], "ROL_EDITADO" if rol else "ROL_CREADO",
                                 f"{nombre}: +{', '.join(sorted(agregados)) or '—'} / -{', '.join(sorted(quitados)) or '—'}")
        db.commit()
        flash(f"Se guardó el rol «{nombre}» con {len(elegidos)} permisos. Los usuarios con ese rol ven el cambio al instante.", "exito")
        return redirect(url_for("cuentas.roles"))
    return render_template("cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=actuales, pestana="roles")


@bp.route("/roles/<int:id_rol>/eliminar", methods=["POST"])
@login_requerido("administrar_roles")
def eliminar_rol(id_rol):
    db = get_db()
    rol = usuario_repo.rol(db, id_rol)
    if rol is None:
        abort(404)
    en_uso = db.execute("SELECT COUNT(*) FROM usuarios WHERE id_rol = ?", (id_rol,)).fetchone()[0]
    if rol["es_sistema"] or en_uso:
        flash("No se puede eliminar: es el rol de sistema o tiene usuarios asignados.", "error")
        return redirect(url_for("cuentas.roles"))
    db.execute("DELETE FROM rol_permiso WHERE id_rol = ?", (id_rol,))
    db.execute("DELETE FROM roles WHERE id_rol = ?", (id_rol,))
    auditoria_repo.registrar(db, session["id_usuario"], "ROL_ELIMINADO", rol["nombre"])
    db.commit()
    flash(f"Se eliminó el rol «{rol['nombre']}».", "exito")
    return redirect(url_for("cuentas.roles"))
