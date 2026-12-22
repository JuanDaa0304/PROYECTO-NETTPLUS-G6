"""SERVICIO · Turnos asignados a mano (reunión con NetPlus: no habrá Excel de turnos).

El turno se crea una vez y se asigna a una o varias personas con fechas. Al asignarlo se copian sus
horas en `horarios`: si después se edita el turno, lo ya asignado no cambia.
"""
import re
import sqlite3
from datetime import date

from app.modelos import auditoria_modelo, colaborador_modelo, horario_modelo, salida_modelo, turno_modelo
from app.servicios import cierre_servicio

DIAS = [(1, "Lun"), (2, "Mar"), (3, "Mié"), (4, "Jue"), (5, "Vie"), (6, "Sáb"), (7, "Dom")]
HORA = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def texto_dias(dias):
    """«1,2,3,4,5» -> «Lun a Vie»."""
    numeros = sorted(int(x) for x in (dias or "").split(",") if x)
    if not numeros:
        return "Días laborables"
    nombres = dict(DIAS)
    if len(numeros) > 2 and numeros == list(range(numeros[0], numeros[-1] + 1)):
        return f"{nombres[numeros[0]]} a {nombres[numeros[-1]]}"
    return ", ".join(nombres[n] for n in numeros)


def fecha(texto, obligatoria=True):
    """Valida una fecha de formulario (AAAA-MM-DD)."""
    try:
        return date.fromisoformat(texto or "").isoformat()
    except ValueError:
        if texto or obligatoria:
            raise ValueError("Elige una fecha válida.")
        return None


def guardar_turno(db, id_usuario, datos, dias, id_turno=None):
    """Valida y guarda un turno del catálogo. Devuelve su nombre."""
    nombre = datos.get("nombre", "").strip()[:60]
    inicio, fin = datos.get("hora_inicio", ""), datos.get("hora_fin", "")
    regreso = datos.get("regreso_almuerzo", "").strip() or None
    adicional = 1 if datos.get("adicional") == "1" else 0
    elegidos = sorted({int(d) for d in dias if d in "1234567" and len(d) == 1})
    if not nombre:
        raise ValueError("Escribe el nombre del turno.")
    if not elegidos:
        raise ValueError("Elige al menos un día para el turno.")
    if not HORA.fullmatch(inicio) or not HORA.fullmatch(fin):
        raise ValueError("Las horas del turno no son válidas.")
    if fin <= inicio:
        raise ValueError("La hora de fin debe ser posterior a la de inicio (el turno termina el mismo día).")
    if regreso and not (HORA.fullmatch(regreso) and inicio < regreso < fin):
        raise ValueError("El regreso del almuerzo debe estar dentro del turno.")
    valores = (nombre, ",".join(map(str, elegidos)), inicio, fin, regreso, adicional)
    try:
        turno_modelo.guardar(db, valores, id_turno)
    except sqlite3.IntegrityError:
        db.rollback()
        raise ValueError(f"Ya existe un turno llamado «{nombre}».")
    auditoria_modelo.registrar(db, id_usuario, "TURNO_EDITADO" if id_turno else "TURNO_CREADO",
                             f"{nombre}: {texto_dias(valores[1])}, {inicio}–{fin}" + (f", regreso {regreso}" if regreso else ""))
    db.commit()
    return nombre


def asignar(db, id_usuario, alcance, id_turno, personas, desde, hasta):
    """Asigna un turno a varias personas. Devuelve (turno, nombres asignados, nombres que ya lo tenían)."""
    turno = turno_modelo.obtener(db, id_turno)
    if turno is None or not turno["activo"]:
        raise ValueError("Elige un turno.")
    if not personas:
        raise ValueError("Elige al menos una persona.")
    desde, hasta = fecha(desde), fecha(hasta, obligatoria=False)
    if hasta and hasta < desde:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    cierre_servicio.exigir_abierto(db, desde, hasta or "9999-12-31")
    nombres, repetidos = [], []
    for codigo in dict.fromkeys(personas):
        c = colaborador_modelo.obtener(db, codigo)
        if c is None or (alcance is not None and c["id_departamento"] != alcance):
            db.rollback()
            raise PermissionError("Colaborador fuera del alcance autorizado.")
        if salida_modelo.esta_fuera(db, codigo, desde):
            db.rollback()
            raise ValueError(f"{c['nombres']} ya no trabaja en la empresa en esa fecha.")
        if horario_modelo.choca_con_turno(db, codigo, turno, desde, hasta):
            repetidos.append(c["nombres"])
            continue
        horario_modelo.asignar_turno(db, codigo, turno, desde, hasta, id_usuario)
        nombres.append(c["nombres"])
    if nombres:
        auditoria_modelo.registrar(db, id_usuario, "TURNO_ASIGNADO",
                                 f"{turno['nombre']} desde {desde}" + (f" hasta {hasta}" if hasta else " sin fecha de fin") + f": {', '.join(nombres)}")
    db.commit()
    return turno["nombre"], nombres, repetidos


def _asignacion(db, alcance, id_horario):
    """El horario, si la persona es del alcance del usuario."""
    h = horario_modelo.obtener(db, id_horario)
    if h is None or (alcance is not None and h["id_departamento"] != alcance):
        raise PermissionError("Horario fuera del alcance autorizado.")
    return h


def terminar(db, id_usuario, alcance, id_horario, hasta):
    """Cambia la última fecha de un horario: después vuelve a regir el horario anterior o el general."""
    h = _asignacion(db, alcance, id_horario)
    hasta = fecha(hasta)
    if hasta < h["fecha_inicio_vigencia"]:
        raise ValueError("La fecha final no puede ser anterior a la inicial. Si fue un error, usa «Quitar».")
    antes = h["fecha_fin_vigencia"] or "9999-12-31"
    if hasta != antes:   # las fechas que cambian son las que quedan entre el fin anterior y el nuevo
        primero, ultimo = sorted((hasta, antes))
        siguiente = date.fromordinal(date.fromisoformat(primero).toordinal() + 1)
        cierre_servicio.exigir_abierto(db, siguiente, ultimo)
    horario_modelo.cambiar_fin(db, id_horario, hasta)
    auditoria_modelo.registrar(db, id_usuario, "TURNO_TERMINADO", f"{h['nombre_turno'] or h['tipo_horario']} de {h['nombres']} hasta {hasta}")
    db.commit()


def quitar(db, id_usuario, alcance, id_horario):
    """Borra un horario asignado por error."""
    h = _asignacion(db, alcance, id_horario)
    cierre_servicio.exigir_abierto(db, h["fecha_inicio_vigencia"], h["fecha_fin_vigencia"] or "9999-12-31")
    horario_modelo.eliminar(db, id_horario)
    auditoria_modelo.registrar(db, id_usuario, "TURNO_QUITADO", f"{h['nombre_turno'] or h['tipo_horario']} {h['hora_inicio']}–{h['hora_fin']} de {h['nombres']}")
    db.commit()
