"""CONTROLADOR · Iniciar y cerrar sesión (RF-05-1, RF-05-2)

Direcciones (URL): /login  y  /logout
Pantallas (HTML):  vistas/pantallas/auth/login.html
"""
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo, usuario_modelo

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """SE LLEGA DESDE: abrir el sistema sin sesión, o el botón «Ingresar» (POST)
    HACE:           busca el usuario y compara la contraseña con su hash
    MANDA A:        si es correcta, Inicio (panel.inicio); si no, vuelve a auth/login.html con error 401
    """
    error = False
    if request.method == "POST":
        db = get_db()
        nombre_usuario = request.form.get("usuario", "").strip()
        usuario = usuario_modelo.por_nombre_usuario(db, nombre_usuario)
        if usuario and usuario["estado_cuenta"] == "ACTIVA" and check_password_hash(
            usuario["contrasena_hash"], request.form.get("password", "")
        ):
            session.clear()
            session.update({
                "id_usuario": usuario["id_usuario"], "usuario": usuario["nombre_usuario"],
                "nombre": usuario["nombre"], "id_rol": usuario["id_rol"], "rol": usuario["rol"],
                "ultima_actividad": datetime.now().isoformat(), "bienvenida": True,
            })
            usuario_modelo.registrar_ingreso(db, usuario["id_usuario"])
            auditoria_modelo.registrar(db, usuario["id_usuario"], "INICIO_SESION")
            db.commit()
            siguiente = request.args.get("siguiente", "")
            return redirect(siguiente if siguiente.startswith("/") and not siguiente.startswith("//") else url_for("panel.inicio"))
        auditoria_modelo.registrar(db, None, "ACCESO_RECHAZADO", f"usuario: {nombre_usuario}")
        db.commit()
        if usuario and usuario["estado_cuenta"] != "ACTIVA":
            flash("La cuenta está desactivada. Consulta con el administrador.", "error")
        else:
            flash("Usuario o contraseña incorrectos. Inténtalo de nuevo.", "error")
        error = True
    return render_template("pantallas/auth/login.html", error=error), (401 if error else 200)


@bp.route("/logout")
def logout():
    """SE LLEGA DESDE: ícono de salir, arriba a la derecha
    HACE:           borra la sesión y lo anota en la trazabilidad
    MANDA A:        la pantalla de ingreso (auth.login)
    """
    if "id_usuario" in session:
        db = get_db()
        auditoria_modelo.registrar(db, session["id_usuario"], "CIERRE_SESION")
        db.commit()
    session.clear()
    flash("Sesión cerrada correctamente.", "exito")
    return redirect(url_for("auth.login"))
