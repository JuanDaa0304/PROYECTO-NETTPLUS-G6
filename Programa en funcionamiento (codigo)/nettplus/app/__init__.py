"""ARRANQUE de la aplicación NettPlus (Flask).

run.py llama a create_app(), que arma el sistema:
  1. prepara la base de datos,
  2. conecta los controladores (cada uno atiende sus direcciones URL),
  3. deja listos los datos y formatos que usan todas las pantallas.

Las pantallas HTML están en la carpeta «vistas».
"""
import json
from datetime import date

from flask import Flask, render_template, session
from werkzeug.middleware.proxy_fix import ProxyFix

from app import seguridad
from app.configuracion import Config
from app.controladores import CONTROLADORES
from app.servicios.datos_demo_servicio import registrar_comando
from app.modelos.base_datos import init_db
from app.servicios import parametros_servicio, respaldos_servicio
from app.servicios.asistencia_servicio import formato_fecha, formato_fecha_hora
from app.servicios.periodo_servicio import nombre_periodo, periodo_de


def create_app(config=Config):
    """Crea y configura la aplicación. Es lo primero que se ejecuta."""
    # MVC: las Vistas (HTML) están en app/vistas y los recursos (CSS, JS, imágenes) en app/recursos
    app = Flask(__name__, template_folder="vistas", static_folder="recursos", static_url_path="/recursos")
    app.config.from_object(config)
    init_db(app)

    # Cada controlador atiende un grupo de direcciones (URL)
    for controlador in CONTROLADORES:
        app.register_blueprint(controlador.bp)

    _registrar_proteccion(app)
    _registrar_datos_comunes(app)
    _registrar_formatos(app)
    _registrar_errores(app)
    registrar_comando(app)
    return app


def _registrar_proteccion(app):
    """Sprint 5 · SCRUM-45: HTTPS (RNF-03), cabeceras seguras y respaldo diario (RNF-05, RNF-06)."""
    if app.config["HTTPS"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
        app.config["SESSION_COOKIE_SECURE"] = True

    @app.before_request
    def respaldo_del_dia():
        """El primer uso de cada día crea una copia de la base."""
        respaldos_servicio.diario(app)

    @app.after_request
    def cabeceras_seguras(respuesta):
        """Evita que otra página incruste el sistema y, con HTTPS, obliga a usarlo."""
        respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
        respuesta.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if app.config["HTTPS"]:
            respuesta.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return respuesta


def _registrar_datos_comunes(app):
    """Datos que toda pantalla necesita: el menú lateral, el usuario y el periodo de corte."""
    @app.context_processor
    def datos_layout():
        """Se ejecuta antes de dibujar cada pantalla. Lo usa vistas/base.html."""
        if "id_usuario" not in session:
            return {}
        usuario = seguridad.usuario_actual()
        if usuario is None:
            return {}
        hoy = date.today()
        ini, fin = periodo_de(hoy)
        total = (fin - ini).days + 1
        dia = (hoy - ini).days + 1
        return {
            "menu": seguridad.menu_para(), "usuario": usuario, "puede": seguridad.tiene_permiso,
            "param": parametros_servicio.todos(), "periodo_actual": nombre_periodo(ini, fin),
            "corte_dia": dia, "corte_total": total, "corte_pct": round(dia * 100 / total),
            "solo_su_area_global": seguridad.departamento_forzado() is not None,
            "csrf_token": seguridad.token_csrf,  # Sprint 4: campo oculto de los formularios de corrección
        }


def _registrar_formatos(app):
    """Formatos que se usan en el HTML, por ejemplo {{ valor|fecha }}."""
    app.jinja_env.filters["fecha"] = formato_fecha
    app.jinja_env.filters["fechahora"] = formato_fecha_hora
    app.jinja_env.filters["from_json"] = json.loads  # Sprint 4: lee el «antes» guardado en cada corrección

    @app.template_filter("dia_corto")
    def dia_corto(iso):
        """2026-11-03 -> «mar 03/11»."""
        try:
            d = date.fromisoformat(iso)
        except (TypeError, ValueError):
            return iso
        return f"{['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'][d.weekday()]} {d.day:02d}/{d.month:02d}"

    @app.template_filter("signo")
    def signo(valor):
        """Pone + o - a una diferencia (flechas de los indicadores)."""
        if valor is None:
            return ""
        return f"+{valor:g}" if valor > 0 else f"{valor:g}"


def _registrar_errores(app):
    """Pantallas de error."""
    @app.errorhandler(403)
    def sin_acceso(_e):
        """El dato no pertenece al alcance del usuario (403)."""
        return render_template("comunes/errores/error.html", codigo=403, mensaje="No tienes acceso a esa información."), 403

    @app.errorhandler(404)
    def no_encontrado(_e):
        """La dirección no existe (404)."""
        return render_template("comunes/errores/error.html", codigo=404, mensaje="La página que buscas no existe."), 404

    @app.errorhandler(413)
    def archivo_grande(_e):
        """El Excel pesa más de 10 MB (413)."""
        return render_template("comunes/errores/error.html", codigo=413, mensaje="El archivo supera el límite de 10 MB."), 413
