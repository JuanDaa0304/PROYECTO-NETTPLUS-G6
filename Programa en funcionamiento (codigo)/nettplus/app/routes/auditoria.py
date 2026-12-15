"""Trazabilidad (RF-05-6 / RF-05-7): línea de tiempo de cargas, exportaciones, accesos y cambios."""
from flask import Blueprint, current_app, render_template, request

from app.db import get_db
from app.seguridad import login_requerido
from app.services import exportar_service
from app.services.asistencia_service import formato_fecha

bp = Blueprint("auditoria", __name__, url_prefix="/trazabilidad")

ACCIONES = {
    "INICIO_SESION": ("Inició sesión", "acceso"), "CIERRE_SESION": ("Cerró sesión", "acceso"),
    "ACCESO_RECHAZADO": ("Acceso rechazado", "peligro"), "IMPORTACION": ("Cargó un archivo", "carga"),
    "EXPORTACION": ("Exportó a Excel", "exporta"), "EXPORTACION_PDF": ("Exportó a PDF", "exporta"), "CORRECCION_MARCACION": ("Corrigió marcación", "admin"), "USUARIO_CREADO": ("Creó una cuenta", "admin"),
    "USUARIO_EDITADO": ("Editó una cuenta", "admin"), "CLAVE_RESTABLECIDA": ("Restableció una contraseña", "admin"),
    "CAMBIO_CLAVE": ("Cambió su contraseña", "acceso"), "ROL_CREADO": ("Creó un rol", "admin"),
    "ROL_EDITADO": ("Cambió permisos de un rol", "admin"), "ROL_ELIMINADO": ("Eliminó un rol", "admin"),
    "PARAMETROS_EDITADOS": ("Cambió parámetros", "admin"), "FERIADO_AGREGADO": ("Agregó un feriado", "admin"),
    "FERIADO_ELIMINADO": ("Eliminó un feriado", "admin"), "NOTA_AGREGADA": ("Escribió una nota", "nota"),
    "NOTA_ELIMINADA": ("Eliminó una nota", "nota"),
}


def _consulta(db):
    a = request.args
    f = {"accion": a.get("accion", ""), "usuario": a.get("usuario", type=int), "desde": a.get("desde", ""),
         "hasta": a.get("hasta", ""), "q": a.get("q", "").strip()}
    sql = ("FROM eventos_auditoria e LEFT JOIN usuarios u ON u.id_usuario = e.id_usuario WHERE 1 = 1")
    params = []
    if f["accion"]:
        sql += " AND e.accion = ?"; params.append(f["accion"])
    if f["usuario"]:
        sql += " AND e.id_usuario = ?"; params.append(f["usuario"])
    if f["desde"]:
        sql += " AND e.fecha_hora >= ?"; params.append(f["desde"])
    if f["hasta"]:
        sql += " AND e.fecha_hora < date(?, '+1 day')"; params.append(f["hasta"])
    if f["q"]:
        sql += " AND e.detalle LIKE ?"; params.append(f"%{f['q']}%")
    return f, sql, params


@bp.route("/")
@login_requerido("ver_auditoria")
def linea_tiempo():
    db = get_db()
    f, sql, params = _consulta(db)
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = current_app.config["POR_PAGINA"] * 2
    total = db.execute("SELECT COUNT(*) " + sql, params).fetchone()[0]
    eventos = db.execute("SELECT e.*, u.nombre AS usuario, u.nombre_usuario " + sql +
                         " ORDER BY e.id_evento DESC LIMIT ? OFFSET ?", params + [por_pagina, (pagina - 1) * por_pagina]).fetchall()
    por_accion = db.execute("SELECT e.accion, COUNT(*) AS n " + sql + " GROUP BY e.accion ORDER BY n DESC", params).fetchall()
    dias = {}
    for e in eventos:
        dias.setdefault(e["fecha_hora"][:10], []).append(e)
    usuarios = db.execute("SELECT id_usuario, nombre FROM usuarios ORDER BY nombre").fetchall()
    return render_template("auditoria/linea_tiempo.html", dias=dias, f=f, total=total, pagina=pagina,
                           paginas=max((total + por_pagina - 1) // por_pagina, 1), acciones=ACCIONES,
                           usuarios=usuarios, por_accion=por_accion)


@bp.route("/exportar")
@login_requerido("ver_auditoria", ademas="exportar")
def exportar():
    db = get_db()
    f, sql, params = _consulta(db)
    filas = db.execute("SELECT e.*, u.nombre AS usuario " + sql + " ORDER BY e.id_evento DESC", params).fetchall()
    subtitulo = exportar_service.texto_filtros(Acción=ACCIONES.get(f["accion"], (f["accion"],))[0] if f["accion"] else "",
                                               Desde=formato_fecha(f["desde"]) if f["desde"] else "",
                                               Hasta=formato_fecha(f["hasta"]) if f["hasta"] else "", Texto=f["q"])
    datos = [(e["fecha_hora"], e["usuario"] or "—", ACCIONES.get(e["accion"], (e["accion"],))[0], e["detalle"] or "")
             for e in filas]
    wb = exportar_service.libro("Trazabilidad", subtitulo, ["Fecha y hora", "Usuario", "Acción", "Detalle"], datos)
    return exportar_service.enviar(db, wb, "trazabilidad.xlsx", f"{len(filas)} eventos. {subtitulo}")
