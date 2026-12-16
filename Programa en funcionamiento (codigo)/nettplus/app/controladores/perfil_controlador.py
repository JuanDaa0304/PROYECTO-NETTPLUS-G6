"""CONTROLADOR · Mi perfil

Direcciones (URL): /perfil/...
Pantallas (HTML):  vistas/pantallas/perfil/ver.html
"""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo, usuario_modelo
from app.seguridad import login_requerido, permisos_actuales, usuario_actual
from app.servicios import cuentas_servicio

bp = Blueprint("perfil", __name__, url_prefix="/perfil")


@bp.route("/")
@login_requerido()
def ver():
    """SE LLEGA DESDE: el nombre del usuario, arriba a la derecha
    HACE:           busca sus datos, permisos y últimos accesos
    MANDA A:        perfil/ver.html
    """
    db = get_db()
    u = usuario_actual()
    nombres = {p["codigo"]: p for p in usuario_modelo.permisos(db)}
    mis_permisos = [nombres[c] for c in sorted(permisos_actuales(), key=lambda c: nombres[c]["orden"]) if c in nombres]
    return render_template("pantallas/perfil/ver.html", u=usuario_modelo.obtener(db, u["id_usuario"]), permisos=mis_permisos,
                           accesos=usuario_modelo.ultimos_accesos(db, u["id_usuario"]))


@bp.route("/clave", methods=["POST"])
@login_requerido()
def cambiar_clave():
    """SE LLEGA DESDE: formulario de cambiar contraseña del perfil
    HACE:           valida y guarda la contraseña nueva
    MANDA A:        vuelve al perfil (o al Inicio si era temporal)
    """
    db = get_db()
    u = usuario_actual()
    actual, nueva, repetir = (request.form.get(k, "") for k in ("actual", "nueva", "repetir"))
    if not check_password_hash(u["contrasena_hash"], actual):
        flash("La contraseña actual no es correcta.", "error")
    elif nueva != repetir:
        flash("La contraseña nueva y su confirmación no coinciden.", "error")
    elif nueva == actual:
        flash("La contraseña nueva debe ser distinta de la actual.", "error")
    elif cuentas_servicio.validar_clave(nueva):
        flash(cuentas_servicio.validar_clave(nueva), "error")
    else:
        usuario_modelo.cambiar_clave(db, u["id_usuario"], generate_password_hash(nueva), 0)
        auditoria_modelo.registrar(db, u["id_usuario"], "CAMBIO_CLAVE")
        db.commit()
        flash("Tu contraseña se cambió correctamente.", "exito")
        return redirect(url_for("panel.inicio") if u["debe_cambiar_clave"] else url_for("perfil.ver"))
    return redirect(url_for("perfil.ver"))
