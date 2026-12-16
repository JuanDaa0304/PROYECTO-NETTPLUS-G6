"""Alertas: faltas, atrasos, marcaciones incompletas, horas extras y solicitudes pendientes."""
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from app.db import get_db
from app.seguridad import departamento_forzado, login_requerido, tiene_permiso
from app.services import alertas_service

bp = Blueprint("alertas", __name__, url_prefix="/alertas")


def _datos(db):
    return alertas_service.resumen_para(db, session["id_usuario"], departamento_forzado(), tiene_permiso("ver_cargas"))


def _enlace(a):
    if a["enlace"]:
        return url_for(a["enlace"][0], **a["enlace"][1])
    if a["id_colaborador"] and tiene_permiso("ver_personal"):
        return url_for("personal.ficha", id_colaborador=a["id_colaborador"])
    return url_for("alertas.lista")


@bp.route("/")
@login_requerido("ver_alertas")
def lista():
    db = get_db()
    datos = _datos(db)
    tipo, nivel = request.args.get("tipo", ""), request.args.get("nivel", "")
    alertas = [a for a in datos["alertas"] if (not tipo or a["tipo"] == tipo) and (not nivel or a["nivel"] == nivel)]
    conteo = {}
    for a in datos["alertas"]:
        conteo[a["tipo"]] = conteo.get(a["tipo"], 0) + 1
    return render_template("alertas/lista.html", alertas=alertas, datos=datos, tipo=tipo, nivel=nivel, conteo=conteo,
                           niveles=alertas_service.NIVELES, enlace=_enlace)


@bp.route("/recientes")
@login_requerido("ver_alertas")
def recientes():
    datos = _datos(get_db())
    lista = [{"titulo": a["titulo"], "detalle": a["detalle"], "nombres": a["nombres"], "nivel": a["nivel"],
              "vista": a["vista"], "url": _enlace(a)} for a in datos["alertas"] if not a["vista"]][:8]
    return jsonify(nuevas=datos["nuevas"], periodo=datos["periodo"], alertas=lista)


@bp.route("/vistas", methods=["POST"])
@login_requerido("ver_alertas")
def marcar_vistas():
    db = get_db()
    datos = _datos(db)
    claves = request.form.getlist("clave") or [a["clave"] for a in datos["alertas"]]
    alertas_service.marcar_vistas(db, session["id_usuario"], claves)
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True)
    return redirect(request.referrer or url_for("alertas.lista"))
