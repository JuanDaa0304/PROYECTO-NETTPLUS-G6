"""SERVICIO · Solicitudes registradas a mano, aprobación, revisión (RF-04-4 · SCRUM-44) y horas extras detectadas."""
import sqlite3

from app.modelos import auditoria_modelo, colaborador_modelo, novedad_modelo
from app.servicios import cierre_servicio, salidas_servicio, turnos_servicio
from app.servicios import estadisticas_servicio
from app.servicios.novedades_servicio import CATALOGO_TIPOS, _horas

TIPOS = dict(CATALOGO_TIPOS)


def _persona(db, alcance, codigo):
    """El colaborador, si es del alcance del usuario."""
    c = colaborador_modelo.obtener(db, (codigo or "").strip())
    if c is None:
        raise ValueError("No existe un colaborador con ese código.")
    if alcance is not None and c["id_departamento"] != alcance:
        raise PermissionError("Colaborador fuera del alcance autorizado.")
    return c


def registrar(db, id_usuario, alcance, datos, puede_aprobar):
    """Guarda un permiso, ausencia, vacación u hora extra escrito a mano. Devuelve (nombre, estado)."""
    c = _persona(db, alcance, datos.get("id_colaborador"))
    tipo, motivo = datos.get("tipo"), datos.get("motivo", "").strip()[:300]
    if tipo not in TIPOS:
        raise ValueError("Elige el tipo de solicitud.")
    if not motivo:
        raise ValueError("Escribe el motivo.")
    desde = turnos_servicio.fecha(datos.get("desde"))
    hasta = turnos_servicio.fecha(datos.get("hasta"), obligatoria=False) or desde
    if hasta < desde:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    h_ini, h_fin = datos.get("hora_inicio") or None, datos.get("hora_fin") or None
    if bool(h_ini) != bool(h_fin) or any(h and not turnos_servicio.HORA.fullmatch(h) for h in (h_ini, h_fin)):
        raise ValueError("Escribe la hora de inicio y la de fin, o deja las dos vacías.")
    if h_ini and h_fin <= h_ini:
        raise ValueError("La hora de fin debe ser posterior a la de inicio.")
    if tipo == "HORAS EXTRAS" and (not h_ini or hasta != desde):
        raise ValueError("Las horas extras necesitan hora de inicio y de fin, y se registran un día a la vez.")
    cierre_servicio.exigir_abierto(db, desde, hasta)
    for dia in (desde, hasta):
        salidas_servicio.exigir_en_la_empresa(db, c["id_colaborador"], c["nombres"], dia)
    estado = "APROBADO" if puede_aprobar and datos.get("aprobada") == "1" else "PENDIENTE"
    if novedad_modelo.se_cruza(db, c["id_colaborador"], tipo, desde, hasta, h_ini, h_fin):
        raise ValueError(f"{c['nombres']} ya tiene una solicitud de {TIPOS[tipo].lower()} en esas fechas.")
    try:
        novedad_modelo.registrar(db, {"id": c["id_colaborador"], "tipo": tipo, "desde": desde, "hasta": hasta, "hora_inicio": h_ini,
                                      "hora_fin": h_fin, "horas": _horas(h_ini, h_fin), "motivo": motivo, "estado": estado},
                                 "MANUAL", id_usuario if estado == "APROBADO" else None)
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValueError(f"{c['nombres']} ya tiene una solicitud igual registrada.")
    auditoria_modelo.registrar(db, id_usuario, "SOLICITUD_REGISTRADA", f"{TIPOS[tipo]} de {c['nombres']}, {desde} a {hasta} ({estado.lower()}): {motivo}")
    db.commit()
    return c["nombres"], estado


def _solicitud(db, alcance, id_novedad):
    """La solicitud, si es del alcance del usuario."""
    n = novedad_modelo.obtener(db, id_novedad)
    if n is None or (alcance is not None and n["id_departamento"] != alcance):
        raise PermissionError("Solicitud fuera del alcance autorizado.")
    return n


def decidir(db, id_usuario, alcance, id_novedad, decision):
    """Aprueba o rechaza una solicitud pendiente."""
    n = _solicitud(db, alcance, id_novedad)
    if decision not in ("APROBADO", "RECHAZADO"):
        raise ValueError("Elige aprobar o rechazar.")
    if n["estado_aprobacion"] != "PENDIENTE":
        raise ValueError("Esa solicitud ya tenía una decisión.")
    cierre_servicio.exigir_abierto(db, n["fecha_inicio"], n["fecha_fin"])
    novedad_modelo.decidir(db, id_novedad, decision, id_usuario)
    auditoria_modelo.registrar(db, id_usuario, "SOLICITUD_DECIDIDA", f"{TIPOS[n['tipo_novedad']]} de {n['nombres']} ({n['fecha_inicio']}): {decision.lower()}")
    db.commit()
    return n["nombres"]


def revisar(db, id_usuario, alcance, ids):
    """RF-04-4: Recursos Humanos confirma que ya revisó la novedad. Las pendientes no se pueden marcar."""
    hechas = 0
    for id_novedad in ids:
        n = _solicitud(db, alcance, id_novedad)
        if n["estado_aprobacion"] == "PENDIENTE" or n["estado_revision"] == "REVISADA" \
                or cierre_servicio.esta_cerrado(db, n["fecha_inicio"], n["fecha_fin"]):
            continue
        novedad_modelo.marcar_revisada(db, id_novedad, id_usuario)
        hechas += 1
    if hechas:
        auditoria_modelo.registrar(db, id_usuario, "NOVEDAD_REVISADA", f"{hechas} novedad(es) marcadas como revisadas")
    db.commit()
    return hechas


def extras_detectadas(db, desde, hasta, depto=None):
    """Tiempo trabajado de más que todavía nadie aprobó ni rechazó."""
    ev = estadisticas_servicio.evaluar(db, desde, hasta, depto)
    filas = [{"id_colaborador": c["id_colaborador"], "nombres": c["nombres"], "departamento": c["departamento"], "fecha": f,
              "sin_jornada": d["estado"] == "extra", "jornada": d["horario"], **d["extra"]}
             for c in ev["colaboradores"] for f, d in c["dias"].items() if d.get("extra")]
    return sorted(filas, key=lambda x: (x["fecha"], x["nombres"]), reverse=True)


def decidir_extra(db, id_usuario, alcance, codigo, dia, decision, motivo):
    """Aprueba o rechaza las horas extras detectadas de una persona en un día."""
    c = _persona(db, alcance, codigo)
    if decision not in ("APROBADO", "RECHAZADO"):
        raise ValueError("Elige aprobar o rechazar.")
    dia = turnos_servicio.fecha(dia)
    cierre_servicio.exigir_abierto(db, dia)
    # Se vuelve a calcular aquí: las horas nunca se toman del formulario
    encontradas = [x for x in extras_detectadas(db, dia, dia) if x["id_colaborador"] == c["id_colaborador"]]
    if not encontradas:
        raise ValueError("Esas horas extras ya se decidieron o la marcación cambió.")
    x = encontradas[0]
    motivo = (motivo or "").strip()[:300] or ("Trabajó un día sin jornada asignada" if x["sin_jornada"] else "Tiempo después de la salida")
    novedad_modelo.registrar(db, {"id": c["id_colaborador"], "tipo": "HORAS EXTRAS", "desde": dia, "hasta": dia, "hora_inicio": x["inicio"],
                                  "hora_fin": x["fin"], "horas": x["horas"], "motivo": motivo, "estado": decision}, "DETECTADA", id_usuario)
    auditoria_modelo.registrar(db, id_usuario, "HORAS_EXTRAS_DECIDIDAS", f"{c['nombres']}, {dia} {x['inicio']}–{x['fin']} ({x['horas']:g} h): {decision.lower()}")
    db.commit()
    return c["nombres"], x["horas"]
