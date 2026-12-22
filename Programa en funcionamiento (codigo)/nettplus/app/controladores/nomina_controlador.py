"""CONTROLADOR · Resumen de nómina del corte

Direcciones (URL): /nomina/...
Pantallas (HTML):  vistas/pantallas/nomina/resumen.html
"""
from flask import Blueprint, render_template

from app.modelos.base_datos import get_db
from app.controladores.filtros_comunes import periodo_y_alcance
from app.seguridad import login_requerido
from app.servicios import cierre_servicio, estadisticas_servicio, exportar_servicio

bp = Blueprint("nomina", __name__, url_prefix="/nomina")


def _datos(db):
    """Calcula el resumen de cada colaborador. «Listo» = sin solicitudes, marcaciones incompletas ni horas extras por resolver."""
    p = periodo_y_alcance(db)
    ev, p["cierre"] = cierre_servicio.evaluacion_nomina(db, p["inicio"], p["fin"], p["depto"])  # cerrado = cifras guardadas
    filas = []
    for c in ev["colaboradores"]:
        t = c["totales"]
        listo = t["pendientes"] == 0 and t["incompletos"] == 0 and not t["extras_por_decidir"]
        filas.append({**c, "t": t, "listo": listo})
    tot = estadisticas_servicio.totales(ev)
    listos = sum(1 for f in filas if f["listo"])
    return p, filas, tot, listos


@bp.route("/")
@login_requerido("ver_nomina")
def resumen():
    """SE LLEGA DESDE: menú «Resumen de nómina», o el botón del Inicio
    HACE:           muestra faltas, atrasos y horas extras por colaborador
    MANDA A:        nomina/resumen.html
    """
    db = get_db()
    p, filas, tot, listos = _datos(db)
    return render_template("pantallas/nomina/resumen.html", p=p, filas=filas, tot=tot, listos=listos)


@bp.route("/exportar")
@login_requerido("ver_nomina", ademas="exportar")
def exportar():
    """SE LLEGA DESDE: botón «Exportar a Excel» de Nómina
    HACE:           arma el Excel del corte
    MANDA A:        descarga nomina_<corte>.xlsx
    """
    db = get_db()
    p, filas, tot, listos = _datos(db)
    subtitulo = (f"Periodo de corte {p['nombre']} · {tot['dias_evaluados']} días evaluados · "
                 f"{listos} de {len(filas)} colaboradores listos para nómina")
    subtitulo += " · Periodo cerrado" if p["cierre"] else " · Periodo abierto: las cifras pueden cambiar"
    datos = [(f["id_colaborador"], f["nombres"], f["departamento"] or "", f["t"]["evaluados"], f["t"]["asistidos"],
              f["t"]["faltas"], f["t"]["justificados"], f["t"]["atrasos"], f["t"]["min_atraso"], f["t"]["incompletos"],
              f["t"]["regresos_tarde"], f["t"]["horas_trabajadas"], f["t"]["horas_extras"], f["t"]["extras_por_decidir"], f["t"]["pendientes"], "Listo" if f["listo"] else "Revisar") for f in filas]
    encabezados = ["Código", "Colaborador", "Departamento", "Días evaluados", "Días asistidos",
                   "Faltas sin justificar", "Días justificados", "Atrasos", "Minutos de atraso",
                   "Marcaciones incompletas", "Regresos tarde del almuerzo", "Horas trabajadas",
                   "Horas extras aprobadas", "Horas extras por decidir", "Solicitudes pendientes", "Estado"]
    # Sprint 4 · SCRUM-40: Excel por defecto, PDF con ?formato=pdf
    return exportar_servicio.enviar_reporte(db, "Resumen de nómina", subtitulo, encabezados, datos,
                                            nombre_base=f"nomina_{p['clave']}", detalle=subtitulo,
                                            pantalla_de_origen="nomina.resumen")
