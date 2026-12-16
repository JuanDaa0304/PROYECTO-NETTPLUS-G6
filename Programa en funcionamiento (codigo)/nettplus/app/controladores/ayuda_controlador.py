"""CONTROLADOR · Ayuda

Direcciones (URL): /ayuda/
Pantallas (HTML):  vistas/pantallas/ayuda/inicio.html
"""
from flask import Blueprint, render_template

from app.seguridad import login_requerido

bp = Blueprint("ayuda", __name__, url_prefix="/ayuda")


@bp.route("/")
@login_requerido()
def inicio():
    """SE LLEGA DESDE: menú «Ayuda y recorrido»
    HACE:           nada: solo muestra la pantalla
    MANDA A:        ayuda/inicio.html
    """
    return render_template("pantallas/ayuda/inicio.html")
