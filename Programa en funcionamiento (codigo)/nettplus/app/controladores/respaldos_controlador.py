"""CONTROLADOR · Respaldos de la base de datos (RNF-05, RNF-06)

Direcciones (URL): /respaldos/...
Pantallas (HTML):  vistas/pantallas/respaldos/lista.html
"""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, send_from_directory, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo
from app.seguridad import login_requerido
from app.servicios import respaldos_servicio

bp = Blueprint("respaldos", __name__, url_prefix="/respaldos")


@bp.route("/")
@login_requerido("administrar_respaldos")
def lista():
    """SE LLEGA DESDE: menú «Respaldos»
    HACE:           lista las copias guardadas
    MANDA A:        respaldos/lista.html
    """
    return render_template("pantallas/respaldos/lista.html", copias=respaldos_servicio.listar(current_app), conservar=respaldos_servicio.CONSERVAR)


@bp.route("/crear", methods=["POST"])
@login_requerido("administrar_respaldos")
def crear():
    """SE LLEGA DESDE: botón «Crear respaldo ahora»
    HACE:           crea y verifica una copia
    MANDA A:        vuelve a Respaldos
    """
    db = get_db()
    nombre = respaldos_servicio.crear(current_app)
    auditoria_modelo.registrar(db, session["id_usuario"], "RESPALDO_CREADO", nombre)
    db.commit()
    flash("Respaldo creado y verificado.", "exito")
    return redirect(url_for("respaldos.lista"))


@bp.route("/<nombre>")
@login_requerido("administrar_respaldos")
def descargar(nombre):
    """SE LLEGA DESDE: enlace «Descargar»
    HACE:           anota la descarga
    MANDA A:        descarga la copia
    """
    if not respaldos_servicio.NOMBRE.fullmatch(nombre):
        abort(404)
    db = get_db()
    auditoria_modelo.registrar(db, session["id_usuario"], "RESPALDO_DESCARGADO", nombre)
    db.commit()
    return send_from_directory(respaldos_servicio.carpeta(current_app), nombre, as_attachment=True)
