"""CONTROLADOR · Cuentas, roles y permisos (módulo M5: RF-05-4)

Direcciones (URL): /cuentas/...
Pantallas (HTML):  vistas/pantallas/cuentas/ (usuarios, editar_usuario, roles, editar_rol)
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo, colaborador_modelo, usuario_modelo
from app.seguridad import login_requerido, tiene_permiso
from app.servicios import cuentas_servicio

bp = Blueprint("cuentas", __name__, url_prefix="/cuentas")

ADMIN_CUENTAS = ("administrar_usuarios", "administrar_roles")
ESENCIALES_SISTEMA = ("administrar_usuarios", "administrar_roles", "administrar_parametros")


# ---------------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------------

@bp.route("/")
@login_requerido(ADMIN_CUENTAS)
def usuarios():
    """SE LLEGA DESDE: menú «Cuentas y roles», o «Administrar» en el Inicio
    HACE:           lista las cuentas
    MANDA A:        cuentas/usuarios.html
    """
    db = get_db()
    if not tiene_permiso("administrar_usuarios"):
        return redirect(url_for("cuentas.roles"))
    q, id_rol, estado = request.args.get("q", "").strip(), request.args.get("rol", type=int), request.args.get("estado", "")
    lista = usuario_modelo.listar(db, q, id_rol, estado)
    return render_template("pantallas/cuentas/usuarios.html", usuarios=lista, roles=usuario_modelo.roles(db), q=q, rol=id_rol,
                           estado=estado, pestana="usuarios",
                           activos=sum(1 for u in lista if u["estado_cuenta"] == "ACTIVA"))


@bp.route("/nuevo", methods=["GET", "POST"])
@bp.route("/<int:id_usuario>", methods=["GET", "POST"])
@login_requerido("administrar_usuarios")
def editar(id_usuario=None):
    """SE LLEGA DESDE: botón «Nueva cuenta» o enlace «Editar»
    HACE:           GET muestra el formulario; POST valida y guarda la cuenta
    MANDA A:        cuentas/editar_usuario.html y, al guardar, la lista de usuarios
    """
    db = get_db()
    usuario = usuario_modelo.obtener(db, id_usuario) if id_usuario else None
    if id_usuario and usuario is None:
        abort(404)
    roles = usuario_modelo.roles(db)
    departamentos = colaborador_modelo.departamentos(db)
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
        if not usuario and usuario_modelo.por_nombre_usuario(db, nombre_usuario):
            errores.append(f"Ya existe una cuenta con el usuario «{nombre_usuario}».")
        if not usuario_modelo.rol(db, id_rol):
            errores.append("Elige un rol.")
        if usuario and usuario["id_usuario"] == session["id_usuario"] and estado != "ACTIVA":
            errores.append("No puedes desactivar tu propia cuenta.")
        # Quien no ve todos los departamentos necesita uno asignado
        sin_todos = "ver_todos_departamentos" not in usuario_modelo.permisos_de_rol(db, id_rol) if id_rol else False
        if sin_todos and not id_depto:
            errores.append("Ese rol solo ve un departamento: asígnale uno.")
        if errores:
            for e in errores:
                flash(e, "error")
            return render_template("pantallas/cuentas/editar_usuario.html", u=usuario, roles=roles, departamentos=departamentos,
                                   form=f, pestana="usuarios")
        if usuario:
            usuario_modelo.actualizar(db, usuario["id_usuario"], nombre, id_rol, id_depto, estado)
            auditoria_modelo.registrar(db, session["id_usuario"], "USUARIO_EDITADO",
                                     f"{usuario['nombre_usuario']}: rol {id_rol}, departamento {id_depto or '—'}, {estado.lower()}")
            db.commit()
            flash(f"Se guardaron los cambios de {nombre}.", "exito")
            return redirect(url_for("cuentas.usuarios"))
        clave = f.get("clave", "").strip() or cuentas_servicio.clave_temporal()
        error_clave = cuentas_servicio.validar_clave(clave)
        if error_clave:
            flash(error_clave, "error")
            return render_template("pantallas/cuentas/editar_usuario.html", u=None, roles=roles, departamentos=departamentos,
                                   form=f, pestana="usuarios")
        usuario_modelo.crear(db, nombre_usuario, nombre, generate_password_hash(clave), id_rol, id_depto, 1)
        if estado != "ACTIVA":
            usuario_modelo.desactivar(db, nombre_usuario)
        auditoria_modelo.registrar(db, session["id_usuario"], "USUARIO_CREADO", f"{nombre_usuario} ({nombre}), rol {id_rol}")
        db.commit()
        flash(f"Cuenta creada. Usuario: {nombre_usuario} · contraseña temporal: {clave} "
              "(se pedirá cambiarla en el primer ingreso).", "exito")
        return redirect(url_for("cuentas.usuarios"))
    return render_template("pantallas/cuentas/editar_usuario.html", u=usuario, roles=roles, departamentos=departamentos,
                           form={}, pestana="usuarios")


@bp.route("/<int:id_usuario>/restablecer", methods=["POST"])
@login_requerido("administrar_usuarios")
def restablecer_clave(id_usuario):
    """SE LLEGA DESDE: botón de restablecer contraseña, dentro de una cuenta
    HACE:           genera una contraseña temporal
    MANDA A:        vuelve a la cuenta
    """
    db = get_db()
    usuario = usuario_modelo.obtener(db, id_usuario)
    if usuario is None:
        abort(404)
    clave = cuentas_servicio.clave_temporal()
    usuario_modelo.cambiar_clave(db, id_usuario, generate_password_hash(clave), 1)
    auditoria_modelo.registrar(db, session["id_usuario"], "CLAVE_RESTABLECIDA", usuario["nombre_usuario"])
    db.commit()
    flash(f"Nueva contraseña temporal de {usuario['nombre_usuario']}: {clave}", "exito")
    return redirect(url_for("cuentas.editar", id_usuario=id_usuario))


# ---------------------------------------------------------------------------
# Roles y permisos
# ---------------------------------------------------------------------------

@bp.route("/roles")
@login_requerido(ADMIN_CUENTAS)
def roles():
    """SE LLEGA DESDE: pestaña «Roles y permisos»
    HACE:           arma la matriz de roles y permisos
    MANDA A:        cuentas/roles.html
    """
    db = get_db()
    permisos = usuario_modelo.permisos(db)
    lista = usuario_modelo.roles(db)
    matriz = {r["id_rol"]: usuario_modelo.permisos_de_rol(db, r["id_rol"]) for r in lista}
    return render_template("pantallas/cuentas/roles.html", roles=lista, permisos=permisos, matriz=matriz, pestana="roles")


@bp.route("/roles/nuevo", methods=["GET", "POST"])
@bp.route("/roles/<int:id_rol>", methods=["GET", "POST"])
@login_requerido("administrar_roles")
def editar_rol(id_rol=None):
    """SE LLEGA DESDE: botón «Nuevo rol» o «Editar permisos»
    HACE:           GET muestra los interruptores; POST guarda los permisos del rol
    MANDA A:        cuentas/editar_rol.html y, al guardar, la lista de roles
    """
    db = get_db()
    rol = usuario_modelo.rol(db, id_rol) if id_rol else None
    if id_rol and rol is None:
        abort(404)
    permisos = usuario_modelo.permisos(db)
    actuales = usuario_modelo.permisos_de_rol(db, id_rol) if rol else set()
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
            return render_template("pantallas/cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=elegidos, pestana="roles")
        repetido = usuario_modelo.existe_otro_rol(db, nombre, id_rol)
        if repetido:
            flash("Ya existe un rol con ese nombre.", "error")
            return render_template("pantallas/cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=elegidos, pestana="roles")
        if rol:
            usuario_modelo.actualizar_rol(db, id_rol, nombre, descripcion, color)
        else:
            id_rol = usuario_modelo.crear_rol(db, nombre, descripcion, color)
        usuario_modelo.guardar_permisos(db, id_rol, sorted(elegidos))
        quitados, agregados = actuales - elegidos, elegidos - actuales
        auditoria_modelo.registrar(db, session["id_usuario"], "ROL_EDITADO" if rol else "ROL_CREADO",
                                 f"{nombre}: +{', '.join(sorted(agregados)) or '—'} / -{', '.join(sorted(quitados)) or '—'}")
        db.commit()
        flash(f"Se guardó el rol «{nombre}» con {len(elegidos)} permisos. Los usuarios con ese rol ven el cambio al instante.", "exito")
        return redirect(url_for("cuentas.roles"))
    return render_template("pantallas/cuentas/editar_rol.html", rol=rol, permisos=permisos, actuales=actuales, pestana="roles")


@bp.route("/roles/<int:id_rol>/eliminar", methods=["POST"])
@login_requerido("administrar_roles")
def eliminar_rol(id_rol):
    """SE LLEGA DESDE: botón de eliminar, dentro de un rol
    HACE:           lo borra si no es de sistema ni tiene usuarios
    MANDA A:        vuelve a la lista de roles
    """
    db = get_db()
    rol = usuario_modelo.rol(db, id_rol)
    if rol is None:
        abort(404)
    en_uso = usuario_modelo.contar_usuarios_del_rol(db, id_rol)
    if rol["es_sistema"] or en_uso:
        flash("No se puede eliminar: es el rol de sistema o tiene usuarios asignados.", "error")
        return redirect(url_for("cuentas.roles"))
    usuario_modelo.eliminar_rol(db, id_rol)
    auditoria_modelo.registrar(db, session["id_usuario"], "ROL_ELIMINADO", rol["nombre"])
    db.commit()
    flash(f"Se eliminó el rol «{rol['nombre']}».", "exito")
    return redirect(url_for("cuentas.roles"))
