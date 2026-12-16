"""CONTROLADOR · Búsqueda rápida (Ctrl + K)

Direcciones (URL): /buscar/
Pantallas (HTML):  ninguna: la ventanita está en vistas/base.html
"""
from flask import Blueprint, jsonify, request, url_for

from app.modelos import colaborador_modelo
from app.modelos.base_datos import get_db
from app.seguridad import departamento_forzado, login_requerido, menu_para, tiene_permiso

bp = Blueprint("buscar", __name__, url_prefix="/buscar")


@bp.route("/")
@login_requerido()
def buscar():
    """SE LLEGA DESDE: la barra «Buscar colaborador o pantalla», mientras se escribe (recursos/scripts/nettplus.js)
    HACE:           busca colaboradores y opciones del menú
    MANDA A:        devuelve datos JSON (no una pantalla)
    """
    q = request.args.get("q", "").strip()
    resultados = []
    if not q:
        return jsonify(resultados=[])
    texto = q.lower()
    for seccion, items in menu_para():
        for item in items:
            if texto in item["texto"].lower():
                resultados.append({"tipo": "Pantalla", "texto": item["texto"], "detalle": seccion, "url": item["url"],
                                   "icono": item["icono"]})
    if tiene_permiso("ver_personal"):
        for c in colaborador_modelo.buscar_rapido(get_db(), q, departamento_forzado()):
            resultados.append({"tipo": "Colaborador", "texto": c["nombres"],
                               "detalle": f"Código {c['id_colaborador']} · {c['departamento'] or 'Sin departamento'}",
                               "url": url_for("personal.ficha", id_colaborador=c["id_colaborador"]), "icono": "personal"})
    return jsonify(resultados=resultados[:12])
