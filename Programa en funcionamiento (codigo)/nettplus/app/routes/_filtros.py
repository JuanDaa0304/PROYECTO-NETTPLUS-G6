"""Filtros comunes de periodo de corte y departamento para indicadores, nómina y ficha."""
from flask import request

from app.seguridad import alcance_departamentos
from app.services import estadisticas_service as est
from app.services.periodo import a_fecha, nombre_periodo, periodo_de, ultimos_periodos


def periodo_y_alcance(db):
    """Lee ?periodo=AAAA-MM-DD y ?departamento= de la URL. Por defecto el corte de la última fecha con datos."""
    ref_ini, _ = est.periodo_referencia(db)
    elegido = a_fecha(request.args.get("periodo", ""))
    ini, fin = periodo_de(elegido) if elegido else periodo_de(ref_ini)
    depto, departamentos, forzado = alcance_departamentos(db, request.args.get("departamento", type=int))
    periodos = ultimos_periodos(8, referencia=max(ref_ini, ini))
    return {"inicio": ini, "fin": fin, "nombre": nombre_periodo(ini, fin), "clave": ini.isoformat(),
            "depto": depto, "departamentos": departamentos, "solo_su_area": bool(forzado), "periodos": periodos}
