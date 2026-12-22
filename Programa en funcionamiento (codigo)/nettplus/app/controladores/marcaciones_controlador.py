"""CONTROLADOR · Historial de asistencia (módulo M2: RF-02-5 a RF-02-7)

Direcciones (URL): /marcaciones/...
Pantallas (HTML):  vistas/pantallas/marcaciones/historial.html

Sprint 4 · SCRUM-42 (RF-05-5): desde el historial se agregan, modifican o anulan marcaciones
(dirección POST /marcaciones/corregir). Pide el permiso «corregir_marcaciones», el token CSRF y un motivo.
"""
from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo, colaborador_modelo, correccion_modelo
from app.seguridad import csrf_valido, departamento_forzado, login_requerido, tiene_permiso
from app.servicios import correccion_servicio, estadisticas_servicio, exportar_servicio
from app.servicios.asistencia_servicio import formato_fecha
from app.servicios.periodo_servicio import a_fecha, periodo_de, ultimos_periodos

bp = Blueprint("marcaciones", __name__, url_prefix="/marcaciones")

MAXIMO_PDF = 3000  # más filas harían un PDF de cientos de páginas


def _filtros(db):
    """Lee los filtros de la URL. Lo usan la consulta y la exportación, así exportan lo mismo."""
    args = request.args
    desde, hasta = args.get("desde", ""), args.get("hasta", "")
    periodo = args.get("periodo", "")
    if periodo:  # RN-04: periodo de corte 21–20
        inicio = a_fecha(periodo)
        if inicio:
            ini, fin = periodo_de(inicio)
            desde, hasta = ini.isoformat(), fin.isoformat()
    error = None
    if desde and hasta and desde > hasta:  # RN-05
        error = "La fecha inicial no puede ser mayor que la final."
        desde = hasta = ""
    depto = args.get("departamento", type=int)
    departamentos = colaborador_modelo.departamentos(db)
    forzado = departamento_forzado()  # RF-02-3: el Jefe de área solo consulta su departamento
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return {"desde": desde, "hasta": hasta, "periodo": periodo, "error": error, "depto": depto,
            "departamentos": departamentos, "q": args.get("q", "").strip(), "forzado": forzado}


@bp.route("/")
@login_requerido("ver_marcaciones")
def historial():
    """SE LLEGA DESDE: menú «Marcaciones», o «Ver historial» en Personal
    HACE:           busca las marcaciones según los filtros, de 25 en 25
    MANDA A:        marcaciones/historial.html
    """
    db = get_db()
    f = _filtros(db)
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = current_app.config["POR_PAGINA"]
    filas, total = asistencia_modelo.historial(db, f["desde"] or None, f["hasta"] or None, f["depto"], f["q"],
                                             por_pagina, (pagina - 1) * por_pagina)
    colaborador = colaborador_modelo.obtener(db, f["q"]) if f["q"] else None
    if colaborador and f["forzado"] and colaborador["id_departamento"] != f["forzado"]:
        colaborador = None
    # Sprint 4: correcciones registradas del colaborador consultado (antes / después / motivo / quién)
    correcciones = []
    if colaborador and tiene_permiso("corregir_marcaciones"):
        correcciones = correccion_modelo.listar_por_colaborador(db, colaborador["id_colaborador"],
                                                                f["desde"] or None, f["hasta"] or None)
    return render_template(
        "pantallas/marcaciones/historial.html", filas=filas, total=total, pagina=pagina,
        paginas=max((total + por_pagina - 1) // por_pagina, 1), desde=f["desde"], hasta=f["hasta"], q=f["q"],
        depto=f["depto"], periodo=f["periodo"], periodos=ultimos_periodos(), error=f["error"],
        departamentos=f["departamentos"], colaborador=colaborador, correcciones=correcciones,
        atrasos=estadisticas_servicio.atrasos_por_marcacion(db, filas),
    )


@bp.route("/exportar")
@login_requerido("ver_marcaciones", ademas="exportar")
def exportar():
    """SE LLEGA DESDE: botón «Exportar a Excel» de Marcaciones
    HACE:           busca todas las marcaciones filtradas (RF-04-6)
    MANDA A:        descarga un .xlsx
    """
    db = get_db()
    f = _filtros(db)
    filas, total = asistencia_modelo.historial(db, f["desde"] or None, f["hasta"] or None, f["depto"], f["q"], 1_000_000, 0)
    if exportar_servicio.formato_pedido() == exportar_servicio.FORMATO_PDF and total > MAXIMO_PDF:
        flash(f"Son {total} marcaciones: para PDF filtra hasta {MAXIMO_PDF} (por corte, área o persona) o usa Excel.", "aviso")
        return redirect(url_for("marcaciones.historial", **{k: v for k, v in request.args.items() if k != "formato"}))
    atrasos = estadisticas_servicio.atrasos_por_marcacion(db, filas)
    nombre_depto = next((d["nombre"] for d in f["departamentos"] if d["id_departamento"] == f["depto"]), "")
    subtitulo = exportar_servicio.texto_filtros(
        Desde=formato_fecha(f["desde"]) if f["desde"] else "", Hasta=formato_fecha(f["hasta"]) if f["hasta"] else "",
        Departamento=nombre_depto, Colaborador=f["q"])
    datos = [(formato_fecha(r["fecha"]), r["hora_marcacion"], r["tipo_marcacion"], r["id_colaborador"], r["nombres"],
              r["departamento"] or "", *(atrasos.get(r["id_registro"]) or ("", "")), r["forma_marcacion"] or "", r["fuente"] or "") for r in filas]
    encabezados = ["Fecha", "Hora", "Marcación", "Código", "Colaborador", "Departamento", "Atraso (min)", "Atraso en",
                   "Forma", "Fuente"]
    sufijo = f"_{f['desde']}_a_{f['hasta']}" if f["desde"] and f["hasta"] else ""
    return exportar_servicio.enviar_reporte(db, "Marcaciones", subtitulo, encabezados, datos, nombre_base=f"marcaciones{sufijo}",
                                            detalle=f"{total} marcaciones. {subtitulo}", pantalla_de_origen="marcaciones.historial")


@bp.route("/corregir", methods=["POST"])
@login_requerido("ver_marcaciones", ademas="corregir_marcaciones")
def corregir():
    """SE LLEGA DESDE: «Agregar marcación» o «Corregir» (Modificar / Anular) en Marcaciones (Sprint 4 · SCRUM-42)
    HACE:           valida el token CSRF y registra la corrección con su motivo (correccion_servicio)
    MANDA A:        de vuelta al historial, con los mismos filtros que tenía el usuario
    """
    if not csrf_valido():
        abort(400)
    try:
        correccion_servicio.registrar_correccion(get_db(), session["id_usuario"], departamento_forzado(), request.form)
        flash("Corrección registrada. La marcación original se conserva en la trazabilidad.", "exito")
    except correccion_servicio.FueraDeAlcance:
        abort(403)
    except correccion_servicio.CorreccionNoValida as error:
        flash(str(error), "error")
    return redirect(_volver_al_historial(request.form.get("volver")))


def _volver_al_historial(direccion):
    """Solo se vuelve a una dirección del propio historial (evita redirigir a otro sitio)."""
    partes = urlsplit(direccion or "")
    historial = url_for("marcaciones.historial")
    if not partes.scheme and not partes.netloc and partes.path == historial:
        return historial + (f"?{partes.query}" if partes.query else "")
    return historial
