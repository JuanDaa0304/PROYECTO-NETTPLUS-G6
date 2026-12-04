"""Lógica de negocio de consultas e informes de asistencia.

RF-02-5/02-6/02-7 historial · RF-04-1 parte (resumen) diario · RN-10 atraso
Sprint 3: el atraso se mide contra el horario vigente del colaborador (RF-01-10) y las
ausencias o permisos aprobados justifican el día (RF-01-9).
"""
from datetime import date, datetime

from app.repositories import asistencia_repo, colaborador_repo, horario_repo, importacion_repo, novedad_repo
from app.services import parametros
from app.services.periodo import periodo_de


def _minutos(hora):
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


def minutos_atraso(primera_entrada, hora_inicio=None):
    """RN-10: atraso = entrada posterior a la hora de inicio del horario + tolerancia.
    Si el colaborador no tiene horario importado (RF-01-10) se usa la hora general configurada."""
    if not primera_entrada:
        return 0
    inicio = _minutos(hora_inicio or parametros.texto("hora_entrada_defecto"))
    diferencia = _minutos(primera_entrada) - inicio
    return diferencia if diferencia > parametros.entero("tolerancia_minutos") else 0


ETIQUETA_NOVEDAD = {"PERMISO": "Permiso", "AUSENCIA": "Ausencia", "VACACIONES": "Vacaciones"}


def parte_diario(db, fecha, id_departamento=None):
    filas = asistencia_repo.marcaciones_del_dia(db, fecha, id_departamento)
    horarios = horario_repo.vigentes_del_dia(db, fecha)
    novedades = novedad_repo.del_dia(db, fecha)
    detalle = []
    resumen = {"presentes": 0, "ausentes": 0, "atrasos": 0, "observados": 0, "justificados": 0}
    feriado = parametros.feriados(fecha, fecha).get(fecha)
    laborable = date.fromisoformat(fecha).isoweekday() in parametros.dias_laborables()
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
                         if horario else f"{parametros.texto('hora_entrada_defecto')} · General")
        texto_novedad = (f"{ETIQUETA_NOVEDAD.get(novedad['tipo_novedad'], novedad['tipo_novedad'].capitalize())} "
                         f"({novedad['estado_aprobacion'].lower()})" if novedad else "")
        detalle.append({**dict(f), "atraso": atraso, "estado": estado, "horario": texto_horario, "novedad": texto_novedad})
    return detalle, resumen


def indicadores_inicio(db):
    """Datos de la pantalla de inicio."""
    ultima_fecha = asistencia_repo.ultima_fecha(db)
    inicio_p, fin_p = periodo_de(date.today())
    datos = {
        "colaboradores": colaborador_repo.contar(db),
        "marcaciones": asistencia_repo.contar(db),
        "incidencias": importacion_repo.total_incidencias(db),
        "ultima_carga": importacion_repo.ultima(db),
        "ultima_fecha": ultima_fecha,
        "periodo": (inicio_p, fin_p),
        "por_dia": asistencia_repo.por_dia(db, 10),
        "resumen": None,
    }
    if ultima_fecha:
        _, datos["resumen"] = parte_diario(db, ultima_fecha)
    return datos


def formato_fecha_hora(texto):
    try:
        return datetime.strptime(texto[:16], "%Y-%m-%d %H:%M").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return texto or "—"


def formato_fecha(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return texto or "—"
