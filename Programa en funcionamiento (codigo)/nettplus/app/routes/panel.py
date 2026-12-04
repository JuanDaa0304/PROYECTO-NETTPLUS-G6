"""Pantalla de inicio: tablero con indicadores del corte, adaptado a los permisos y al alcance de cada usuario."""
from datetime import date

from flask import Blueprint, render_template, session

from app.db import get_db
from app.repositories import asistencia_repo, importacion_repo
from app.seguridad import departamento_forzado, login_requerido, tiene_permiso
from app.services import alertas_service, asistencia_service
from app.services import estadisticas_service as est
from app.services.periodo import nombre_periodo

bp = Blueprint("panel", __name__)


@bp.route("/")
@login_requerido()
def inicio():
    db = get_db()
    depto = departamento_forzado()
    datos = asistencia_service.indicadores_inicio(db)
    d = {**datos, "depto": depto}
    ini, fin = est.periodo_referencia(db)
    d["nombre_periodo"] = nombre_periodo(ini, fin)
    d["periodo_clave"] = ini.isoformat()
    ve_asistencia = tiene_permiso("ver_personal", "ver_parte_diario", "ver_indicadores", "ver_nomina", "ver_marcaciones")
    if ve_asistencia and datos["ultima_fecha"]:
        ev = est.evaluar(db, ini, fin, depto)
        d["comparacion"] = est.comparar_periodos(db, ini, depto)
        d["serie"] = est.por_dia(ev)
        d["ranking"] = est.ranking(ev, 5)
        d["por_departamento"] = est.por_departamento(ev)[:6]
        _, d["resumen"] = asistencia_service.parte_diario(db, datos["ultima_fecha"], depto)
        d["por_dia"] = asistencia_repo.por_dia(db, 12) if not depto else None
        # «Hoy en mi área»: lista corta del último día para quien solo ve su departamento
        if depto:
            d["mi_area"], _ = asistencia_service.parte_diario(db, datos["ultima_fecha"], depto)
    if tiene_permiso("ver_alertas"):
        d["alertas"] = alertas_service.resumen_para(db, session["id_usuario"], depto, tiene_permiso("ver_cargas"))
    if tiene_permiso("administrar_usuarios"):
        d["cuentas"] = {
            "activas": db.execute("SELECT COUNT(*) FROM usuarios WHERE estado_cuenta = 'ACTIVA'").fetchone()[0],
            "inactivas": db.execute("SELECT COUNT(*) FROM usuarios WHERE estado_cuenta <> 'ACTIVA'").fetchone()[0],
            "roles": db.execute("SELECT COUNT(*) FROM roles").fetchone()[0],
            "accesos_hoy": db.execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'INICIO_SESION' "
                                      "AND fecha_hora >= ?", (date.today().isoformat(),)).fetchone()[0],
            "rechazados": db.execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'ACCESO_RECHAZADO' "
                                     "AND fecha_hora >= date('now', '-7 day')").fetchone()[0],
        }
    if tiene_permiso("ver_cargas"):
        d["cargas"] = importacion_repo.listar(db, 4)
    if tiene_permiso("ver_nomina") and datos["ultima_fecha"]:
        pend = db.execute("SELECT COUNT(*) FROM novedades WHERE estado_aprobacion = 'PENDIENTE' AND fecha_inicio <= ? "
                          "AND fecha_fin >= ?", (fin.isoformat(), ini.isoformat())).fetchone()[0]
        d["nomina"] = {"pendientes": pend}
    return render_template("panel/inicio.html", d=d)
