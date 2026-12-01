"""Seguridad: sesión, inactividad (RNF-16), permisos por rol (RF-05-3) y alcance del Jefe de área (RF-02-3).

El MENU define las opciones de la barra lateral y qué roles pueden verlas.
Roles: 1 Asistente de RR.HH. · 2 Jefe de área · 3 Contabilidad · 4 Desarrollo organizacional
"""
from datetime import datetime, timedelta
from functools import wraps

from flask import current_app, flash, redirect, request, session, url_for

ASISTENTE, JEFE, CONTABILIDAD, DESARROLLO = 1, 2, 3, 4
TODOS = (ASISTENTE, JEFE, CONTABILIDAD, DESARROLLO)

# (sección, [(endpoint, texto, icono, roles, sprint_pendiente)])
MENU = [
    ("Operación", [
        ("panel.inicio", "Inicio", "inicio", TODOS, None),
        ("importacion.cargar", "Carga de archivos", "carga", (ASISTENTE,), None),
        ("importacion.registro", "Registro de cargas", "registro", (ASISTENTE, DESARROLLO), None),
    ]),
    ("Consultas", [
        ("personal.lista", "Personal", "personal", (ASISTENTE, JEFE, DESARROLLO), None),
        ("marcaciones.historial", "Marcaciones", "marcaciones", (ASISTENTE, JEFE, DESARROLLO), None),
        ("novedades.lista", "Permisos y horas extras", "novedades", (ASISTENTE, JEFE, CONTABILIDAD, DESARROLLO), None),
        ("novedades.horarios", "Horarios y turnos", "horarios", (ASISTENTE, JEFE, DESARROLLO), None),
    ]),
    ("Informes", [
        ("informes.parte_diario", "Parte diario", "parte", (ASISTENTE, JEFE), None),
        ("sistema.proximamente:indicadores", "Indicadores", "indicadores", (ASISTENTE, JEFE, DESARROLLO), "Sprint 4"),
        ("sistema.proximamente:cierre", "Cierre de periodo", "cierre", (ASISTENTE, CONTABILIDAD, DESARROLLO), "Sprint 5"),
    ]),
    ("Sistema", [
        ("sistema.proximamente:cuentas", "Cuentas y roles", "cuentas", (DESARROLLO,), "Sprint 5"),
        ("sistema.proximamente:trazabilidad", "Trazabilidad", "trazabilidad", (ASISTENTE, DESARROLLO), "Sprint 5"),
    ]),
]


def menu_para(id_rol):
    """Devuelve solo las opciones del menú permitidas para el rol."""
    salida = []
    for seccion, items in MENU:
        visibles = []
        for endpoint, texto, icono, roles, sprint in items:
            if id_rol in roles:
                if ":" in endpoint:
                    ep, modulo = endpoint.split(":")
                    url = url_for(ep, modulo=modulo)
                else:
                    ep, url = endpoint, url_for(endpoint)
                visibles.append({"endpoint": ep, "url": url, "texto": texto, "icono": icono, "sprint": sprint})
        if visibles:
            salida.append((seccion, visibles))
    return salida


def login_requerido(roles=TODOS):
    """Decorador: exige sesión activa y que el rol esté permitido."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if "id_usuario" not in session:
                return redirect(url_for("auth.login", siguiente=request.path))
            # RNF-16: cierre por inactividad
            ultima = session.get("ultima_actividad")
            limite = timedelta(minutes=current_app.config["MINUTOS_INACTIVIDAD"])
            if ultima and datetime.now() - datetime.fromisoformat(ultima) > limite:
                session.clear()
                flash("Tu sesión se cerró por inactividad. Ingresa de nuevo.", "aviso")
                return redirect(url_for("auth.login"))
            session["ultima_actividad"] = datetime.now().isoformat()
            if session.get("id_rol") not in roles:
                flash("Tu rol no tiene permiso para esa opción.", "error")
                return redirect(url_for("panel.inicio"))
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def departamento_del_jefe():
    """RF-02-3 / RN-14: el Jefe de área solo consulta su departamento.
    Devuelve el id de departamento que se debe forzar en las consultas, o None si el rol ve todo.
    Un jefe sin departamento asignado recibe -1 (no ve a nadie hasta que se le asigne uno)."""
    if session.get("id_rol") != JEFE:
        return None
    return session.get("id_departamento") or -1
