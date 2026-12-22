"""SERVICIO · Cuando un colaborador deja la empresa (RF-02-2: estado laboral).

No se elimina a la persona: se registra su último día de trabajo. Hasta ese día cuenta normal; después
no genera faltas, atrasos ni alertas, y su historial y las nóminas anteriores se conservan.
Si vuelve, se registra desde qué día trabaja otra vez.
"""
from datetime import date, timedelta

from app.modelos import auditoria_modelo, colaborador_modelo, salida_modelo
from app.servicios import cierre_servicio, turnos_servicio

MOTIVOS = ("Renuncia", "Fin de contrato", "Terminación por la empresa", "Jubilación", "Otro")


def dma(fecha):
    """2026-11-03 -> 03/11/2026."""
    return date.fromisoformat(fecha).strftime("%d/%m/%Y")


def _siguiente(fecha):
    return (date.fromisoformat(fecha) + timedelta(days=1)).isoformat()


def _persona(db, alcance, codigo):
    c = colaborador_modelo.obtener(db, codigo)
    if c is None or (alcance is not None and c["id_departamento"] != alcance):
        raise PermissionError("Colaborador fuera del alcance autorizado.")
    return c


def exigir_en_la_empresa(db, id_colaborador, nombre, fecha):
    """Lanza ValueError si ese día la persona ya no trabajaba en la empresa."""
    if salida_modelo.esta_fuera(db, id_colaborador, fecha):
        raise ValueError(f"{nombre} ya no trabajaba en la empresa el {dma(fecha)}.")


def registrar(db, id_usuario, alcance, codigo, datos):
    """Registra el último día de trabajo. Devuelve (nombre, fecha)."""
    c = _persona(db, alcance, codigo)
    ultimo_dia = turnos_servicio.fecha(datos.get("fecha_salida"))
    motivo, detalle = datos.get("motivo"), (datos.get("detalle") or "").strip()[:300]
    if motivo not in MOTIVOS:
        raise ValueError("Elige el motivo de la salida.")
    if motivo == "Otro" and not detalle:
        raise ValueError("Escribe el detalle del motivo.")
    if salida_modelo.abierta(db, codigo):
        raise ValueError(f"{c['nombres']} ya tiene una salida registrada.")
    anteriores = salida_modelo.listar(db, codigo)
    if anteriores and ultimo_dia < anteriores[0]["fecha_regreso"]:
        raise ValueError(f"La salida no puede ser anterior a su último regreso ({dma(anteriores[0]['fecha_regreso'])}).")
    marca = salida_modelo.ultima_marcacion(db, codigo)
    if marca and marca > ultimo_dia:
        raise ValueError(f"{c['nombres']} tiene marcaciones hasta el {dma(marca)}: revisa cuál fue su último día.")
    cierre_servicio.exigir_abierto(db, _siguiente(ultimo_dia), "9999-12-31")
    texto = f"{motivo}: {detalle}" if detalle else motivo
    salida_modelo.registrar(db, codigo, ultimo_dia, texto, id_usuario)
    auditoria_modelo.registrar(db, id_usuario, "SALIDA_REGISTRADA", f"{c['nombres']} ({codigo}), último día {ultimo_dia}: {texto}")
    db.commit()
    return c["nombres"], ultimo_dia


def reactivar(db, id_usuario, alcance, codigo, fecha_regreso):
    """Registra desde qué día vuelve a trabajar. Si la salida fue un error, es el día siguiente a la salida."""
    c = _persona(db, alcance, codigo)
    salida = salida_modelo.abierta(db, codigo)
    if salida is None:
        raise ValueError(f"{c['nombres']} no tiene una salida registrada.")
    regreso = turnos_servicio.fecha(fecha_regreso)
    if regreso <= salida["fecha_salida"]:
        raise ValueError(f"El regreso debe ser posterior a su último día ({dma(salida['fecha_salida'])}).")
    cierre_servicio.exigir_abierto(db, regreso, "9999-12-31")
    salida_modelo.reactivar(db, salida["id_salida"], regreso, id_usuario)
    auditoria_modelo.registrar(db, id_usuario, "COLABORADOR_REACTIVADO",
                               f"{c['nombres']} ({codigo}) vuelve desde {regreso}; había salido el {salida['fecha_salida']}")
    db.commit()
    return c["nombres"], regreso
