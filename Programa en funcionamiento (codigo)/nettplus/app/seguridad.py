"""SEGURIDAD: quién entra, qué puede ver y qué opciones tiene en el menú.

- MENU ............... opciones de la barra lateral. «personal.lista» quiere decir: archivo
                       controladores/personal_controlador.py, función lista().
- login_requerido .... el candado que está encima de cada función de los controladores.
- departamento_forzado quien no ve todos los departamentos solo ve el suyo (RF-02-3).

Ningún rol está escrito en el código: cada pantalla pide un PERMISO y la base de datos dice qué
roles lo tienen (tabla rol_permiso). Se cambian en la pantalla «Cuentas y roles».
"""
import hmac
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import flash, g, redirect, request, session, url_for

from app.modelos import colaborador_modelo, usuario_modelo
from app.modelos.base_datos import get_db
from app.servicios import parametros_servicio

# Opciones de la barra lateral: (sección, [(endpoint, texto, icono, permiso, sprint_pendiente)]).
# permiso None = cualquier usuario con sesión. Qué rol ve cada opción lo decide la base de datos.
MENU = [
    ("Operación", [
        ("panel.inicio", "Inicio", "inicio", None, None),
        ("area.tablero", "Mi área", "personal", "ver_mi_area", None),
        ("importacion.cargar", "Carga de archivos", "carga", "importar", None),
        ("importacion.registro", "Registro de cargas", "registro", "ver_cargas", None),
        ("alertas.lista", "Alertas", "alerta", "ver_alertas", None),
    ]),
    ("Consultas", [
        ("personal.lista", "Personal", "personal", "ver_personal", None),
        ("marcaciones.historial", "Marcaciones", "marcaciones", "ver_marcaciones", None),
        ("novedades.lista", "Permisos y horas extras", "novedades", "ver_novedades", None),
        ("novedades.horarios", "Horarios y turnos", "horarios", "ver_horarios", None),
        ("area.extras", "Horas extras", "tendencia", "aprobar_novedades", None),
    ]),
    ("Informes", [
        ("informes.parte_diario", "Parte diario", "parte", "ver_parte_diario", None),
        ("indicadores.tablero", "Indicadores", "indicadores", "ver_indicadores", None),
        ("nomina.resumen", "Resumen de nómina", "nomina", "ver_nomina", None),
        ("cierre.ver", "Cierre de periodo", "cierre", ("ver_nomina", "cerrar_periodo"), None),
    ]),
    ("Sistema", [
        ("cuentas.usuarios", "Cuentas y roles", "cuentas", ("administrar_usuarios", "administrar_roles"), None),
        ("parametros.editar", "Parámetros y feriados", "ajustes", "administrar_parametros", None),
        ("auditoria.linea_tiempo", "Trazabilidad", "trazabilidad", "ver_auditoria", None),
        ("respaldos.lista", "Respaldos", "escudo", "administrar_respaldos", None),
    ]),
    ("Ayuda", [
        ("ayuda.inicio", "Ayuda y recorrido", "ayuda", None, None),
    ]),
]


# ---------------------------------------------------------------------------
# Usuario y permisos de la petición actual
# ---------------------------------------------------------------------------

def usuario_actual():
    """Datos del usuario que inició sesión (rol, estado y permisos). Se leen una vez por petición."""
    if "usuario_actual" in g:
        return g.usuario_actual
    g.usuario_actual = None
    if "id_usuario" in session:
        db = get_db()
        fila = usuario_modelo.de_la_sesion(db, session["id_usuario"])
        if fila:
            permisos = usuario_modelo.permisos_de_rol(db, fila["id_rol"])
            g.usuario_actual = {**dict(fila), "permisos": permisos}
    return g.usuario_actual


def permisos_actuales():
    """Conjunto de permisos del usuario actual."""
    u = usuario_actual()
    return u["permisos"] if u else set()


def tiene_permiso(*codigos):
    """True si el usuario tiene al menos uno de los permisos indicados. En el HTML se usa como puede(...)."""
    actuales = permisos_actuales()
    return any(c in actuales for c in codigos)


def _permitido(permiso):
    """Revisa un permiso suelto, una lista de permisos o ninguno (None = cualquiera con sesión)."""
    if permiso is None:
        return True
    if isinstance(permiso, (tuple, list, set)):
        return tiene_permiso(*permiso)
    return tiene_permiso(permiso)


def menu_para(_id_rol=None):
    """Arma el menú lateral solo con las opciones que el usuario puede ver. Lo dibuja vistas/base.html."""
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
    """Candado de los controladores. Se pone encima de la función: @login_requerido("permiso").

    Revisa, en orden: 1) que haya sesión, 2) que la cuenta esté activa, 3) que no pasaron los minutos
    de inactividad (RNF-16), 4) que no tenga contraseña temporal y 5) que su rol tenga el permiso.
    `ademas` es un segundo permiso obligatorio (por ejemplo «exportar»).
    """
    def decorador(vista):
        """Recibe la función del controlador que se va a proteger."""
        @wraps(vista)
        def envoltura(*args, **kwargs):
            """Lo que se ejecuta antes de entrar a la pantalla."""
            if "id_usuario" not in session:
                return redirect(url_for("auth.login", siguiente=request.path))
            usuario = usuario_actual()
            if usuario is None or usuario["estado_cuenta"] != "ACTIVA":
                session.clear()
                flash("Tu cuenta no está activa. Consulta con el administrador.", "error")
                return redirect(url_for("auth.login"))
            # RNF-16: cierre por inactividad (minutos configurables)
            ultima = session.get("ultima_actividad")
            limite = timedelta(minutes=parametros_servicio.entero("minutos_inactividad"))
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
    """RF-02-3 / RN-14: departamento al que está limitado el usuario, o None si ve todos.
    Si no tiene departamento asignado devuelve -1 (no ve a nadie).
    """
    if tiene_permiso("ver_todos_departamentos"):
        return None
    u = usuario_actual()
    return (u and u["id_departamento"]) or -1


def alcance_departamentos(db, depto_pedido):
    """Aplica ese límite a un filtro. Devuelve (departamento, departamentos visibles, forzado)."""
    departamentos = colaborador_modelo.departamentos(db)
    forzado = departamento_forzado()
    if forzado:
        return forzado, [d for d in departamentos if d["id_departamento"] == forzado], forzado
    return depto_pedido, departamentos, None

# ---------------------------------------------------------------------------
# Sprint 4 · SCRUM-42: protección CSRF para los formularios que cambian datos de asistencia.
# Cada sesión tiene un token secreto; el formulario lo envía en un campo oculto y el servidor
# rechaza el envío (400) si no coincide. Así otra página no puede enviar una corrección
# usando la sesión abierta del usuario.
# ---------------------------------------------------------------------------

CAMPO_CSRF = "csrf_token"


def token_csrf():
    """Devuelve el token CSRF de la sesión (lo crea la primera vez). Se usa en las plantillas."""
    if CAMPO_CSRF not in session:
        session[CAMPO_CSRF] = secrets.token_urlsafe(32)
    return session[CAMPO_CSRF]


def csrf_valido():
    """True si el formulario recibido trae el mismo token que la sesión."""
    esperado = session.get(CAMPO_CSRF, "")
    recibido = request.form.get(CAMPO_CSRF, "")
    return bool(esperado) and hmac.compare_digest(esperado, recibido)
