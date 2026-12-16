"""Fábrica de la aplicación NettPlus (Flask)."""
from datetime import date

from flask import Flask, render_template, session

from app.config import Config
from app.db import init_db


def create_app(config=Config):
    app = Flask(__name__)
    app.config.from_object(config)
    init_db(app)

    from app.routes import (alertas, auditoria, auth, ayuda, buscar, cuentas, importacion, indicadores, informes,
                            marcaciones, nomina, novedades, panel, perfil, personal, sistema)
    from app.routes import parametros as rutas_parametros
    for modulo in (auth, panel, importacion, personal, marcaciones, novedades, informes, indicadores, nomina,
                   alertas, cuentas, rutas_parametros, auditoria, perfil, ayuda, buscar, sistema):
        app.register_blueprint(modulo.bp)

    from app import seguridad
    from app.services import parametros
    from app.services.asistencia_service import formato_fecha, formato_fecha_hora
    from app.services.periodo import nombre_periodo, periodo_de

    @app.context_processor
    def datos_layout():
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
            "param": parametros.todos(), "periodo_actual": nombre_periodo(ini, fin),
            "corte_dia": dia, "corte_total": total, "corte_pct": round(dia * 100 / total),
            "solo_su_area_global": seguridad.departamento_forzado() is not None,
        }

    app.jinja_env.filters["fecha"] = formato_fecha
    app.jinja_env.filters["fechahora"] = formato_fecha_hora

    @app.template_filter("dia_corto")
    def dia_corto(iso):
        try:
            d = date.fromisoformat(iso)
        except (TypeError, ValueError):
            return iso
        return f"{['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'][d.weekday()]} {d.day:02d}/{d.month:02d}"

    @app.template_filter("signo")
    def signo(valor):
        if valor is None:
            return ""
        return f"+{valor:g}" if valor > 0 else f"{valor:g}"

    @app.errorhandler(404)
    def no_encontrado(_e):
        return render_template("errores/error.html", codigo=404, mensaje="La página que buscas no existe."), 404

    @app.errorhandler(413)
    def archivo_grande(_e):
        return render_template("errores/error.html", codigo=413, mensaje="El archivo supera el límite de 10 MB."), 413

    from app.demo import registrar_comando
    registrar_comando(app)

    return app
