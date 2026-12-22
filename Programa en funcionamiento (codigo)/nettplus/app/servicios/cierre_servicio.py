"""SERVICIO · Cierre del periodo de corte (RF-04-2, RF-04-3 · SCRUM-43).

Al cerrar se guarda la nómina tal como quedó y se bloquean los cambios de esas fechas: cargas,
correcciones, turnos y solicitudes. Reabrir exige un motivo y queda en la trazabilidad.
"""
import json
from datetime import date

from app.modelos import auditoria_modelo, cierre_modelo, novedad_modelo
from app.servicios import estadisticas_servicio
from app.servicios.periodo_servicio import nombre_periodo

MENSAJE = "Ese periodo ya está cerrado. Para cambiarlo, primero hay que reabrirlo en «Cierre de periodo»."


def esta_cerrado(db, desde, hasta=None):
    """True si alguna fecha del rango cae en un periodo cerrado. hasta=None significa solo ese día."""
    return cierre_modelo.hay_cerrado(db, desde, hasta or desde)


def exigir_abierto(db, desde, hasta=None):
    """Lanza ValueError si el rango toca un periodo cerrado."""
    if esta_cerrado(db, desde, hasta):
        raise ValueError(MENSAJE)


def revisar(db, ini, fin):
    """Lista de control antes de cerrar: [(texto, cantidad pendiente)]."""
    ev = estadisticas_servicio.evaluar(db, ini, fin)
    t = estadisticas_servicio.totales(ev)
    sin_revisar = novedad_modelo.contar_sin_revisar(db, ini.isoformat(), fin.isoformat())
    por_decidir = sum(1 for c in ev["colaboradores"] for d in c["dias"].values() if d.get("extra"))
    faltantes = sum(1 for v in ev["tipo_dia"].values() if v == "sin_datos")
    return ev, t, [
        ("Días laborables sin marcaciones cargadas", faltantes),
        ("Solicitudes pendientes de aprobación", t["pendientes"]),
        ("Días con marcación incompleta", t["incompletos"]),
        ("Horas extras detectadas por aprobar o rechazar", por_decidir),
        ("Novedades sin revisar por Recursos Humanos", sin_revisar),
    ]


def cerrar(db, ini, fin, id_usuario, observacion):
    """Cierra el corte. Con asuntos sin resolver exige una observación."""
    if fin >= date.today():
        raise ValueError(f"El corte termina el {fin:%d/%m/%Y}: se puede cerrar desde el día siguiente.")
    if cierre_modelo.vigente(db, ini):
        raise ValueError("Ese periodo ya estaba cerrado.")
    ev, t, control = revisar(db, ini, fin)
    if not t["evaluados"]:
        raise ValueError("Ese periodo no tiene marcaciones cargadas.")
    faltan = [f"{n} {texto.lower()}" for texto, n in control if n]
    if faltan and not observacion:
        raise ValueError("Todavía hay asuntos sin resolver. Resuélvelos o escribe por qué se cierra así.")
    resumen = {"tipo_dia": ev["tipo_dia"], "colaboradores": [
        {k: c[k] for k in ("id_colaborador", "nombres", "id_departamento", "departamento", "totales")} for c in ev["colaboradores"]]}
    cierre_modelo.cerrar(db, ini.isoformat(), fin.isoformat(), id_usuario, observacion or None, json.dumps(resumen, ensure_ascii=False))
    auditoria_modelo.registrar(db, id_usuario, "PERIODO_CERRADO", nombre_periodo(ini, fin)
                             + (f" · Con pendientes: {'; '.join(faltan)}" if faltan else "") + (f" · {observacion}" if observacion else ""))
    db.commit()


def reabrir(db, ini, fin, id_usuario, motivo):
    """Reabre un corte cerrado; el motivo es obligatorio."""
    cierre = cierre_modelo.vigente(db, ini)
    if cierre is None:
        raise ValueError("Ese periodo no está cerrado.")
    if not motivo:
        raise ValueError("Escribe el motivo para reabrir el periodo.")
    cierre_modelo.reabrir(db, cierre["id_cierre"], id_usuario, motivo)
    auditoria_modelo.registrar(db, id_usuario, "PERIODO_REABIERTO", f"{nombre_periodo(ini, fin)} · {motivo}")
    db.commit()


def evaluacion_nomina(db, ini, fin, depto=None):
    """Datos de la nómina: los guardados si el periodo está cerrado; si no, los calculados al momento."""
    cierre = cierre_modelo.vigente(db, ini)
    if cierre is None:
        return estadisticas_servicio.evaluar(db, ini, fin, depto), None
    datos = json.loads(cierre["resumen"])
    datos["colaboradores"] = [c for c in datos["colaboradores"] if not depto or c["id_departamento"] == depto]
    return datos, cierre
