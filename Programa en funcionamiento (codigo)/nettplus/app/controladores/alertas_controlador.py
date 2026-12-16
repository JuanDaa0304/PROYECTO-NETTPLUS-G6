"""CONTROLADOR · Alertas y campanita

Direcciones (URL): /alertas/...
Pantallas (HTML):  vistas/pantallas/alertas/lista.html (la campanita está en vistas/base.html)
"""
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.seguridad import departamento_forzado, login_requerido, tiene_permiso
from app.servicios import alertas_servicio

bp = Blueprint("alertas", __name__, url_prefix="/alertas")


def _datos(db):
    """Alertas que le tocan al usuario actual."""
    return alertas_servicio.resumen_para(db, session["id_usuario"], departamento_forzado(), tiene_permiso("ver_cargas"))


def _enlace(a):
    """A dónde lleva el botón «Revisar» de cada alerta."""
    if a["enlace"]:
        return url_for(a["enlace"][0], **a["enlace"][1])
    if a["id_colaborador"] and tiene_permiso("ver_personal"):
        return url_for("personal.ficha", id_colaborador=a["id_colaborador"])
    return url_for("alertas.lista")


@bp.route("/")
@login_requerido("ver_alertas")
def lista():
    """SE LLEGA DESDE: menú «Alertas», o «Ver todas» en el Inicio y la campanita
    HACE:           lista las alertas, con filtro por tipo
    MANDA A:        alertas/lista.html
    """
    db = get_db()
    datos = _datos(db)
    tipo, nivel = request.args.get("tipo", ""), request.args.get("nivel", "")
    alertas = [a for a in datos["alertas"] if (not tipo or a["tipo"] == tipo) and (not nivel or a["nivel"] == nivel)]
    conteo = {}
    for a in datos["alertas"]:
        conteo[a["tipo"]] = conteo.get(a["tipo"], 0) + 1
    return render_template("pantallas/alertas/lista.html", alertas=alertas, datos=datos, tipo=tipo, nivel=nivel, conteo=conteo,
                           niveles=alertas_servicio.NIVELES, enlace=_enlace)


@bp.route("/recientes")
@login_requerido("ver_alertas")
def recientes():
    """SE LLEGA DESDE: nadie le da clic: lo pide recursos/scripts/nettplus.js para llenar la campanita
    HACE:           busca las alertas no vistas
    MANDA A:        devuelve datos JSON (no una pantalla)
    """
    datos = _datos(get_db())
    lista = [{"titulo": a["titulo"], "detalle": a["detalle"], "nombres": a["nombres"], "nivel": a["nivel"],
              "vista": a["vista"], "url": _enlace(a)} for a in datos["alertas"] if not a["vista"]][:8]
    return jsonify(nuevas=datos["nuevas"], periodo=datos["periodo"], alertas=lista)


@bp.route("/vistas", methods=["POST"])
@login_requerido("ver_alertas")
def marcar_vistas():
    """SE LLEGA DESDE: botón «Marcar todas como vistas»
    HACE:           guarda cuáles ya vio el usuario
    MANDA A:        vuelve a la pantalla anterior
    """
    db = get_db()
    datos = _datos(db)
    claves = request.form.getlist("clave") or [a["clave"] for a in datos["alertas"]]
    alertas_servicio.marcar_vistas(db, session["id_usuario"], claves)
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True)
    return redirect(request.referrer or url_for("alertas.lista"))
