"""CONTROLADOR · Parte diario (módulo M4: RF-04-1)

Direcciones (URL): /informes/parte-diario
Pantallas (HTML):  vistas/pantallas/informes/parte_diario.html
"""
from datetime import date

from flask import Blueprint, render_template, request

from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo, colaborador_modelo
from app.seguridad import departamento_forzado, login_requerido
from app.servicios import asistencia_servicio, exportar_servicio
from app.servicios.asistencia_servicio import formato_fecha

bp = Blueprint("informes", __name__, url_prefix="/informes")


def _parte(db):
    """Lee la fecha y el departamento y pide el parte al servicio de asistencia."""
    fecha = request.args.get("fecha") or asistencia_modelo.ultima_fecha(db) or date.today().isoformat()
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_modelo.departamentos(db)
    forzado = departamento_forzado()  # RF-02-3: el Jefe de área solo ve el parte de su departamento
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    detalle, resumen = asistencia_servicio.parte_diario(db, fecha, depto)
    return fecha, depto, departamentos, detalle, resumen, bool(forzado)


@bp.route("/parte-diario")
@login_requerido("ver_parte_diario")
def parte_diario():
    """SE LLEGA DESDE: menú «Parte diario», o la dona «Estado del día» del Inicio
    HACE:           calcula quién asistió, llegó tarde o faltó ese día
    MANDA A:        informes/parte_diario.html
    """
    fecha, depto, departamentos, detalle, resumen, solo_su_area = _parte(get_db())
    return render_template("pantallas/informes/parte_diario.html", fecha=fecha, detalle=detalle, resumen=resumen,
                           departamentos=departamentos, depto=depto, solo_su_area=solo_su_area)


@bp.route("/parte-diario/exportar")
@login_requerido("ver_parte_diario", ademas="exportar")
def exportar_parte():
    """SE LLEGA DESDE: botón «Exportar a Excel» del Parte diario
    HACE:           arma el Excel de ese día
    MANDA A:        descarga parte_diario_<fecha>.xlsx
    """
    db = get_db()
    fecha, depto, departamentos, detalle, resumen, _ = _parte(db)
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "Todos")
    subtitulo = (f"Fecha: {formato_fecha(fecha)} · Departamento: {nombre_depto} · Asistieron {resumen['presentes']}, "
                 f"atrasos {resumen['atrasos']}, sin marcación {resumen['ausentes']}, justificados {resumen['justificados']}, "
                 f"por revisar {resumen['observados']}")
    datos = [(f["id_colaborador"], f["nombres"], f["departamento"] or "", f["horario"], f["primera_entrada"] or "",
              f["regreso"] or "", f["ultima_salida"] or "", f["marcaciones"], f["atraso"] or 0, f["regreso_tarde"],
              f["horas"], " · ".join(x for x in (f["novedad"], f["detalle"]) if x), f["estado"]) for f in detalle]
    encabezados = ["Código", "Colaborador", "Departamento", "Horario", "Entrada", "Regreso almuerzo", "Salida",
                   "Marcaciones", "Atraso (min)", "Regreso tarde (min)", "Horas", "Novedad", "Estado"]
    # Sprint 4 · SCRUM-40: Excel por defecto, PDF con ?formato=pdf
    return exportar_servicio.enviar_reporte(db, "Parte diario", subtitulo, encabezados, datos,
                                            nombre_base=f"parte_diario_{fecha}", detalle=subtitulo,
                                            pantalla_de_origen="informes.parte_diario")
