"""Búsqueda rápida (Ctrl + K): colaboradores y pantallas, respetando permisos y alcance."""
from flask import Blueprint, jsonify, request, url_for

from app.db import get_db
from app.seguridad import departamento_forzado, login_requerido, menu_para, tiene_permiso

bp = Blueprint("buscar", __name__, url_prefix="/buscar")


@bp.route("/")
@login_requerido()
def buscar():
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
        sql = ("SELECT c.id_colaborador, c.nombres, d.nombre AS departamento FROM colaboradores c "
               "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
               "WHERE (c.id_colaborador = ? OR c.nombres LIKE ?)")
        params = [q, f"%{q}%"]
        forzado = departamento_forzado()
        if forzado:
            sql += " AND c.id_departamento = ?"; params.append(forzado)
        for c in get_db().execute(sql + " ORDER BY c.nombres LIMIT 8", params):
            resultados.append({"tipo": "Colaborador", "texto": c["nombres"],
                               "detalle": f"Código {c['id_colaborador']} · {c['departamento'] or 'Sin departamento'}",
                               "url": url_for("personal.ficha", id_colaborador=c["id_colaborador"]), "icono": "personal"})
    return jsonify(resultados=resultados[:12])
