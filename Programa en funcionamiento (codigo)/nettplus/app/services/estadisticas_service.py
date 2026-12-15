"""Estadísticas de asistencia por colaborador y por día.

Toma lo que ya está en la base (marcaciones, horarios, permisos/ausencias/horas extras, feriados y
parámetros) y calcula automáticamente, para cada colaborador y cada día de un rango:
  - si llegó a tiempo o con atraso (según su horario vigente y la tolerancia, RN-10),
  - si faltó, si la falta está justificada por una solicitud aprobada (RF-01-9),
  - si la marcación quedó incompleta (entrada sin salida, RF-01-6),
  - las horas trabajadas y las horas extras aprobadas.

Lo usan la ficha del colaborador, el mapa de calor, el ranking, la comparación de periodos,
las alertas, el resumen de nómina y el panel de inicio.

Solo se evalúan los días laborables (parámetro dias_laborables), que no son feriado y para los que
ya se cargaron marcaciones; así un día sin archivo cargado no aparece como falta.
"""
from collections import defaultdict
from datetime import date, timedelta

from app.services import parametros
from app.services.periodo import nombre_periodo, periodo_anterior, periodo_de

ESTADOS = {
    "a_tiempo": ("A tiempo", "bien"),
    "atraso": ("Atraso", "alerta"),
    "falta": ("Falta", "mal"),
    "justificado": ("Justificado", "info"),
    "incompleto": ("Incompleta", "revisar"),
    "feriado": ("Feriado", "neutro"),
    "no_laborable": ("No laborable", "neutro"),
    "sin_datos": ("Sin datos cargados", "vacio"),
}
EVALUADOS = ("a_tiempo", "atraso", "falta", "justificado", "incompleto")
ETIQUETA_NOVEDAD = {"PERMISO": "Permiso", "AUSENCIA": "Ausencia", "VACACIONES": "Vacaciones", "HORAS EXTRAS": "Horas extras"}


def _min(hora):
    h, m = hora.split(":")[:2]
    return int(h) * 60 + int(m)


def _rango(desde, hasta):
    d = desde
    while d <= hasta:
        yield d
        d += timedelta(days=1)


def _iso(x):
    return x.isoformat() if isinstance(x, date) else x


def _a_date(x):
    return x if isinstance(x, date) else date.fromisoformat(x)


def dias_con_datos(db, desde, hasta):
    return {f[0] for f in db.execute("SELECT DISTINCT fecha FROM marcaciones_vigentes WHERE fecha BETWEEN ? AND ?",
                                     (_iso(desde), _iso(hasta)))}


def periodo_referencia(db):
    """Periodo de corte de la última fecha con marcaciones (o el actual si aún no hay datos)."""
    ultima = db.execute("SELECT MAX(fecha) FROM marcaciones_vigentes").fetchone()[0]
    return periodo_de(date.fromisoformat(ultima) if ultima else date.today())


def evaluar(db, desde, hasta, id_departamento=None, id_colaborador=None):
    """Evalúa a los colaboradores activos en el rango. Devuelve un diccionario con:
       fechas: [fecha_iso], tipo_dia: {fecha: 'laborable'|'feriado'|'no_laborable'|'sin_datos'},
       feriados: {fecha: descripcion}, colaboradores: [ {datos, dias: {fecha: celda}, totales} ]"""
    desde, hasta = _a_date(desde), _a_date(hasta)
    tolerancia = parametros.entero("tolerancia_minutos")
    hora_defecto = parametros.texto("hora_entrada_defecto")
    laborables = parametros.dias_laborables()
    feriados = parametros.feriados(desde, hasta)
    con_datos = dias_con_datos(db, desde, hasta)

    fechas, tipo_dia = [], {}
    for d in _rango(desde, hasta):
        f = d.isoformat()
        fechas.append(f)
        if f in feriados:
            tipo_dia[f] = "feriado"
        elif d.isoweekday() not in laborables:
            tipo_dia[f] = "no_laborable"
        elif f not in con_datos:
            tipo_dia[f] = "sin_datos"
        else:
            tipo_dia[f] = "laborable"

    # Colaboradores dentro del alcance
    sql = ("SELECT c.id_colaborador, c.nombres, c.id_departamento, d.nombre AS departamento FROM colaboradores c "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento WHERE c.estado_laboral = 'ACTIVO'")
    params = []
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    if id_colaborador:
        sql += " AND c.id_colaborador = ?"; params.append(id_colaborador)
    colaboradores = db.execute(sql + " ORDER BY c.nombres", params).fetchall()
    ids = [c["id_colaborador"] for c in colaboradores]
    if not ids:
        return {"desde": desde, "hasta": hasta, "fechas": fechas, "tipo_dia": tipo_dia, "feriados": feriados,
                "colaboradores": []}
    marcas_ids = ",".join("?" * len(ids))

    # Marcaciones agrupadas por colaborador y día
    marcas = {}
    for f in db.execute(
            "SELECT id_colaborador, fecha, "
            " MIN(CASE WHEN tipo_marcacion = 'Entrada' THEN hora_marcacion END) AS entrada, "
            " MAX(CASE WHEN tipo_marcacion = 'Salida' THEN hora_marcacion END) AS salida, "
            " COUNT(*) AS total, GROUP_CONCAT(tipo_marcacion, '|') AS tipos "
            f"FROM marcaciones_vigentes WHERE fecha BETWEEN ? AND ? AND id_colaborador IN ({marcas_ids}) "
            "GROUP BY id_colaborador, fecha", [desde.isoformat(), hasta.isoformat()] + ids):
        marcas[(f["id_colaborador"], f["fecha"])] = f

    # Horarios que se cruzan con el rango (el que empezó a regir más tarde prevalece)
    horarios = defaultdict(list)
    for h in db.execute(
            f"SELECT * FROM horarios WHERE id_colaborador IN ({marcas_ids}) AND fecha_inicio_vigencia <= ? "
            "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= ?) ORDER BY fecha_inicio_vigencia, id_horario",
            ids + [hasta.isoformat(), desde.isoformat()]):
        horarios[h["id_colaborador"]].append(h)

    # Novedades (permisos, ausencias, vacaciones) y horas extras aprobadas
    novedades = defaultdict(list)
    horas_extras = defaultdict(float)
    pendientes = defaultdict(int)
    for n in db.execute(
            f"SELECT * FROM novedades WHERE id_colaborador IN ({marcas_ids}) AND fecha_inicio <= ? AND fecha_fin >= ?",
            ids + [hasta.isoformat(), desde.isoformat()]):
        if n["estado_aprobacion"] == "PENDIENTE":
            pendientes[n["id_colaborador"]] += 1
        if n["tipo_novedad"] == "HORAS EXTRAS":
            if n["estado_aprobacion"] == "APROBADO":
                horas_extras[n["id_colaborador"]] += n["horas"] or 0
        else:
            novedades[n["id_colaborador"]].append(n)

    salida = []
    for c in colaboradores:
        idc = c["id_colaborador"]
        dias = {}
        t = {"evaluados": 0, "a_tiempo": 0, "atrasos": 0, "min_atraso": 0, "faltas": 0, "justificados": 0,
             "incompletos": 0, "horas_trabajadas": 0.0, "dias_con_horas": 0, "asistidos": 0}
        for f in fechas:
            tipo = tipo_dia[f]
            if tipo != "laborable":
                dias[f] = {"estado": tipo, "detalle": feriados.get(f, "")}
                continue
            m = marcas.get((idc, f))
            horario = None
            for h in horarios[idc]:
                if h["fecha_inicio_vigencia"] <= f and (h["fecha_fin_vigencia"] is None or h["fecha_fin_vigencia"] >= f):
                    horario = h
            inicio = horario["hora_inicio"] if horario else hora_defecto
            nov = None
            for n in novedades[idc]:
                if n["fecha_inicio"] <= f <= n["fecha_fin"]:
                    if nov is None or (n["estado_aprobacion"] == "APROBADO" and nov["estado_aprobacion"] != "APROBADO"):
                        nov = n
            aprobada = nov is not None and nov["estado_aprobacion"] == "APROBADO"
            celda = {"entrada": None, "salida": None, "atraso": 0, "horas": None,
                     "horario": f"{inicio}" + (f"–{horario['hora_fin']}" if horario else " (general)"),
                     "novedad": (f"{ETIQUETA_NOVEDAD.get(nov['tipo_novedad'], nov['tipo_novedad'])} "
                                 f"({nov['estado_aprobacion'].lower()})") if nov else ""}
            if m is None or m["total"] == 0:
                celda["estado"] = "justificado" if aprobada else "falta"
            else:
                celda["entrada"], celda["salida"] = m["entrada"], m["salida"]
                if m["entrada"]:
                    dif = _min(m["entrada"]) - _min(inicio)
                    celda["atraso"] = dif if dif > tolerancia else 0
                if m["entrada"] and m["salida"] and m["salida"] > m["entrada"]:
                    celda["horas"] = round((_min(m["salida"]) - _min(m["entrada"])) / 60, 2)
                if m["total"] % 2 == 1 or not m["entrada"]:
                    celda["estado"] = "incompleto"
                elif celda["atraso"] and aprobada and nov["tipo_novedad"] == "PERMISO":
                    celda["estado"] = "justificado"
                elif celda["atraso"]:
                    celda["estado"] = "atraso"
                else:
                    celda["estado"] = "a_tiempo"
            dias[f] = celda
            # totales
            t["evaluados"] += 1
            if celda["entrada"] or celda["salida"]:
                t["asistidos"] += 1
            e = celda["estado"]
            if e == "a_tiempo":
                t["a_tiempo"] += 1
            elif e == "atraso":
                t["atrasos"] += 1
                t["min_atraso"] += celda["atraso"]
            elif e == "falta":
                t["faltas"] += 1
            elif e == "justificado":
                t["justificados"] += 1
            elif e == "incompleto":
                t["incompletos"] += 1
            if celda["horas"]:
                t["horas_trabajadas"] += celda["horas"]
                t["dias_con_horas"] += 1
        t["horas_extras"] = round(horas_extras[idc], 2)
        t["pendientes"] = pendientes[idc]
        t["asistencia_pct"] = round((t["evaluados"] - t["faltas"]) * 100 / t["evaluados"]) if t["evaluados"] else None
        con_entrada = t["a_tiempo"] + t["atrasos"]
        t["puntualidad_pct"] = round(t["a_tiempo"] * 100 / con_entrada) if con_entrada else None
        t["horas_trabajadas"] = round(t["horas_trabajadas"], 1)
        t["horas_promedio"] = round(t["horas_trabajadas"] / t["dias_con_horas"], 1) if t["dias_con_horas"] else None
        salida.append({**dict(c), "dias": dias, "totales": t})

    return {"desde": desde, "hasta": hasta, "fechas": fechas, "tipo_dia": tipo_dia, "feriados": feriados,
            "colaboradores": salida}


def totales(ev):
    """Suma de todos los colaboradores evaluados."""
    t = {"colaboradores": len(ev["colaboradores"]), "evaluados": 0, "a_tiempo": 0, "atrasos": 0, "min_atraso": 0,
         "faltas": 0, "justificados": 0, "incompletos": 0, "horas_extras": 0.0, "pendientes": 0}
    for c in ev["colaboradores"]:
        for k in t:
            if k != "colaboradores":
                t[k] += c["totales"][k]
    t["horas_extras"] = round(t["horas_extras"], 1)
    t["asistencia_pct"] = round((t["evaluados"] - t["faltas"]) * 100 / t["evaluados"]) if t["evaluados"] else None
    con_entrada = t["a_tiempo"] + t["atrasos"]
    t["puntualidad_pct"] = round(t["a_tiempo"] * 100 / con_entrada) if con_entrada else None
    t["dias_evaluados"] = sum(1 for v in ev["tipo_dia"].values() if v == "laborable")
    return t


def por_dia(ev):
    """Serie diaria (solo días laborables con datos): asistencia y puntualidad del grupo."""
    serie = []
    for f in ev["fechas"]:
        if ev["tipo_dia"][f] != "laborable":
            continue
        cuenta = defaultdict(int)
        for c in ev["colaboradores"]:
            cuenta[c["dias"][f]["estado"]] += 1
        evaluados = sum(cuenta[e] for e in EVALUADOS)
        con_entrada = cuenta["a_tiempo"] + cuenta["atraso"]
        serie.append({"fecha": f, **{e: cuenta[e] for e in EVALUADOS},
                      "asistencia_pct": round((evaluados - cuenta["falta"]) * 100 / evaluados) if evaluados else 0,
                      "puntualidad_pct": round(cuenta["a_tiempo"] * 100 / con_entrada) if con_entrada else 0})
    return serie


def por_departamento(ev):
    grupos = defaultdict(lambda: {"colaboradores": 0, "atrasos": 0, "faltas": 0, "a_tiempo": 0, "evaluados": 0,
                                  "min_atraso": 0})
    for c in ev["colaboradores"]:
        g = grupos[c["departamento"] or "Sin departamento"]
        g["colaboradores"] += 1
        for k in ("atrasos", "faltas", "a_tiempo", "evaluados", "min_atraso"):
            g[k] += c["totales"][k]
    salida = []
    for nombre, g in grupos.items():
        con_entrada = g["a_tiempo"] + g["atrasos"]
        salida.append({"departamento": nombre, **g,
                       "puntualidad_pct": round(g["a_tiempo"] * 100 / con_entrada) if con_entrada else None,
                       "asistencia_pct": round((g["evaluados"] - g["faltas"]) * 100 / g["evaluados"]) if g["evaluados"] else None})
    return sorted(salida, key=lambda x: (-(x["atrasos"] + x["faltas"]), x["departamento"]))


def ranking(ev, cantidad=5):
    """Los más puntuales y los que más atrasos y faltas tienen."""
    con_datos = [c for c in ev["colaboradores"] if c["totales"]["evaluados"]]
    puntuales = sorted([c for c in con_datos if c["totales"]["puntualidad_pct"] is not None],
                       key=lambda c: (-c["totales"]["puntualidad_pct"], -c["totales"]["a_tiempo"], c["totales"]["min_atraso"],
                                      c["nombres"]))[:cantidad]
    atrasados = sorted([c for c in con_datos if c["totales"]["atrasos"]],
                       key=lambda c: (-c["totales"]["atrasos"], -c["totales"]["min_atraso"], c["nombres"]))[:cantidad]
    faltones = sorted([c for c in con_datos if c["totales"]["faltas"]],
                      key=lambda c: (-c["totales"]["faltas"], c["nombres"]))[:cantidad]
    return {"puntuales": puntuales, "atrasos": atrasados, "faltas": faltones}


def comparar_periodos(db, inicio, id_departamento=None):
    """Totales del periodo que empieza en `inicio` y del anterior, con la diferencia."""
    ini, fin = periodo_de(inicio)
    a_ini, a_fin = periodo_anterior(ini)
    actual = totales(evaluar(db, ini, fin, id_departamento))
    anterior = totales(evaluar(db, a_ini, a_fin, id_departamento))
    delta = {}
    for k in ("asistencia_pct", "puntualidad_pct", "atrasos", "faltas", "horas_extras", "incompletos", "justificados"):
        if actual.get(k) is not None and anterior.get(k) is not None and anterior["evaluados"]:
            delta[k] = round(actual[k] - anterior[k], 1)
        else:
            delta[k] = None
    return {"actual": actual, "anterior": anterior, "delta": delta,
            "nombre_actual": nombre_periodo(ini, fin), "nombre_anterior": nombre_periodo(a_ini, a_fin)}


def tendencia_periodos(db, cantidad=6, id_departamento=None):
    """Indicadores de los últimos periodos de corte que tienen datos (del más antiguo al más reciente)."""
    ini, fin = periodo_referencia(db)
    serie = []
    for _ in range(cantidad):
        t = totales(evaluar(db, ini, fin, id_departamento))
        if t["evaluados"]:
            serie.append({"periodo": nombre_periodo(ini, fin), "inicio": ini.isoformat(), **t})
        ini, fin = periodo_anterior(ini)
    return serie[::-1]


def semanas(desde, hasta):
    """Rejilla de calendario (semanas de lunes a domingo) para el rango: [[fecha_iso o None]*7]."""
    desde, hasta = _a_date(desde), _a_date(hasta)
    inicio = desde - timedelta(days=desde.isoweekday() - 1)
    filas, semana = [], []
    d = inicio
    while d <= hasta or len(semana) % 7:
        semana.append(d.isoformat() if desde <= d <= hasta else None)
        if len(semana) == 7:
            filas.append(semana)
            semana = []
        d += timedelta(days=1)
    return filas
