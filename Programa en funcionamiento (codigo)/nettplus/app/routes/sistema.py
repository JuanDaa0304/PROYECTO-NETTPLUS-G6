"""Opciones planificadas para los próximos sprints (plan del 30/11/2026: S4, S5 y S6)."""
from flask import Blueprint, abort, render_template

from app.seguridad import login_requerido

bp = Blueprint("sistema", __name__)

PROXIMAMENTE = {
    "indicadores": ("Indicadores", "Dashboard de asistencia, puntualidad, horas extras y headcount por área.",
                    "RF-03-1 a RF-03-4 y RF-03-6", "Sprint 4"),
    "cierre": ("Cierre de periodo", "Consolidado mensual por colaborador (corte 21–20), novedades pendientes y exportación a PDF.",
               "RF-04-2, RF-04-3 y RF-04-7 (marcar novedad revisada RF-04-4: Sprint 6)", "Sprint 5"),
    "cuentas": ("Cuentas y roles", "Crear, desactivar y asignar rol y departamento a las cuentas de usuario.", "RF-05-4", "Sprint 5"),
    "trazabilidad": ("Trazabilidad", "Historial de importaciones, exportaciones, correcciones y accesos.",
                     "RF-05-7 (corrección de marcaciones RF-05-5: Sprint 6)", "Sprint 5"),
}


@bp.route("/modulo/<modulo>")
@login_requerido()
def proximamente(modulo):
    if modulo not in PROXIMAMENTE:
        abort(404)
    titulo, descripcion, requisitos, sprint = PROXIMAMENTE[modulo]
    return render_template("errores/proximamente.html", titulo=titulo, descripcion=descripcion,
                           requisitos=requisitos, sprint=sprint)
