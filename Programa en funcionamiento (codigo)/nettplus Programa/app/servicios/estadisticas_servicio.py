"""SERVICIO · Estadísticas de asistencia. Es el motor de cálculo del sistema.

La función principal es evaluar(): para cada colaborador y cada día decide si llegó a tiempo, con
atraso, faltó, está justificado o su marcación quedó incompleta. Las demás resumen ese resultado.
La usan Inicio, Personal, Ficha, Indicadores, Nómina y Alertas.

Solo se evalúan los días laborables, que no son feriado y que ya tienen marcaciones cargadas; así un
día sin archivo cargado no aparece como falta.
"""
from collections import defaultdict
from datetime import date, timedelta

from app.modelos import asistencia_modelo, colaborador_modelo, horario_modelo, novedad_modelo
from app.servicios import parametros_servicio
from app.servicios.periodo_servicio import nombre_periodo, periodo_anterior, periodo_de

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
    """«08:30» -> 510 minutos."""
    h, m = hora.split(":")[:2]
    return int(h) * 60 + int(m)


def _rango(desde, hasta):
    """Recorre los días entre dos fechas."""
    d = desde
    while d <= hasta:
        yield d
        d += timedelta(days=1)


def _iso(x):
    """Fecha -> texto AAAA-MM-DD."""
    return x.isoformat() if isinstance(x, date) else x


def _a_date(x):
    """Texto -> fecha."""
    return x if isinstance(x, date) else date.fromisoformat(x)


def dias_con_datos(db, desde, hasta):
    """Días del rango que tienen marcaciones cargadas."""
    return asistencia_modelo.fechas_con_datos(db, _iso(desde), _iso(hasta))


def periodo_referencia(db):
    """Periodo de corte de la última fecha con marcaciones (o el actual si no hay datos)."""
    ultima = asistencia_modelo.ultima_fecha(db)
    return periodo_de(date.fromisoformat(ultima) if ultima else date.today())


def evaluar(db, desde, hasta, id_departamento=None, id_colaborador=None):
    """Evalúa a los colaboradores activos entre dos fechas. Pasos:
      1. clasifica cada fecha (laborable, feriado, no laborable o sin datos),
      2. trae colaboradores, marcaciones, horarios y solicitudes de la base,
      3. decide el estado de cada persona en cada día,
      4. suma los totales y porcentajes.

    Devuelve: fechas, tipo_dia, feriados y colaboradores (cada uno con sus días y totales).
    """
    desde, hasta = _a_date(desde), _a_date(hasta)
    tolerancia = parametros_servicio.entero("tolerancia_minutos")
    hora_defecto = parametros_servicio.texto("hora_entrada_defecto")
    laborables = parametros_servicio.dias_laborables()
    feriados = parametros_servicio.feriados(desde, hasta)
    con_datos = dias_con_datos(db, desde, hasta)

    # PASO 1 · Clasificar cada fecha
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

    # PASO 2 · Traer los datos de la base: colaboradores, marcaciones, horarios y solicitudes
    colaboradores = colaborador_modelo.activos(db, id_departamento, id_colaborador)
    ids = [c["id_colaborador"] for c in colaboradores]
    if not ids:
        return {"desde": desde, "hasta": hasta, "fechas": fechas, "tipo_dia": tipo_dia, "feriados": feriados,
                "colaboradores": []}

    # Marcaciones agrupadas por colaborador y día
    marcas = {}
    for f in asistencia_modelo.marcas_por_dia(db, ids, desde.isoformat(), hasta.isoformat()):
        marcas[(f["id_colaborador"], f["fecha"])] = f

    # Horarios que se cruzan con el rango (el que empezó a regir más tarde prevalece)
    horarios = defaultdict(list)
    for h in horario_modelo.del_rango(db, ids, desde.isoformat(), hasta.isoformat()):
        horarios[h["id_colaborador"]].append(h)

    # Novedades (permisos, ausencias, vacaciones) y horas extras aprobadas
    novedades = defaultdict(list)
    horas_extras = defaultdict(float)
    pendientes = defaultdict(int)
    for n in novedad_modelo.del_rango(db, ids, desde.isoformat(), hasta.isoformat()):
        if n["estado_aprobacion"] == "PENDIENTE":
            pendientes[n["id_colaborador"]] += 1
        if n["tipo_novedad"] == "HORAS EXTRAS":
            if n["estado_aprobacion"] == "APROBADO":
                horas_extras[n["id_colaborador"]] += n["horas"] or 0
        else:
            novedades[n["id_colaborador"]].append(n)

    # PASO 3 · Decidir el estado de cada persona en cada día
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
            # PASO 4 · Sumar los totales de la persona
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
    """Suma los resultados de todos los colaboradores."""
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
    """Asistencia y puntualidad de cada día (gráfico de líneas)."""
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
    """Atrasos y faltas por departamento."""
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
    """Los más puntuales y los que tienen más atrasos y faltas."""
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
    """Compara un corte con el anterior (flechas de las tarjetas)."""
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
    """Resultados de los últimos cortes (gráfico de evolución)."""
    ini, fin = periodo_referencia(db)
    serie = []
    for _ in range(cantidad):
        t = totales(evaluar(db, ini, fin, id_departamento))
        if t["evaluados"]:
            serie.append({"periodo": nombre_periodo(ini, fin), "inicio": ini.isoformat(), **t})
        ini, fin = periodo_anterior(ini)
    return serie[::-1]


def semanas(desde, hasta):
    """Ordena los días en semanas para dibujar el calendario de la ficha."""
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
