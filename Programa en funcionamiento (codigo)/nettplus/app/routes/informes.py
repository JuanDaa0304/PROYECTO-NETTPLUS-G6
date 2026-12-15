"""M4 Informes: parte diario de asistencia (RF-04-1) y su exportación a Excel (RF-04-6, Sprint 3)."""
from datetime import date

from flask import Blueprint, render_template, request

from app.db import get_db
from app.repositories import asistencia_repo, colaborador_repo
from app.seguridad import departamento_forzado, login_requerido
from app.services import asistencia_service, exportar_service
from app.services.asistencia_service import formato_fecha

bp = Blueprint("informes", __name__, url_prefix="/informes")


def _parte(db):
    fecha = request.args.get("fecha") or asistencia_repo.ultima_fecha(db) or date.today().isoformat()
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_forzado()  # RF-02-3: el Jefe de área solo ve el parte de su departamento
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    detalle, resumen = asistencia_service.parte_diario(db, fecha, depto)
    return fecha, depto, departamentos, detalle, resumen, bool(forzado)


@bp.route("/parte-diario")
@login_requerido("ver_parte_diario")
def parte_diario():
    fecha, depto, departamentos, detalle, resumen, solo_su_area = _parte(get_db())
    return render_template("informes/parte_diario.html", fecha=fecha, detalle=detalle, resumen=resumen,
                           departamentos=departamentos, depto=depto, solo_su_area=solo_su_area)


@bp.route("/parte-diario/exportar")
@login_requerido("ver_parte_diario", ademas="exportar")
def exportar_parte():
    db = get_db()
    fecha, depto, departamentos, detalle, resumen, _ = _parte(db)
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "Sin departamento asignado" if depto == -1 else "Todos")
    subtitulo = (f"Fecha: {formato_fecha(fecha)} · Departamento: {nombre_depto} · Asistieron {resumen['presentes']}, "
                 f"atrasos {resumen['atrasos']}, sin marcación {resumen['ausentes']}, justificados {resumen['justificados']}, "
                 f"por revisar {resumen['observados']}")
    datos = [(f["id_colaborador"], f["nombres"], f["departamento"] or "", f["horario"], f["primera_entrada"] or "",
              f["ultima_salida"] or "", f["marcaciones"], f["atraso"] or 0, f["novedad"], f["estado"]) for f in detalle]
    wb = exportar_service.libro("Parte diario", subtitulo,
                                ["Código", "Colaborador", "Departamento", "Horario", "Entrada", "Salida", "Marcaciones",
                                 "Atraso (min)", "Novedad", "Estado"], datos)
    return exportar_service.enviar_formato(db, wb, f"parte_diario_{fecha}.xlsx", subtitulo, request.args.get("formato"))
