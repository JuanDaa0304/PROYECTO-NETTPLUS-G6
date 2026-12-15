"""Resumen de nómina del periodo de corte (para Contabilidad): días laborados, faltas, atrasos,
horas extras aprobadas y solicitudes pendientes por colaborador. Se puede exportar a Excel."""
from flask import Blueprint, render_template, request

from app.db import get_db
from app.routes._filtros import periodo_y_alcance
from app.seguridad import login_requerido
from app.services import estadisticas_service as est
from app.services import exportar_service

bp = Blueprint("nomina", __name__, url_prefix="/nomina")


def _datos(db):
    p = periodo_y_alcance(db)
    ev = est.evaluar(db, p["inicio"], p["fin"], p["depto"])
    filas = []
    for c in ev["colaboradores"]:
        t = c["totales"]
        listo = t["pendientes"] == 0 and t["incompletos"] == 0
        filas.append({**c, "t": t, "listo": listo})
    tot = est.totales(ev)
    listos = sum(1 for f in filas if f["listo"])
    return p, filas, tot, listos


@bp.route("/")
@login_requerido("ver_nomina")
def resumen():
    db = get_db()
    p, filas, tot, listos = _datos(db)
    return render_template("nomina/resumen.html", p=p, filas=filas, tot=tot, listos=listos)


@bp.route("/exportar")
@login_requerido("ver_nomina", ademas="exportar")
def exportar():
    db = get_db()
    p, filas, tot, listos = _datos(db)
    subtitulo = (f"Periodo de corte {p['nombre']} · {tot['dias_evaluados']} días evaluados · "
                 f"{listos} de {len(filas)} colaboradores listos para nómina")
    subtitulo += " · Departamento: " + next((d["nombre"] for d in p["departamentos"] if d["id_departamento"] == p["depto"]), "Sin departamento asignado" if p["solo_su_area"] else "Todos")
    datos = [(f["id_colaborador"], f["nombres"], f["departamento"] or "", f["t"]["evaluados"], f["t"]["asistidos"],
              f["t"]["faltas"], f["t"]["justificados"], f["t"]["atrasos"], f["t"]["min_atraso"], f["t"]["incompletos"],
              f["t"]["horas_extras"], f["t"]["pendientes"], "Listo" if f["listo"] else "Revisar") for f in filas]
    wb = exportar_service.libro("Resumen de nómina", subtitulo,
                                ["Código", "Colaborador", "Departamento", "Días evaluados", "Días asistidos",
                                 "Faltas sin justificar", "Días justificados", "Atrasos", "Minutos de atraso",
                                 "Marcaciones incompletas", "Horas extras aprobadas", "Solicitudes pendientes", "Estado"], datos)
    return exportar_service.enviar_formato(db, wb, f"nomina_{p['clave']}.xlsx", subtitulo, request.args.get("formato"))
