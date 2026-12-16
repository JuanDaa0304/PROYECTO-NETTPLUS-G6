"""Ayuda: preguntas frecuentes por módulo y botón para repetir el recorrido guiado."""
from flask import Blueprint, render_template

from app.seguridad import login_requerido

bp = Blueprint("ayuda", __name__, url_prefix="/ayuda")


@bp.route("/")
@login_requerido()
def inicio():
    return render_template("ayuda/inicio.html")
