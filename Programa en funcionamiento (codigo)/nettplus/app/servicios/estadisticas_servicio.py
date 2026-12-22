"""SERVICIO · Estadísticas de asistencia. Es el motor de cálculo del sistema.

La función principal es evaluar(): para cada colaborador y cada día decide si llegó a tiempo, con
atraso, faltó, está justificado o su marcación quedó incompleta. Las demás resumen ese resultado.
La usan Inicio, Personal, Ficha, Indicadores, Nómina y Alertas.

Cada día se compara con la jornada de la persona: su turno u horario vigente o, si no tiene, el horario
general en los días laborables. Los feriados y los días sin marcaciones cargadas no cuentan como falta.
"""
from collections import defaultdict
from datetime import date, timedelta

from app.modelos import asistencia_modelo, colaborador_modelo, horario_modelo, novedad_modelo, salida_modelo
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
    "extra": ("Asistió sin jornada", "info"),
    "fuera": ("Fuera de la empresa", "vacio"),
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


def _dias_de(horario):
    return {int(x) for x in horario["dias"].split(",")} if horario["dias"] else None


def _jornada(h, regreso_defecto):
    """Datos de un horario o turno. El importado de Excel no trae almuerzo: usa la hora general de regreso."""
    return {"inicio": _min(h["hora_inicio"]), "fin": _min(h["hora_fin"]),
            "regreso": (_min(h["regreso_almuerzo"]) if h["regreso_almuerzo"] else None) if h["id_turno"] else regreso_defecto,
            "texto": f"{h['hora_inicio']}–{h['hora_fin']} · {h['nombre_turno'] or h['tipo_horario'].capitalize()}"}


def jornadas_del_dia(vigentes, dia, laborables, general, regreso_defecto):
    """Qué jornada le toca a la persona ese día: (principal o None, [turnos que se suman]).
    El horario que empezó a regir más tarde reemplaza a los anteriores; un turno adicional se suma."""
    base = None
    for h in vigentes:
        if not h["adicional"]:
            base = h
    if base is None:
        principal = general if dia.isoweekday() in laborables else None
    else:
        dias = _dias_de(base) or laborables
        principal = _jornada(base, regreso_defecto) if dia.isoweekday() in dias else None
    adicionales = [_jornada(h, regreso_defecto) for h in vigentes
                   if h["adicional"] and dia.isoweekday() in (_dias_de(h) or laborables)]
    adicionales.sort(key=lambda j: j["inicio"])
    if principal is None and adicionales:
        principal = adicionales.pop(0)
    return principal, adicionales


def minutos_trabajados(marcas):
    """Suma cada tramo Entrada → Salida: el almuerzo no cuenta porque queda entre una salida y una entrada."""
    total, abierta = 0, None
    for hora, tipo in marcas:
        if tipo == "Entrada":
            abierta = _min(hora) if abierta is None else abierta
        elif abierta is not None:
            total += _min(hora) - abierta
            abierta = None
    return total


def _hm(minutos):
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


VENTANA_TURNO = 120     # minutos antes del turno adicional en que una entrada ya pertenece a ese turno
VENTANA_ALMUERZO = 180  # minutos alrededor de la hora de regreso en que una entrada es el regreso del almuerzo


def evaluar_dia(marcas, principal, adicionales, novedad, tolerancia, minimo_extra):
    """Evalúa las marcaciones [(hora, tipo)] de un día contra su jornada. No conoce los días anteriores:
    el límite de días de tolerancia lo aplica evaluar()."""
    entradas = [h for h, t in marcas if t == "Entrada"]
    salidas = [h for h, t in marcas if t == "Salida"]
    aprobada = novedad is not None and novedad["estado_aprobacion"] == "APROBADO"
    con_permiso = aprobada and novedad["tipo_novedad"] == "PERMISO"
    trabajados = minutos_trabajados(marcas)
    celda = {"entrada": entradas[0] if entradas else None, "salida": salidas[-1] if salidas else None,
             "marcas": len(marcas), "atraso": 0, "tolerado": 0, "por_tolerancia": False,
             "horas": round(trabajados / 60, 2) if trabajados else None,
             "regreso": None, "regreso_tarde": 0, "entrada_turno": None, "atraso_turno": 0, "turnos_faltados": 0,
             "extra": None, "detalle": "",
             "horario": " + ".join(j["texto"] for j in [principal] + adicionales) if principal else "Sin jornada",
             "novedad": (f"{ETIQUETA_NOVEDAD.get(novedad['tipo_novedad'], novedad['tipo_novedad'])} "
                         f"({novedad['estado_aprobacion'].lower()})") if novedad else "",
             "solicitud": {"id": novedad["id_novedad"], "por_revisar": novedad["estado_aprobacion"] != "PENDIENTE"
                           and novedad["estado_revision"] == "SIN REVISAR"} if novedad else None}
    if not marcas:
        celda["estado"] = "justificado" if aprobada else "falta"
        celda["turnos_faltados"] = 0 if aprobada else len(adicionales)
        return celda
    completo = len(marcas) % 2 == 0 and bool(entradas)

    # Marcó, pero ese día no tenía jornada (fin de semana o feriado): todo lo trabajado se propone como extra
    if principal is None:
        celda["estado"] = "extra"
        if completo and trabajados >= minimo_extra:
            celda["extra"] = {"inicio": celda["entrada"], "fin": celda["salida"], "horas": celda["horas"]}
        return celda

    entrada = _min(entradas[0]) if entradas else None
    solo_turno = bool(adicionales and entrada is not None and entrada >= adicionales[0]["inicio"] - VENTANA_TURNO
                      and entrada >= principal["fin"] - VENTANA_TURNO)
    if entrada is not None and not solo_turno:
        tarde = entrada - principal["inicio"]
        if tarde > tolerancia:
            celda["atraso"] = tarde
        elif tarde > 0 and not con_permiso:
            celda["tolerado"] = tarde

    # Regreso del almuerzo: primera entrada después de una salida, cerca de la hora de regreso
    regreso = None
    if principal["regreso"] and not solo_turno:
        for (h1, t1), (h2, t2) in zip(marcas, marcas[1:]):
            if t1 == "Salida" and t2 == "Entrada" and abs(_min(h2) - principal["regreso"]) <= VENTANA_ALMUERZO \
                    and _min(h1) < principal["regreso"]:
                regreso = h2
                break
    if regreso:
        celda["regreso"] = regreso
        tarde = _min(regreso) - principal["regreso"]
        celda["regreso_tarde"] = tarde if tarde > tolerancia and not con_permiso else 0

    # Turnos que se suman a la jornada
    fin = principal["fin"]
    for turno in adicionales:
        propias = [h for h in entradas if turno["inicio"] - VENTANA_TURNO <= _min(h) <= turno["fin"]
                   and h != regreso and (solo_turno or h != entradas[0])]
        siguio = any(_min(h) > turno["inicio"] + 30 for h in salidas)   # se quedó sin volver a marcar la entrada
        if propias:
            celda["entrada_turno"] = celda["entrada_turno"] or propias[0]
            tarde = _min(propias[0]) - turno["inicio"]
            celda["atraso_turno"] += tarde if tarde > tolerancia else 0
        if propias or siguio:
            fin = max(fin, turno["fin"])
        elif not aprobada:
            celda["turnos_faltados"] += 1
    celda["atraso"] += celda["atraso_turno"]

    if completo and celda["salida"] and _min(celda["salida"]) - fin >= max(minimo_extra, 1):
        demas = _min(celda["salida"]) - fin
        celda["extra"] = {"inicio": _hm(fin), "fin": celda["salida"], "horas": round(demas / 60, 2)}

    if celda["turnos_faltados"]:
        celda["detalle"] = "No asistió al turno adicional"
    if solo_turno:
        celda["estado"] = "justificado" if aprobada else "falta"
        celda["detalle"] = "Solo asistió al turno adicional"
    elif not completo:
        celda["estado"] = "incompleto"
    elif celda["atraso"] and con_permiso:
        celda["estado"] = "justificado"
    elif celda["atraso"]:
        celda["estado"] = "atraso"
    else:
        celda["estado"] = "a_tiempo"
    return celda


def _inicio_conteo(dia, modo):
    """Primer día del corte o de la semana: ahí empieza el conteo de días de tolerancia."""
    return dia - timedelta(days=dia.isoweekday() - 1) if modo == "semana" else periodo_de(dia)[0]


def evaluar(db, desde, hasta, id_departamento=None, id_colaborador=None):
    """Evalúa a quienes trabajaron en el rango (quien salió, solo hasta su último día). `id_colaborador` puede ser un código o una lista.
    Devuelve un diccionario con:
       fechas: [fecha_iso], tipo_dia: {fecha: 'laborable'|'feriado'|'no_laborable'|'sin_datos'},
       feriados: {fecha: descripcion}, colaboradores: [ {datos, dias: {fecha: celda}, totales} ]"""
    desde, hasta = _a_date(desde), _a_date(hasta)
    tolerancia = parametros_servicio.entero("tolerancia_minutos")
    limite = parametros_servicio.entero("tolerancia_dias")
    modo = parametros_servicio.texto("tolerancia_periodo")
    minimo_extra = parametros_servicio.entero("minimo_horas_extras")
    laborables = parametros_servicio.dias_laborables()
    regreso_defecto = _min(parametros_servicio.texto("regreso_almuerzo_defecto"))
    hora_defecto, salida_defecto = parametros_servicio.texto("hora_entrada_defecto"), parametros_servicio.texto("hora_salida_defecto")
    general = {"inicio": _min(hora_defecto), "fin": _min(salida_defecto), "regreso": regreso_defecto,
               "texto": f"{hora_defecto}–{salida_defecto} · General"}

    # Para saber cuántos días de tolerancia lleva cada persona se calcula desde el inicio del corte o semana
    previo = min(desde, _inicio_conteo(desde, modo)) if limite else desde
    feriados = parametros_servicio.feriados(previo, hasta)
    con_datos = dias_con_datos(db, previo, hasta)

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
    colaboradores = colaborador_modelo.activos(db, desde.isoformat(), hasta.isoformat(), id_departamento, id_colaborador)
    ids = [c["id_colaborador"] for c in colaboradores]
    if not ids:
        return {"desde": desde, "hasta": hasta, "fechas": fechas, "tipo_dia": tipo_dia, "feriados": feriados,
                "colaboradores": []}

    # Marcaciones de cada colaborador y día, en orden
    marcas = defaultdict(list)
    for f in asistencia_modelo.marcas_del_rango(db, ids, previo.isoformat(), hasta.isoformat()):
        marcas[(f["id_colaborador"], f["fecha"])].append((f["hora_marcacion"], f["tipo_marcacion"]))

    # Horarios y turnos que se cruzan con el rango (el que empezó a regir más tarde prevalece)
    horarios = defaultdict(list)
    for h in horario_modelo.del_rango(db, ids, previo.isoformat(), hasta.isoformat()):
        horarios[h["id_colaborador"]].append(h)

    # Días en que la persona ya no trabajaba en la empresa
    salidas = defaultdict(list)
    for s in salida_modelo.de_personas(db, ids):
        salidas[s["id_colaborador"]].append(s)

    # Novedades (permisos, ausencias, vacaciones) y horas extras
    novedades = defaultdict(list)
    horas_extras = defaultdict(float)
    pendientes = defaultdict(int)
    extras_decididas = set()   # días cuya hora extra ya tiene una solicitud: no se vuelve a proponer
    for n in novedad_modelo.del_rango(db, ids, previo.isoformat(), hasta.isoformat()):
        en_rango = n["fecha_fin"] >= desde.isoformat()
        if n["estado_aprobacion"] == "PENDIENTE" and en_rango:
            pendientes[n["id_colaborador"]] += 1
        if n["tipo_novedad"] == "HORAS EXTRAS":
            for d in _rango(_a_date(n["fecha_inicio"]), _a_date(n["fecha_fin"])):
                extras_decididas.add((n["id_colaborador"], d.isoformat()))
            if n["estado_aprobacion"] == "APROBADO" and en_rango:
                horas_extras[n["id_colaborador"]] += n["horas"] or 0
        else:
            novedades[n["id_colaborador"]].append(n)

    # PASO 3 · Decidir el estado de cada persona en cada día
    todas = [(d, d.isoformat()) for d in _rango(previo, hasta)]
    salida = []
    for c in colaboradores:
        idc = c["id_colaborador"]
        dias, usados = {}, defaultdict(int)
        t = {"evaluados": 0, "a_tiempo": 0, "atrasos": 0, "min_atraso": 0, "faltas": 0, "justificados": 0,
             "incompletos": 0, "horas_trabajadas": 0.0, "dias_con_horas": 0, "asistidos": 0, "tolerados": 0,
             "regresos_tarde": 0, "min_regreso": 0, "dias_extra": 0, "turnos_faltados": 0, "extras_por_decidir": 0.0}
        for d, f in todas:
            del_dia = marcas.get((idc, f), [])
            if any(s["fecha_salida"] < f and (s["fecha_regreso"] is None or f < s["fecha_regreso"]) for s in salidas[idc]):
                if d >= desde:   # no se evalúa: no suma faltas, atrasos ni horas
                    dias[f] = {"estado": "fuera", "detalle": "Marcó después de su salida" if del_dia else "", "marcas": len(del_dia),
                               "horario": "Sin jornada"}
                continue
            vigentes = [h for h in horarios[idc] if h["fecha_inicio_vigencia"] <= f
                        and (h["fecha_fin_vigencia"] is None or h["fecha_fin_vigencia"] >= f)]
            principal, adicionales = (None, []) if f in feriados else \
                jornadas_del_dia(vigentes, d, laborables, general, regreso_defecto)
            if not del_dia and (principal is None or f not in con_datos):
                if d >= desde:
                    dias[f] = {"estado": "feriado" if f in feriados else ("no_laborable" if principal is None else "sin_datos"),
                               "detalle": feriados.get(f, ""), "marcas": 0,
                               "horario": principal["texto"] if principal else "Sin jornada"}
                continue
            nov = None
            for n in novedades[idc]:
                if n["fecha_inicio"] <= f <= n["fecha_fin"]:
                    if nov is None or (n["estado_aprobacion"] == "APROBADO" and nov["estado_aprobacion"] != "APROBADO"):
                        nov = n
            celda = evaluar_dia(del_dia, principal, adicionales, nov, tolerancia, minimo_extra)
            if f in feriados:
                celda["detalle"] = feriados[f]
            # Pasados los días permitidos, llegar dentro de la tolerancia también cuenta como atraso
            if limite and celda["tolerado"]:
                bloque = _inicio_conteo(d, modo)
                usados[bloque] += 1
                if usados[bloque] > limite:
                    celda["atraso"] += celda["tolerado"]
                    celda["por_tolerancia"] = True
                    celda["detalle"] = f"Superó los {limite} días de tolerancia"
                    if celda["estado"] == "a_tiempo":
                        celda["estado"] = "atraso"
            if d < desde:
                continue
            if celda["extra"] and (idc, f) in extras_decididas:
                celda["extra"] = None
            dias[f] = celda

            # PASO 4 · Sumar los totales de la persona
            if celda["horas"]:
                t["horas_trabajadas"] += celda["horas"]
                t["dias_con_horas"] += 1
            if celda["extra"]:
                t["extras_por_decidir"] += celda["extra"]["horas"]
            t["turnos_faltados"] += celda["turnos_faltados"]
            e = celda["estado"]
            if e == "extra":   # no tenía jornada: no suma a la asistencia ni a la puntualidad
                t["dias_extra"] += 1
                continue
            t["evaluados"] += 1
            t["asistidos"] += 1 if del_dia else 0
            t["tolerados"] += 1 if celda["tolerado"] and not celda["por_tolerancia"] else 0
            if celda["regreso_tarde"]:
                t["regresos_tarde"] += 1
                t["min_regreso"] += celda["regreso_tarde"]
            t[{"a_tiempo": "a_tiempo", "atraso": "atrasos", "falta": "faltas", "justificado": "justificados",
               "incompleto": "incompletos"}[e]] += 1
            if e == "atraso":
                t["min_atraso"] += celda["atraso"]
        t["horas_extras"] = round(horas_extras[idc], 2)
        t["extras_por_decidir"] = round(t["extras_por_decidir"], 2)
        t["pendientes"] = pendientes[idc]
        t["asistencia_pct"] = round((t["evaluados"] - t["faltas"]) * 100 / t["evaluados"]) if t["evaluados"] else None
        con_entrada = t["a_tiempo"] + t["atrasos"]
        t["puntualidad_pct"] = round(t["a_tiempo"] * 100 / con_entrada) if con_entrada else None
        t["horas_trabajadas"] = round(t["horas_trabajadas"], 1)
        t["horas_promedio"] = round(t["horas_trabajadas"] / t["dias_con_horas"], 1) if t["dias_con_horas"] else None
        salida.append({**dict(c), "dias": dias, "totales": t})

    return {"desde": desde, "hasta": hasta, "fechas": fechas, "tipo_dia": tipo_dia, "feriados": feriados,
            "colaboradores": salida}


def atrasos_por_marcacion(db, filas):
    """Minutos de atraso de cada marcación de una lista (pantalla Marcaciones): {id_registro: (minutos, motivo)}."""
    if not filas:
        return {}
    ev = evaluar(db, min(f["fecha"] for f in filas), max(f["fecha"] for f in filas),
                 id_colaborador=sorted({f["id_colaborador"] for f in filas}))
    dias = {c["id_colaborador"]: c["dias"] for c in ev["colaboradores"]}
    salida = {}
    for r in filas:
        celda = dias.get(r["id_colaborador"], {}).get(r["fecha"])
        if not celda or r["tipo_marcacion"] != "Entrada":
            continue
        hora = r["hora_marcacion"]
        if hora == celda.get("entrada_turno") and celda["atraso_turno"]:
            salida[r["id_registro"]] = (celda["atraso_turno"], "Turno")
        elif hora == celda.get("entrada") and celda["atraso"] - celda["atraso_turno"] > 0:
            salida[r["id_registro"]] = (celda["atraso"] - celda["atraso_turno"], "Entrada")
        elif hora == celda.get("regreso") and celda["regreso_tarde"]:
            salida[r["id_registro"]] = (celda["regreso_tarde"], "Almuerzo")
    return salida


def totales(ev):
    """Suma los resultados de todos los colaboradores."""
    t = {"colaboradores": len(ev["colaboradores"]), "evaluados": 0, "a_tiempo": 0, "atrasos": 0, "min_atraso": 0,
         "faltas": 0, "justificados": 0, "incompletos": 0, "horas_extras": 0.0, "pendientes": 0,
         "regresos_tarde": 0, "extras_por_decidir": 0.0, "horas_trabajadas": 0.0, "dias_extra": 0, "turnos_faltados": 0}
    for c in ev["colaboradores"]:
        for k in t:
            if k != "colaboradores":
                t[k] += c["totales"][k]
    for k in ("horas_extras", "extras_por_decidir", "horas_trabajadas"):
        t[k] = round(t[k], 1)
    t["asistencia_pct"] = round((t["evaluados"] - t["faltas"]) * 100 / t["evaluados"]) if t["evaluados"] else None
    con_entrada = t["a_tiempo"] + t["atrasos"]
    t["puntualidad_pct"] = round(t["a_tiempo"] * 100 / con_entrada) if con_entrada else None
    t["dias_evaluados"] = sum(1 for v in ev["tipo_dia"].values() if v == "laborable")
    return t


def por_dia(ev):
    """Asistencia y puntualidad de cada día (gráfico de líneas)."""
    serie = []
    for f in ev["fechas"]:
        cuenta = defaultdict(int)
        for c in ev["colaboradores"]:
            cuenta[c["dias"][f]["estado"]] += 1
        evaluados = sum(cuenta[e] for e in EVALUADOS)
        if not evaluados:   # nadie tenía jornada ese día
            continue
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
