"""Opciones planificadas para los próximos sprints."""
from flask import Blueprint, abort, render_template

from app.seguridad import login_requerido

bp = Blueprint("sistema", __name__)

PROXIMAMENTE = {
    "cierre": ("Cierre de periodo", "Cierre formal del corte 21–20: bloqueo del periodo, novedades revisadas y exportación a PDF. "
               "Mientras tanto, el «Resumen de nómina» ya muestra el consolidado del periodo.",
               "RF-04-2, RF-04-3 y RF-04-7 (marcar novedad revisada RF-04-4: Sprint 6)", "Sprint 5"),
}


@bp.route("/modulo/<modulo>")
@login_requerido()
def proximamente(modulo):
    if modulo not in PROXIMAMENTE:
        abort(404)
    titulo, descripcion, requisitos, sprint = PROXIMAMENTE[modulo]
    return render_template("errores/proximamente.html", titulo=titulo, descripcion=descripcion,
                           requisitos=requisitos, sprint=sprint)
