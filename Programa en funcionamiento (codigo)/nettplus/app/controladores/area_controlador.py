"""CONTROLADOR · Mi área (tablero del supervisor) y horas extras

Direcciones (URL): /mi-area/ y /horas-extras/
Pantallas (HTML):  vistas/pantallas/area/tablero.html y vistas/pantallas/area/extras.html
"""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo, novedad_modelo
from app.seguridad import alcance_departamentos, departamento_forzado, login_requerido, tiene_permiso
from app.controladores.filtros_comunes import periodo_y_alcance
from app.servicios import asistencia_servicio, estadisticas_servicio, solicitudes_servicio
from app.servicios.periodo_servicio import a_fecha, nombre_periodo, periodo_de

bp = Blueprint("area", __name__)


@bp.route("/mi-area/")
@login_requerido("ver_mi_area")
def tablero():
    """SE LLEGA DESDE: menú «Mi área», o el panel del Inicio
    HACE:           arma el estado de cada persona en un día y sus pendientes
    MANDA A:        area/tablero.html
    """
    db = get_db()
    dia = a_fecha(request.args.get("fecha", "")) or a_fecha(asistencia_modelo.ultima_fecha(db)) or date.today()
    depto, departamentos, forzado = alcance_departamentos(db, request.args.get("departamento", type=int))
    detalle, resumen = asistencia_servicio.parte_diario(db, dia.isoformat(), depto)
    ini, fin = periodo_de(dia)
    ev = estadisticas_servicio.evaluar(db, ini, fin, depto)
    totales = {c["id_colaborador"]: c["totales"] for c in ev["colaboradores"]}
    pendientes = novedad_modelo.listar(db, "", depto, "", "PENDIENTE", ini.isoformat(), fin.isoformat())
    extras = solicitudes_servicio.extras_detectadas(db, ini, fin, depto) if tiene_permiso("aprobar_novedades") else []
    return render_template("pantallas/area/tablero.html", dia=dia, ayer=dia - timedelta(days=1), manana=dia + timedelta(days=1), detalle=detalle,
                           resumen=resumen, depto=depto, departamentos=departamentos, forzado=forzado, totales=totales,
                           total=estadisticas_servicio.totales(ev), periodo=nombre_periodo(ini, fin), pendientes=pendientes, extras=extras)


@bp.route("/horas-extras/")
@login_requerido("aprobar_novedades")
def extras():
    """SE LLEGA DESDE: menú «Horas extras»
    HACE:           lista el tiempo de más detectado en el corte
    MANDA A:        area/extras.html
    """
    db = get_db()
    p = periodo_y_alcance(db)
    filas = solicitudes_servicio.extras_detectadas(db, p["inicio"], p["fin"], p["depto"])
    decididas = [n for n in novedad_modelo.listar(db, "", p["depto"], "HORAS EXTRAS", "", p["inicio"].isoformat(), p["fin"].isoformat())
                 if n["estado_aprobacion"] != "PENDIENTE"]
    return render_template("pantallas/area/extras.html", p=p, filas=filas, decididas=decididas,
                           horas=round(sum(f["horas"] for f in filas), 2),
                           aprobadas=round(sum(n["horas"] or 0 for n in decididas if n["estado_aprobacion"] == "APROBADO"), 2))


@bp.route("/horas-extras/decidir", methods=["POST"])
@login_requerido("aprobar_novedades")
def decidir_extra():
    """SE LLEGA DESDE: botones «Aprobar» y «Rechazar» de Horas extras
    HACE:           guarda la decisión
    MANDA A:        vuelve a Horas extras
    """
    try:
        nombre, horas = solicitudes_servicio.decidir_extra(
            get_db(), session["id_usuario"], departamento_forzado(), request.form.get("id_colaborador"), request.form.get("fecha"),
            request.form.get("decision"), request.form.get("motivo"))
        flash(f"{horas:g} h de {nombre}: {'aprobadas' if request.form['decision'] == 'APROBADO' else 'rechazadas'}.", "exito")
    except PermissionError:
        abort(403)
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("area.extras", periodo=request.form.get("periodo") or None, departamento=request.form.get("departamento") or None))
