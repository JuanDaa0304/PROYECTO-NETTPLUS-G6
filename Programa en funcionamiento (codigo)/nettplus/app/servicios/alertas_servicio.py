"""SERVICIO · Reglas de las alertas (campanita y pantalla «Alertas»).

Compara las estadísticas del corte con los límites de «Parámetros y feriados»: faltas, atrasos, días
incompletos, horas extras, solicitudes pendientes y última carga fallida. Cada alerta tiene una clave:
si el usuario la marca como vista no vuelve a contar, salvo que el valor cambie.
"""
import hashlib
from datetime import date, timedelta

from app.modelos import alerta_modelo, auditoria_modelo, base_datos, colaborador_modelo, feriado_modelo, importacion_modelo, novedad_modelo, salida_modelo
from app.servicios import estadisticas_servicio, parametros_servicio
from app.servicios.periodo_servicio import nombre_periodo

NIVELES = {"alta": ("Alta", "mal", 0), "media": ("Media", "alerta", 1), "baja": ("Informativa", "info", 2)}

_CACHE = {}


def _huella(db, id_departamento):
    """Código que cambia cuando hay datos nuevos; sirve para no recalcular sin necesidad."""
    partes = [
        str(id_departamento), date.today().isoformat(),
        str(auditoria_modelo.ultimo_cambio(db)),  # todo cambio deja un evento: correcciones, turnos, aprobaciones...
        str(importacion_modelo.ultimo_id(db)),
        str(novedad_modelo.huella(db)),
        str(sorted(parametros_servicio.todos().items())),
        str(feriado_modelo.huella(db)),
        str(colaborador_modelo.contar(db)),
    ]
    return hashlib.md5("|".join(partes).encode()).hexdigest()


def calcular(db, id_departamento=None, incluir_cargas=True):
    """Arma la lista de alertas, de la más grave a la más leve."""
    clave_cache = (base_datos.ruta(db), _huella(db, id_departamento), incluir_cargas)
    if clave_cache in _CACHE:
        return _CACHE[clave_cache]

    ini, fin = estadisticas_servicio.periodo_referencia(db)
    periodo = nombre_periodo(ini, fin)
    ev = estadisticas_servicio.evaluar(db, ini, fin, id_departamento)
    u_faltas = parametros_servicio.entero("alerta_faltas")
    u_atrasos = parametros_servicio.entero("alerta_atrasos")
    u_incompletas = parametros_servicio.entero("alerta_incompletas")
    u_horas = parametros_servicio.entero("alerta_horas_extras")
    u_almuerzo = parametros_servicio.entero("alerta_almuerzo")
    u_dias = parametros_servicio.entero("alerta_dias_pendiente")

    alertas = []

    def agregar(tipo, nivel, colaborador, titulo, detalle, valor, enlace=None):
        """Agrega una alerta a la lista."""
        alertas.append({
            "clave": f"{tipo}:{colaborador['id_colaborador'] if colaborador else '-'}:{ini.isoformat()}:{valor}",
            "tipo": tipo, "nivel": nivel, "titulo": titulo, "detalle": detalle, "valor": valor,
            "id_colaborador": colaborador["id_colaborador"] if colaborador else None,
            "nombres": colaborador["nombres"] if colaborador else None,
            "departamento": colaborador["departamento"] if colaborador else None, "enlace": enlace,
        })

    for c in ev["colaboradores"]:
        t = c["totales"]
        if u_faltas and t["faltas"] >= u_faltas:
            dias = [estadisticas_servicio._a_date(f).strftime("%d/%m") for f, d in c["dias"].items() if d["estado"] == "falta"]
            agregar("faltas", "alta", c, f"{t['faltas']} faltas sin justificar",
                    f"Corte {periodo}: {', '.join(dias[:8])}{'…' if len(dias) > 8 else ''}", t["faltas"])
        if u_atrasos and t["atrasos"] >= u_atrasos:
            agregar("atrasos", "media", c, f"{t['atrasos']} atrasos en el corte",
                    f"{t['min_atraso']} minutos de atraso acumulados · puntualidad {t['puntualidad_pct']} %", t["atrasos"])
        if u_incompletas and t["incompletos"] >= u_incompletas:
            agregar("incompletas", "media", c, f"{t['incompletos']} días con marcación incompleta",
                    "Entrada sin salida o marcaciones repetidas: conviene revisarlas", t["incompletos"])
        if u_almuerzo and t["regresos_tarde"] >= u_almuerzo:
            agregar("almuerzo", "media", c, f"{t['regresos_tarde']} regresos tarde del almuerzo",
                    f"{t['min_regreso']} minutos acumulados en el corte", t["regresos_tarde"])
        if t["turnos_faltados"]:
            agregar("turnos", "media", c, f"{t['turnos_faltados']} turno(s) adicional(es) sin asistir",
                    "Tenía un turno asignado y no hay marcaciones en ese horario", t["turnos_faltados"])
        if t["dias_extra"]:
            agregar("sin_jornada", "baja", c, f"Marcó {t['dias_extra']} día(s) sin jornada asignada",
                    "Asígnale un turno si le correspondía trabajar, o decide sus horas extras", t["dias_extra"])
        if u_horas and t["horas_extras"] > u_horas:
            agregar("horas_extras", "baja", c, f"{t['horas_extras']:g} horas extras aprobadas",
                    f"Supera el límite configurado de {u_horas} horas en el corte", t["horas_extras"])

    for s in salida_modelo.con_marcas_posteriores(db, id_departamento):
        agregar("salida", "alta", s, "Marcó después de su salida",
                f"Salió el {estadisticas_servicio._a_date(s['fecha_salida']).strftime('%d/%m/%Y')} y tiene marcaciones hasta el "
                f"{estadisticas_servicio._a_date(s['ultima']).strftime('%d/%m/%Y')}: corrige la salida o revisa el reloj", s["dias"])

    # Solicitudes pendientes desde hace varios días
    limite = (date.today() - timedelta(days=u_dias)).isoformat()
    for n in novedad_modelo.pendientes_antiguas(db, limite, id_departamento):
        dias = (date.today() - date.fromisoformat(n["fecha_inicio"])).days
        tipo = estadisticas_servicio.ETIQUETA_NOVEDAD.get(n["tipo_novedad"], n["tipo_novedad"]).lower()
        alertas.append({
            "clave": f"pendiente:{n['id_novedad']}", "tipo": "pendiente", "nivel": "baja",
            "titulo": f"Solicitud de {tipo} pendiente", "detalle": f"Desde el {estadisticas_servicio._a_date(n['fecha_inicio']).strftime('%d/%m/%Y')} ({dias} días sin respuesta)",
            "valor": dias, "id_colaborador": n["id_colaborador"], "nombres": n["nombres"],
            "departamento": n["departamento"], "enlace": None,
        })

    if incluir_cargas:
        ultima = importacion_modelo.ultima(db)
        if ultima and ultima["resultado"] == "FALLIDA":
            alertas.append({
                "clave": f"carga:{ultima['id_importacion']}", "tipo": "carga", "nivel": "alta",
                "titulo": "La última carga falló", "detalle": f"{ultima['nombre_archivo']} · revisa el motivo en el registro de cargas",
                "valor": ultima["id_importacion"], "id_colaborador": None, "nombres": None, "departamento": None,
                "enlace": ("importacion.detalle", {"id_importacion": ultima["id_importacion"]}),
            })

    alertas.sort(key=lambda a: (NIVELES[a["nivel"]][2], -float(a["valor"] or 0)))
    resultado = {"periodo": periodo, "alertas": alertas}
    if len(_CACHE) > 50:
        _CACHE.clear()
    _CACHE[clave_cache] = resultado
    return resultado


def marcar_vistas(db, id_usuario, claves):
    """Guarda las alertas que el usuario ya vio."""
    alerta_modelo.marcar_vistas(db, id_usuario, claves)
    db.commit()


def resumen_para(db, id_usuario, id_departamento, incluir_cargas):
    """Alertas de un usuario, con cuántas no ha visto (número de la campanita)."""
    datos = calcular(db, id_departamento, incluir_cargas)
    ya_vistas = alerta_modelo.vistas(db, id_usuario)
    lista = [{**a, "vista": a["clave"] in ya_vistas} for a in datos["alertas"]]
    return {"periodo": datos["periodo"], "alertas": lista, "nuevas": sum(1 for a in lista if not a["vista"])}
