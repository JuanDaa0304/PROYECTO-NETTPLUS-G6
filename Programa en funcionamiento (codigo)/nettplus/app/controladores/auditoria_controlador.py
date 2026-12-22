"""CONTROLADOR · Trazabilidad: quién hizo qué y cuándo (RF-05-6, RF-05-7)

Direcciones (URL): /trazabilidad/...
Pantallas (HTML):  vistas/pantallas/auditoria/linea_tiempo.html
"""
from flask import Blueprint, current_app, render_template, request

from app.modelos import auditoria_modelo, usuario_modelo
from app.modelos.base_datos import get_db
from app.seguridad import login_requerido
from app.servicios import exportar_servicio
from app.servicios.asistencia_servicio import formato_fecha

bp = Blueprint("auditoria", __name__, url_prefix="/trazabilidad")

ACCIONES = {
    "INICIO_SESION": ("Inició sesión", "acceso"), "CIERRE_SESION": ("Cerró sesión", "acceso"),
    "ACCESO_RECHAZADO": ("Acceso rechazado", "peligro"), "IMPORTACION": ("Cargó un archivo", "carga"),
    "EXPORTACION": ("Exportó a Excel", "exporta"), "EXPORTACION_PDF": ("Exportó a PDF", "exporta"),
    "CORRECCION_MARCACION": ("Corrigió una marcación", "admin"), "USUARIO_CREADO": ("Creó una cuenta", "admin"),
    "USUARIO_EDITADO": ("Editó una cuenta", "admin"), "CLAVE_RESTABLECIDA": ("Restableció una contraseña", "admin"),
    "CAMBIO_CLAVE": ("Cambió su contraseña", "acceso"), "ROL_CREADO": ("Creó un rol", "admin"),
    "ROL_EDITADO": ("Cambió permisos de un rol", "admin"), "ROL_ELIMINADO": ("Eliminó un rol", "admin"),
    "PARAMETROS_EDITADOS": ("Cambió parámetros", "admin"), "FERIADO_AGREGADO": ("Agregó un feriado", "admin"),
    "FERIADO_ELIMINADO": ("Eliminó un feriado", "admin"), "NOTA_AGREGADA": ("Escribió una nota", "nota"),
    "NOTA_ELIMINADA": ("Eliminó una nota", "nota"),
    "TURNO_CREADO": ("Creó un turno", "admin"), "TURNO_EDITADO": ("Editó un turno", "admin"),
    "TURNO_ASIGNADO": ("Asignó un turno", "admin"), "TURNO_TERMINADO": ("Cambió el fin de un turno", "admin"),
    "TURNO_QUITADO": ("Quitó un turno", "admin"), "SOLICITUD_REGISTRADA": ("Registró una solicitud", "nota"),
    "SOLICITUD_DECIDIDA": ("Decidió una solicitud", "admin"), "HORAS_EXTRAS_DECIDIDAS": ("Decidió horas extras", "admin"),
    "NOVEDAD_REVISADA": ("Revisó novedades", "nota"), "PERIODO_CERRADO": ("Cerró un periodo", "peligro"),
    "PERIODO_REABIERTO": ("Reabrió un periodo", "peligro"), "RESPALDO_CREADO": ("Creó un respaldo", "admin"),
    "RESPALDO_DESCARGADO": ("Descargó un respaldo", "exporta"),
}


def _leer_filtros():
    """Lee los filtros de la URL."""
    a = request.args
    return {"accion": a.get("accion", ""), "usuario": a.get("usuario", type=int), "desde": a.get("desde", ""),
            "hasta": a.get("hasta", ""), "q": a.get("q", "").strip()}


@bp.route("/")
@login_requerido("ver_auditoria")
def linea_tiempo():
    """SE LLEGA DESDE: menú «Trazabilidad»
    HACE:           busca los eventos y los agrupa por día
    MANDA A:        auditoria/linea_tiempo.html
    """
    db = get_db()
    f = _leer_filtros()
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = current_app.config["POR_PAGINA"] * 2
    total = auditoria_modelo.contar(db, f)
    eventos = auditoria_modelo.listar(db, f, por_pagina, (pagina - 1) * por_pagina)
    por_accion = auditoria_modelo.contar_por_accion(db, f)
    dias = {}
    for e in eventos:
        dias.setdefault(e["fecha_hora"][:10], []).append(e)
    usuarios = usuario_modelo.nombres(db)
    return render_template("pantallas/auditoria/linea_tiempo.html", dias=dias, f=f, total=total, pagina=pagina,
                           paginas=max((total + por_pagina - 1) // por_pagina, 1), acciones=ACCIONES,
                           usuarios=usuarios, por_accion=por_accion)


@bp.route("/exportar")
@login_requerido("ver_auditoria", ademas="exportar")
def exportar():
    """SE LLEGA DESDE: botón «Exportar a Excel» de Trazabilidad
    HACE:           arma el Excel con los mismos filtros
    MANDA A:        descarga trazabilidad.xlsx
    """
    db = get_db()
    f = _leer_filtros()
    filas = auditoria_modelo.listar(db, f)
    subtitulo = exportar_servicio.texto_filtros(Acción=ACCIONES.get(f["accion"], (f["accion"],))[0] if f["accion"] else "",
                                               Desde=formato_fecha(f["desde"]) if f["desde"] else "",
                                               Hasta=formato_fecha(f["hasta"]) if f["hasta"] else "", Texto=f["q"])
    datos = [(e["fecha_hora"], e["usuario"] or "—", ACCIONES.get(e["accion"], (e["accion"],))[0], e["detalle"] or "")
             for e in filas]
    wb = exportar_servicio.libro("Trazabilidad", subtitulo, ["Fecha y hora", "Usuario", "Acción", "Detalle"], datos)
    return exportar_servicio.enviar(db, wb, "trazabilidad.xlsx", f"{len(filas)} eventos. {subtitulo}")
