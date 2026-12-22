"""CONTROLADOR · Tablero de indicadores (módulo M3)

Direcciones (URL): /indicadores/...
Pantallas (HTML):  vistas/pantallas/indicadores/tablero.html
"""
from flask import Blueprint, jsonify, render_template, url_for

from app.modelos.base_datos import get_db
from app.controladores.filtros_comunes import periodo_y_alcance
from app.seguridad import login_requerido, tiene_permiso
from app.servicios import estadisticas_servicio

bp = Blueprint("indicadores", __name__, url_prefix="/indicadores")


@bp.route("/")
@login_requerido("ver_indicadores")
def tablero():
    """SE LLEGA DESDE: menú «Indicadores», o las tarjetas Asistencia / Puntualidad / Atrasos del Inicio
    HACE:           calcula totales, rankings, comparación y evolución del corte
    MANDA A:        indicadores/tablero.html
    """
    db = get_db()
    p = periodo_y_alcance(db)
    ev = estadisticas_servicio.evaluar(db, p["inicio"], p["fin"], p["depto"])
    return render_template("pantallas/indicadores/tablero.html", p=p, totales=estadisticas_servicio.totales(ev), serie=estadisticas_servicio.por_dia(ev),
                           ranking=estadisticas_servicio.ranking(ev), departamentos_stats=estadisticas_servicio.por_departamento(ev),
                           comparacion=estadisticas_servicio.comparar_periodos(db, p["inicio"], p["depto"]),
                           tendencia=estadisticas_servicio.tendencia_periodos(db, 6, p["depto"]))


@bp.route("/mapa-calor")
@login_requerido("ver_indicadores")
def mapa_calor():
    """SE LLEGA DESDE: nadie le da clic: lo pide recursos/scripts/nettplus.js cuando se abre Indicadores
    HACE:           calcula el estado de cada colaborador en cada día
    MANDA A:        devuelve datos JSON (no una pantalla)
    """
    db = get_db()
    p = periodo_y_alcance(db)
    ev = estadisticas_servicio.evaluar(db, p["inicio"], p["fin"], p["depto"])
    # Un sábado solo aparece si alguien tenía turno o marcó
    fechas = [f for f in ev["fechas"] if ev["tipo_dia"][f] != "no_laborable"
              or any(c["dias"][f]["estado"] != "no_laborable" for c in ev["colaboradores"])]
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
                   estados={k: v[0] for k, v in estadisticas_servicio.ESTADOS.items()})
