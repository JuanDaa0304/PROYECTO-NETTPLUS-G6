"""Seguridad: sesión, inactividad (RNF-16), permisos por rol (RF-05-3) y alcance por departamento (RF-02-3).

Desde el 03/12/2026 ningún rol está escrito en el código. Cada pantalla pide un *permiso*
(p. ej. «importar») y la base de datos dice qué roles lo tienen (tabla rol_permiso). Los permisos
se cambian en «Cuentas y roles», sin tocar el código.
"""
from datetime import datetime, timedelta
from functools import wraps

from flask import flash, g, redirect, request, session, url_for

from app.db import get_db
from app.services import parametros

# Opciones de la barra lateral: (sección, [(endpoint, texto, icono, permiso, sprint_pendiente)]).
# permiso None = cualquier usuario con sesión. Qué rol ve cada opción lo decide la base de datos.
MENU = [
    ("Operación", [
        ("panel.inicio", "Inicio", "inicio", None, None),
        ("importacion.cargar", "Carga de archivos", "carga", "importar", None),
        ("importacion.registro", "Registro de cargas", "registro", "ver_cargas", None),
        ("alertas.lista", "Alertas", "alerta", "ver_alertas", None),
    ]),
    ("Consultas", [
        ("personal.lista", "Personal", "personal", "ver_personal", None),
        ("marcaciones.historial", "Marcaciones", "marcaciones", "ver_marcaciones", None),
        ("novedades.lista", "Permisos y horas extras", "novedades", "ver_novedades", None),
        ("novedades.horarios", "Horarios y turnos", "horarios", "ver_horarios", None),
    ]),
    ("Informes", [
        ("informes.parte_diario", "Parte diario", "parte", "ver_parte_diario", None),
        ("indicadores.tablero", "Indicadores", "indicadores", "ver_indicadores", None),
        ("nomina.resumen", "Resumen de nómina", "nomina", "ver_nomina", None),
        ("sistema.proximamente:cierre", "Cierre de periodo", "cierre", "ver_nomina", "Sprint 5"),
    ]),
    ("Sistema", [
        ("cuentas.usuarios", "Cuentas y roles", "cuentas", ("administrar_usuarios", "administrar_roles"), None),
        ("parametros.editar", "Parámetros y feriados", "ajustes", "administrar_parametros", None),
        ("auditoria.linea_tiempo", "Trazabilidad", "trazabilidad", "ver_auditoria", None),
    ]),
    ("Ayuda", [
        ("ayuda.inicio", "Ayuda y recorrido", "ayuda", None, None),
    ]),
]


# ---------------------------------------------------------------------------
# Usuario y permisos de la petición actual
# ---------------------------------------------------------------------------

def usuario_actual():
    """Datos frescos del usuario en sesión (rol, estado, permisos). Se leen una vez por petición,
    así un cambio de rol o una cuenta desactivada se aplican de inmediato."""
    if "usuario_actual" in g:
        return g.usuario_actual
    g.usuario_actual = None
    if "id_usuario" in session:
        db = get_db()
        fila = db.execute(
            "SELECT u.*, r.nombre AS rol, r.color AS color_rol FROM usuarios u JOIN roles r ON r.id_rol = u.id_rol "
            "WHERE u.id_usuario = ?", (session["id_usuario"],)).fetchone()
        if fila:
            permisos = {f[0] for f in db.execute("SELECT codigo FROM rol_permiso WHERE id_rol = ?", (fila["id_rol"],))}
            g.usuario_actual = {**dict(fila), "permisos": permisos}
    return g.usuario_actual


def permisos_actuales():
    u = usuario_actual()
    return u["permisos"] if u else set()


def tiene_permiso(*codigos):
    """True si el usuario tiene al menos uno de los permisos indicados."""
    actuales = permisos_actuales()
    return any(c in actuales for c in codigos)


def _permitido(permiso):
    if permiso is None:
        return True
    if isinstance(permiso, (tuple, list, set)):
        return tiene_permiso(*permiso)
    return tiene_permiso(permiso)


def menu_para(_id_rol=None):
    """Devuelve solo las opciones del menú permitidas al usuario actual."""
    salida = []
    for seccion, items in MENU:
        visibles = []
        for endpoint, texto, icono, permiso, sprint in items:
            if not _permitido(permiso):
                continue
            if ":" in endpoint:
                ep, modulo = endpoint.split(":")
                url = url_for(ep, modulo=modulo)
            else:
                ep, url = endpoint, url_for(endpoint)
            visibles.append({"endpoint": ep, "url": url, "texto": texto, "icono": icono, "sprint": sprint})
        if visibles:
            salida.append((seccion, visibles))
    return salida


def login_requerido(permiso=None, ademas=None):
    """Decorador: exige sesión activa, cuenta activa y el permiso indicado (o uno de una tupla).
    `ademas` es un segundo permiso obligatorio (p. ej. «exportar» en las descargas)."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if "id_usuario" not in session:
                return redirect(url_for("auth.login", siguiente=request.path))
            usuario = usuario_actual()
            if usuario is None or usuario["estado_cuenta"] != "ACTIVA":
                session.clear()
                flash("Tu cuenta no está activa. Consulta con el administrador.", "error")
                return redirect(url_for("auth.login"))
            # RNF-16: cierre por inactividad (minutos configurables)
            ultima = session.get("ultima_actividad")
            limite = timedelta(minutes=parametros.entero("minutos_inactividad"))
            if ultima and datetime.now() - datetime.fromisoformat(ultima) > limite:
                session.clear()
                flash("Tu sesión se cerró por inactividad. Ingresa de nuevo.", "aviso")
                return redirect(url_for("auth.login"))
            session["ultima_actividad"] = datetime.now().isoformat()
            # Clave temporal: primero hay que cambiarla
            if usuario["debe_cambiar_clave"] and request.endpoint not in ("perfil.ver", "perfil.cambiar_clave"):
                flash("Por seguridad, cambia la contraseña temporal antes de continuar.", "aviso")
                return redirect(url_for("perfil.ver"))
            if not _permitido(permiso) or (ademas and not _permitido(ademas)):
                flash("Tu rol no tiene permiso para esa opción.", "error")
                return redirect(url_for("panel.inicio"))
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def departamento_forzado():
    """RF-02-3 / RN-14: quien no tiene el permiso «ver_todos_departamentos» solo consulta su departamento.
    Devuelve el id de departamento que se debe forzar en las consultas, o None si ve todo.
    Sin departamento asignado recibe -1 (no ve a nadie hasta que se le asigne uno en Cuentas y roles)."""
    if tiene_permiso("ver_todos_departamentos"):
        return None
    u = usuario_actual()
    return (u and u["id_departamento"]) or -1


# Nombre anterior, se mantiene para no romper llamadas existentes
departamento_del_jefe = departamento_forzado


def alcance_departamentos(db, depto_pedido):
    """Aplica el alcance a un filtro de departamento. Devuelve (depto, departamentos_visibles, forzado)."""
    from app.repositories import colaborador_repo
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_forzado()
    if forzado:
        return forzado, [d for d in departamentos if d["id_departamento"] == forzado], forzado
    return depto_pedido, departamentos, None
