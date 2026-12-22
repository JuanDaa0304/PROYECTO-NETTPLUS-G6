"""SERVICIO · Parte diario y cálculo del atraso (RF-04-1, RN-10)."""
from datetime import date, datetime

from app.modelos import asistencia_modelo, colaborador_modelo, importacion_modelo
from app.servicios import parametros_servicio
from app.servicios.periodo_servicio import periodo_de


def _minutos(hora):
    """«08:30» -> 510 minutos."""
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


def minutos_atraso(primera_entrada, hora_inicio=None):
    """RN-10: minutos de atraso de una entrada, contra su horario más la tolerancia.
    Sin horario importado se usa la hora general de «Parámetros».
    """
    if not primera_entrada:
        return 0
    inicio = _minutos(hora_inicio or parametros_servicio.texto("hora_entrada_defecto"))
    diferencia = _minutos(primera_entrada) - inicio
    return diferencia if diferencia > parametros_servicio.entero("tolerancia_minutos") else 0


ESTADO_PARTE = {"a_tiempo": "A tiempo", "atraso": "Atraso", "falta": "Sin marcación", "justificado": "Justificado",
                "incompleto": "Revisar", "feriado": "Feriado", "no_laborable": "No laborable", "sin_datos": "Sin datos",
                "extra": "Sin jornada", "fuera": "Fuera de la empresa"}


def parte_diario(db, fecha, id_departamento=None):
    """RF-04-1. Usa el mismo cálculo que los indicadores (estadisticas_servicio), así siempre coinciden."""
    from app.servicios import estadisticas_servicio
    ev = estadisticas_servicio.evaluar(db, fecha, fecha, id_departamento)
    resumen = {"presentes": 0, "ausentes": 0, "atrasos": 0, "observados": 0, "justificados": 0, "regresos": 0,
               "feriado": ev["feriados"].get(fecha),
               "laborable": date.fromisoformat(fecha).isoweekday() in parametros_servicio.dias_laborables()}
    detalle = []
    for c in sorted(ev["colaboradores"], key=lambda x: (x["departamento"] or "", x["nombres"])):
        d = c["dias"][fecha]
        e = d["estado"]
        resumen["presentes"] += 1 if d["marcas"] else 0
        resumen["regresos"] += 1 if d.get("regreso_tarde") else 0
        clave = {"falta": "ausentes", "atraso": "atrasos", "incompleto": "observados", "justificado": "justificados"}.get(e)
        if clave:
            resumen[clave] += 1
        detalle.append({"id_colaborador": c["id_colaborador"], "nombres": c["nombres"], "departamento": c["departamento"],
                        "primera_entrada": d.get("entrada"), "ultima_salida": d.get("salida"), "marcaciones": d["marcas"],
                        "atraso": d.get("atraso") or 0, "regreso": d.get("regreso"), "regreso_tarde": d.get("regreso_tarde") or 0,
                        "horas": d.get("horas"), "extra": d.get("extra"), "estado": ESTADO_PARTE[e], "clave": e,
                        "horario": d["horario"], "novedad": d.get("novedad") or "", "solicitud": d.get("solicitud"), "detalle": d.get("detalle") or ""})
    return detalle, resumen


def indicadores_inicio(db):
    """Datos generales de la pantalla de Inicio."""
    ultima_fecha = asistencia_modelo.ultima_fecha(db)
    inicio_p, fin_p = periodo_de(date.today())
    datos = {
        "colaboradores": colaborador_modelo.contar(db),
        "marcaciones": asistencia_modelo.contar(db),
        "incidencias": importacion_modelo.total_incidencias(db),
        "ultima_carga": importacion_modelo.ultima(db),
        "ultima_fecha": ultima_fecha,
        "periodo": (inicio_p, fin_p),
        "por_dia": asistencia_modelo.por_dia(db, 10),
        "resumen": None,
    }
    if ultima_fecha:
        _, datos["resumen"] = parte_diario(db, ultima_fecha)
    return datos


def formato_fecha_hora(texto):
    """2026-11-03 08:15 -> 03/11/2026 08:15."""
    try:
        return datetime.strptime(texto[:16], "%Y-%m-%d %H:%M").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return texto or "—"


def formato_fecha(texto):
    """2026-11-03 -> 03/11/2026."""
    try:
        return datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return texto or "—"
