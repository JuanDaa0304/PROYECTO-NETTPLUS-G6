"""SERVICIO · Parte diario y cálculo del atraso (RF-04-1, RN-10)."""
from datetime import date, datetime

from app.modelos import asistencia_modelo, colaborador_modelo, horario_modelo, importacion_modelo, novedad_modelo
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


ETIQUETA_NOVEDAD = {"PERMISO": "Permiso", "AUSENCIA": "Ausencia", "VACACIONES": "Vacaciones"}


def parte_diario(db, fecha, id_departamento=None):
    """Estado de cada colaborador en una fecha (a tiempo, atraso, sin marcación...) y los totales del día."""
    filas = asistencia_modelo.marcaciones_del_dia(db, fecha, id_departamento)
    horarios = horario_modelo.vigentes_del_dia(db, fecha)
    novedades = novedad_modelo.del_dia(db, fecha)
    detalle = []
    resumen = {"presentes": 0, "ausentes": 0, "atrasos": 0, "observados": 0, "justificados": 0}
    feriado = parametros_servicio.feriados(fecha, fecha).get(fecha)
    laborable = date.fromisoformat(fecha).isoweekday() in parametros_servicio.dias_laborables()
    resumen["feriado"] = feriado
    resumen["laborable"] = laborable
    for f in filas:
        horario = horarios.get(f["id_colaborador"])
        novedad = novedades.get(f["id_colaborador"])
        aprobada = novedad is not None and novedad["estado_aprobacion"] == "APROBADO"
        atraso = minutos_atraso(f["primera_entrada"], horario["hora_inicio"] if horario else None)
        if f["marcaciones"] == 0 and (feriado or not laborable):
            estado = "Feriado" if feriado else "No laborable"
        elif f["marcaciones"] == 0:
            if aprobada:  # RF-01-9: ausencia, permiso o vacaciones aprobados
                estado = "Justificado"
                resumen["justificados"] += 1
            else:
                estado = "Sin marcación"
                resumen["ausentes"] += 1
        elif f["marcaciones"] % 2 == 1:
            estado = "Revisar"
            resumen["observados"] += 1
            resumen["presentes"] += 1
        elif atraso and aprobada and novedad["tipo_novedad"] == "PERMISO":
            estado = "Justificado"  # llegó tarde con permiso aprobado
            resumen["justificados"] += 1
            resumen["presentes"] += 1
        elif atraso:
            estado = "Atraso"
            resumen["atrasos"] += 1
            resumen["presentes"] += 1
        else:
            estado = "A tiempo"
            resumen["presentes"] += 1
        texto_horario = (f"{horario['hora_inicio']}–{horario['hora_fin']} · {horario['tipo_horario'].capitalize()}"
                         if horario else f"{parametros_servicio.texto('hora_entrada_defecto')} · General")
        texto_novedad = (f"{ETIQUETA_NOVEDAD.get(novedad['tipo_novedad'], novedad['tipo_novedad'].capitalize())} "
                         f"({novedad['estado_aprobacion'].lower()})" if novedad else "")
        detalle.append({**dict(f), "atraso": atraso, "estado": estado, "horario": texto_horario, "novedad": texto_novedad})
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
