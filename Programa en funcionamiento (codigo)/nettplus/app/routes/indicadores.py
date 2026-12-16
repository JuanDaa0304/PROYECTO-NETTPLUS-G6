"""M3 Indicadores: mapa de calor, ranking de puntualidad, atrasos por área, tendencia y comparación de periodos."""
from flask import Blueprint, jsonify, render_template, url_for

from app.db import get_db
from app.routes._filtros import periodo_y_alcance
from app.seguridad import login_requerido, tiene_permiso
from app.services import estadisticas_service as est

bp = Blueprint("indicadores", __name__, url_prefix="/indicadores")


@bp.route("/")
@login_requerido("ver_indicadores")
def tablero():
    db = get_db()
    p = periodo_y_alcance(db)
    ev = est.evaluar(db, p["inicio"], p["fin"], p["depto"])
    return render_template("indicadores/tablero.html", p=p, totales=est.totales(ev), serie=est.por_dia(ev),
                           ranking=est.ranking(ev), departamentos_stats=est.por_departamento(ev),
                           comparacion=est.comparar_periodos(db, p["inicio"], p["depto"]),
                           tendencia=est.tendencia_periodos(db, 6, p["depto"]))


@bp.route("/mapa-calor")
@login_requerido("ver_indicadores")
def mapa_calor():
    """Datos del mapa de calor (se cargan aparte, con esqueleto de carga, porque pueden ser muchos)."""
    db = get_db()
    p = periodo_y_alcance(db)
    ev = est.evaluar(db, p["inicio"], p["fin"], p["depto"])
    fechas = [f for f in ev["fechas"] if ev["tipo_dia"][f] != "no_laborable"]
    filas = []
    for c in ev["colaboradores"]:
        celdas = []
        for f in fechas:
            d = c["dias"][f]
            celdas.append({"e": d["estado"], "a": d.get("atraso") or 0, "en": d.get("entrada"), "sa": d.get("salida"),
                           "n": d.get("novedad") or d.get("detalle") or ""})
        filas.append({"id": c["id_colaborador"], "nombre": c["nombres"], "depto": c["departamento"] or "",
                      "t": {k: c["totales"][k] for k in ("faltas", "atrasos", "puntualidad_pct", "asistencia_pct")},
                      "url": url_for("personal.ficha", id_colaborador=c["id_colaborador"], periodo=p["clave"])
                      if tiene_permiso("ver_personal") else None,
                      "celdas": celdas})
    return jsonify(fechas=fechas, tipos={f: ev["tipo_dia"][f] for f in fechas}, filas=filas,
                   estados={k: v[0] for k, v in est.ESTADOS.items()})
