"""SERVICIO · Lee los parámetros de negocio (hora de entrada, tolerancia, corte...) y los feriados.

Fuera de la aplicación (por ejemplo en una prueba) usa los valores iniciales de base_datos.py.
"""
from flask import g, has_app_context

from app.modelos import feriado_modelo, parametro_modelo
from app.modelos.base_datos import PARAMETROS_INICIALES, get_db

_INICIALES = {clave: valor for clave, valor, *_ in PARAMETROS_INICIALES}


def todos():
    """Todos los parámetros. Se leen una vez por petición."""
    if not has_app_context():
        return dict(_INICIALES)
    if "parametros" not in g:
        g.parametros = {**_INICIALES, **parametro_modelo.valores(get_db())}
    return g.parametros


def texto(clave):
    """Un parámetro como texto."""
    return todos()[clave]


def entero(clave):
    """Un parámetro como número."""
    try:
        return int(todos()[clave])
    except (TypeError, ValueError):
        return int(_INICIALES[clave])


def dias_laborables():
    """Días que se trabajan (1 = lunes ... 7 = domingo)."""
    try:
        return {int(x) for x in todos()["dias_laborables"].split(",") if x.strip()}
    except ValueError:
        return {1, 2, 3, 4, 5}


def feriados(desde=None, hasta=None):
    """Feriados entre dos fechas: {fecha: motivo}."""
    if not has_app_context():
        return {}
    return feriado_modelo.del_rango(get_db(), desde, hasta)


def limpiar_cache():
    """Obliga a leer los parámetros otra vez después de cambiarlos."""
    g.pop("parametros", None)
