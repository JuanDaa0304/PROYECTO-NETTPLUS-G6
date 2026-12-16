"""Perfil del usuario: cambiar la propia contraseña y ver los últimos accesos."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db
from app.repositories import auditoria_repo, usuario_repo
from app.routes.cuentas import _validar_clave
from app.seguridad import login_requerido, permisos_actuales, usuario_actual

bp = Blueprint("perfil", __name__, url_prefix="/perfil")


@bp.route("/")
@login_requerido()
def ver():
    db = get_db()
    u = usuario_actual()
    nombres = {p["codigo"]: p for p in usuario_repo.permisos(db)}
    mis_permisos = [nombres[c] for c in sorted(permisos_actuales(), key=lambda c: nombres[c]["orden"]) if c in nombres]
    return render_template("perfil/ver.html", u=usuario_repo.obtener(db, u["id_usuario"]), permisos=mis_permisos,
                           accesos=usuario_repo.ultimos_accesos(db, u["id_usuario"]))


@bp.route("/clave", methods=["POST"])
@login_requerido()
def cambiar_clave():
    db = get_db()
    u = usuario_actual()
    actual, nueva, repetir = (request.form.get(k, "") for k in ("actual", "nueva", "repetir"))
    if not check_password_hash(u["contrasena_hash"], actual):
        flash("La contraseña actual no es correcta.", "error")
    elif nueva != repetir:
        flash("La contraseña nueva y su confirmación no coinciden.", "error")
    elif nueva == actual:
        flash("La contraseña nueva debe ser distinta de la actual.", "error")
    elif _validar_clave(nueva):
        flash(_validar_clave(nueva), "error")
    else:
        usuario_repo.cambiar_clave(db, u["id_usuario"], generate_password_hash(nueva), 0)
        auditoria_repo.registrar(db, u["id_usuario"], "CAMBIO_CLAVE")
        db.commit()
        flash("Tu contraseña se cambió correctamente.", "exito")
        return redirect(url_for("panel.inicio") if u["debe_cambiar_clave"] else url_for("perfil.ver"))
    return redirect(url_for("perfil.ver"))
