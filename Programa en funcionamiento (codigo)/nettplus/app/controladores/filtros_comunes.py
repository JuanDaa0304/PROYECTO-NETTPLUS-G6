"""FILTROS compartidos (periodo de corte y departamento) de Indicadores, Nómina y Ficha del colaborador."""
from flask import request

from app.seguridad import alcance_departamentos
from app.servicios import estadisticas_servicio
from app.servicios.periodo_servicio import a_fecha, nombre_periodo, periodo_de, ultimos_periodos


def periodo_y_alcance(db):
    """Lee de la URL ?periodo= y ?departamento=. Si no hay periodo usa el corte de la última fecha con datos."""
    ref_ini, _ = estadisticas_servicio.periodo_referencia(db)
    elegido = a_fecha(request.args.get("periodo", ""))
    ini, fin = periodo_de(elegido) if elegido else periodo_de(ref_ini)
    depto, departamentos, forzado = alcance_departamentos(db, request.args.get("departamento", type=int))
    periodos = ultimos_periodos(8, referencia=max(ref_ini, ini))
    return {"inicio": ini, "fin": fin, "nombre": nombre_periodo(ini, fin), "clave": ini.isoformat(),
            "depto": depto, "departamentos": departamentos, "solo_su_area": bool(forzado), "periodos": periodos}
