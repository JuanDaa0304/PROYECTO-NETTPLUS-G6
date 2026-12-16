"""CONTROLADOR · Pantalla de Inicio

Direcciones (URL): /
Pantallas (HTML):  vistas/pantallas/panel/inicio.html
Junta los datos de todos los tableros del Inicio según los permisos del usuario.
"""
from datetime import date

from flask import Blueprint, render_template, session

from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo, auditoria_modelo, importacion_modelo, novedad_modelo, usuario_modelo
from app.seguridad import departamento_forzado, login_requerido, tiene_permiso
from app.servicios import alertas_servicio, asistencia_servicio, estadisticas_servicio
from app.servicios.periodo_servicio import nombre_periodo

bp = Blueprint("panel", __name__)


@bp.route("/")
@login_requerido()
def inicio():
    """SE LLEGA DESDE: menú «Inicio», o al ingresar
    HACE:           reúne indicadores, rankings, alertas, cargas, cuentas y nómina en el diccionario d
    MANDA A:        panel/inicio.html (cada panel del HTML lee una parte de d)
    """
    db = get_db()
    depto = departamento_forzado()
    datos = asistencia_servicio.indicadores_inicio(db)
    d = {**datos, "depto": depto}
    ini, fin = estadisticas_servicio.periodo_referencia(db)
    d["nombre_periodo"] = nombre_periodo(ini, fin)
    d["periodo_clave"] = ini.isoformat()
    # Tarjetas, gráficos y rankings
    ve_asistencia = tiene_permiso("ver_personal", "ver_parte_diario", "ver_indicadores", "ver_nomina", "ver_marcaciones")
    if ve_asistencia and datos["ultima_fecha"]:
        ev = estadisticas_servicio.evaluar(db, ini, fin, depto)
        d["comparacion"] = estadisticas_servicio.comparar_periodos(db, ini, depto)
        d["serie"] = estadisticas_servicio.por_dia(ev)
        d["ranking"] = estadisticas_servicio.ranking(ev, 5)
        d["por_departamento"] = estadisticas_servicio.por_departamento(ev)[:6]
        _, d["resumen"] = asistencia_servicio.parte_diario(db, datos["ultima_fecha"], depto)
        d["por_dia"] = asistencia_modelo.por_dia(db, 12) if not depto else None
        # «Hoy en mi área»: lista corta del último día para quien solo ve su departamento
        if depto:
            d["mi_area"], _ = asistencia_servicio.parte_diario(db, datos["ultima_fecha"], depto)
    # Panel «Alertas»
    if tiene_permiso("ver_alertas"):
        d["alertas"] = alertas_servicio.resumen_para(db, session["id_usuario"], depto, tiene_permiso("ver_cargas"))
    # Panel «Cuentas y seguridad»
    if tiene_permiso("administrar_usuarios"):
        d["cuentas"] = {
            "activas": usuario_modelo.contar_activas(db),
            "inactivas": usuario_modelo.contar_inactivas(db),
            "roles": usuario_modelo.contar_roles(db),
            "accesos_hoy": auditoria_modelo.contar_ingresos_desde(db, date.today().isoformat()),
            "rechazados": auditoria_modelo.contar_rechazados_7_dias(db),
        }
    # Panel «Últimas cargas»
    if tiene_permiso("ver_cargas"):
        d["cargas"] = importacion_modelo.listar(db, 4)
    # Panel «Nómina del corte»
    if tiene_permiso("ver_nomina") and datos["ultima_fecha"]:
        pend = novedad_modelo.contar_pendientes(db, ini.isoformat(), fin.isoformat())
        d["nomina"] = {"pendientes": pend}
    return render_template("pantallas/panel/inicio.html", d=d)
