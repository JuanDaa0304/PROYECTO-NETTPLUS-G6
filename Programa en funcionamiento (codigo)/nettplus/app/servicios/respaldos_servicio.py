"""SERVICIO · Copias de seguridad de la base de datos (RNF-05, RNF-06 · parte de SCRUM-45).

Se crea una copia automática el primer uso de cada día y se conservan las últimas 15 automáticas.
Las copias que se crean con el botón no se borran solas.
"""
import os
import re
from datetime import date, datetime

from app.modelos import respaldo_modelo

CONSERVAR = 15
NOMBRE = re.compile(r"nettplus_(auto|manual)_\d{8}_\d{6}\.db")


def carpeta(app):
    """Carpeta de los respaldos (se crea si no existe)."""
    ruta = app.config.get("CARPETA_RESPALDOS") or os.path.join(os.path.dirname(app.config["DATABASE"]), "respaldos")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def listar(app):
    """Copias guardadas, de la más nueva a la más vieja."""
    ruta = carpeta(app)
    salida = [{"nombre": n, "tipo": "Automático" if "_auto_" in n else "Manual", "kb": round(os.path.getsize(os.path.join(ruta, n)) / 1024),
               "fecha": datetime.strptime(n[-18:-3], "%Y%m%d_%H%M%S").strftime("%Y-%m-%d %H:%M")}
              for n in os.listdir(ruta) if NOMBRE.fullmatch(n)]
    return sorted(salida, key=lambda x: x["fecha"], reverse=True)


def crear(app, tipo="manual"):
    """Crea una copia y revisa que quedó íntegra. Devuelve el nombre del archivo."""
    ruta = os.path.join(carpeta(app), f"nettplus_{tipo}_{datetime.now():%Y%m%d_%H%M%S}.db")
    if not respaldo_modelo.copiar(app.config["DATABASE"], ruta):
        raise RuntimeError("La copia no pasó la revisión de integridad.")
    if tipo == "auto":
        for viejo in [r for r in listar(app) if r["tipo"] == "Automático"][CONSERVAR:]:
            os.remove(os.path.join(carpeta(app), viejo["nombre"]))
    return os.path.basename(ruta)


def diario(app):
    """Se llama en cada petición; solo trabaja una vez al día. Un fallo aquí no debe impedir usar el sistema."""
    hoy = date.today().strftime("%Y%m%d")
    if app.extensions.get("respaldo_del_dia") == hoy:
        return
    app.extensions["respaldo_del_dia"] = hoy
    try:
        if not any(n.startswith(f"nettplus_auto_{hoy}") for n in os.listdir(carpeta(app))):
            crear(app, "auto")
    except Exception:
        app.logger.exception("No se pudo crear el respaldo automático")
