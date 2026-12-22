"""CONTROLADOR · Cierre del periodo de corte (RF-04-2, RF-04-3 · SCRUM-43)

Direcciones (URL): /cierre/...
Pantallas (HTML):  vistas/pantallas/cierre/ver.html
"""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.modelos import cierre_modelo
from app.modelos.base_datos import get_db
from app.controladores.filtros_comunes import periodo_y_alcance
from app.seguridad import login_requerido
from app.servicios import cierre_servicio
from app.servicios.periodo_servicio import a_fecha, periodo_de

bp = Blueprint("cierre", __name__, url_prefix="/cierre")


@bp.route("/")
@login_requerido(("ver_nomina", "cerrar_periodo"))
def ver():
    """SE LLEGA DESDE: menú «Cierre de periodo»
    HACE:           muestra lo que falta antes de cerrar y el historial
    MANDA A:        cierre/ver.html
    """
    db = get_db()
    p = periodo_y_alcance(db)
    _, totales, control = cierre_servicio.revisar(db, p["inicio"], p["fin"])
    return render_template("pantallas/cierre/ver.html", p=p, control=control, t=totales, pendientes=sum(1 for _, n in control if n),
                           cierre=cierre_modelo.vigente(db, p["inicio"]), terminado=p["fin"] < date.today(), historial=cierre_modelo.historial(db))


def _periodo():
    inicio = a_fecha(request.form.get("periodo", ""))
    if inicio is None:
        abort(400)
    return periodo_de(inicio)


@bp.route("/cerrar", methods=["POST"])
@login_requerido("cerrar_periodo")
def cerrar():
    """SE LLEGA DESDE: botón «Cerrar periodo»
    HACE:           guarda la nómina y bloquea las fechas
    MANDA A:        vuelve a Cierre de periodo
    """
    ini, fin = _periodo()
    try:
        cierre_servicio.cerrar(get_db(), ini, fin, session["id_usuario"], request.form.get("observacion", "").strip()[:500])
        flash("Periodo cerrado. La nómina quedó guardada y ya no se puede cambiar.", "exito")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("cierre.ver", periodo=ini.isoformat()))


@bp.route("/reabrir", methods=["POST"])
@login_requerido("cerrar_periodo")
def reabrir():
    """SE LLEGA DESDE: botón «Reabrir periodo»
    HACE:           permite cambios otra vez
    MANDA A:        vuelve a Cierre de periodo
    """
    ini, fin = _periodo()
    try:
        cierre_servicio.reabrir(get_db(), ini, fin, session["id_usuario"], request.form.get("motivo", "").strip()[:500])
        flash("Periodo reabierto: se pueden volver a hacer cambios.", "exito")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("cierre.ver", periodo=ini.isoformat()))
