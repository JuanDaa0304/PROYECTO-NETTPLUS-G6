"""Parámetros de negocio guardados en la base de datos (tabla parametros).

Se leen una vez por petición. Si no hay aplicación activa (por ejemplo en una prueba de una
función suelta) se usan los valores iniciales definidos en db.PARAMETROS_INICIALES.
"""
from flask import g, has_app_context

from app.db import PARAMETROS_INICIALES, get_db

_INICIALES = {clave: valor for clave, valor, *_ in PARAMETROS_INICIALES}


def todos():
    if not has_app_context():
        return dict(_INICIALES)
    if "parametros" not in g:
        filas = get_db().execute("SELECT clave, valor FROM parametros").fetchall()
        g.parametros = {**_INICIALES, **{f["clave"]: f["valor"] for f in filas}}
    return g.parametros


def texto(clave):
    return todos()[clave]


def entero(clave):
    try:
        return int(todos()[clave])
    except (TypeError, ValueError):
        return int(_INICIALES[clave])


def dias_laborables():
    """Conjunto de días ISO (1 = lunes … 7 = domingo) que se evalúan."""
    try:
        return {int(x) for x in todos()["dias_laborables"].split(",") if x.strip()}
    except ValueError:
        return {1, 2, 3, 4, 5}


def feriados(desde=None, hasta=None):
    """{fecha_iso: descripcion} de los feriados del rango."""
    if not has_app_context():
        return {}
    sql, params = "SELECT fecha, descripcion FROM feriados WHERE 1 = 1", []
    if desde:
        sql += " AND fecha >= ?"; params.append(str(desde))
    if hasta:
        sql += " AND fecha <= ?"; params.append(str(hasta))
    return {f["fecha"]: f["descripcion"] for f in get_db().execute(sql, params).fetchall()}


def limpiar_cache():
    g.pop("parametros", None)
