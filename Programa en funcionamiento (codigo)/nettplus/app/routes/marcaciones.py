"""M2 Historial de asistencia (RF-02-5, RF-02-6, RF-02-7) y su exportación a Excel (RF-04-6, Sprint 3)."""
from flask import Blueprint, current_app, render_template, request

from app.db import get_db
from app.repositories import asistencia_repo, colaborador_repo
from app.seguridad import departamento_forzado, login_requerido
from app.services import exportar_service
from app.services.asistencia_service import formato_fecha
from app.services.periodo import a_fecha, periodo_de, ultimos_periodos

bp = Blueprint("marcaciones", __name__, url_prefix="/marcaciones")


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
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_forzado()  # RF-02-3: el Jefe de área solo consulta su departamento
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return {"desde": desde, "hasta": hasta, "periodo": periodo, "error": error, "depto": depto,
            "departamentos": departamentos, "q": args.get("q", "").strip(), "forzado": forzado}


@bp.route("/")
@login_requerido("ver_marcaciones")
def historial():
    from flask import session
    from secrets import token_urlsafe
    session.setdefault("csrf_correccion", token_urlsafe(32))
    db = get_db()
    f = _filtros(db)
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = current_app.config["POR_PAGINA"]
    filas, total = asistencia_repo.historial(db, f["desde"] or None, f["hasta"] or None, f["depto"], f["q"],
                                             por_pagina, (pagina - 1) * por_pagina)
    colaborador = colaborador_repo.obtener(db, f["q"]) if f["q"] else None
    if colaborador and f["forzado"] and colaborador["id_departamento"] != f["forzado"]:
        colaborador = None
    return render_template(
        "marcaciones/historial.html", filas=filas, total=total, pagina=pagina,
        paginas=max((total + por_pagina - 1) // por_pagina, 1), desde=f["desde"], hasta=f["hasta"], q=f["q"],
        depto=f["depto"], periodo=f["periodo"], periodos=ultimos_periodos(), error=f["error"],
        departamentos=f["departamentos"], colaborador=colaborador,
    )


@bp.route("/exportar")
@login_requerido("ver_marcaciones", ademas="exportar")
def exportar():
    """RF-04-6: exporta todas las marcaciones que cumplen los filtros (sin paginar)."""
    db = get_db()
    f = _filtros(db)
    filas, total = asistencia_repo.historial(db, f["desde"] or None, f["hasta"] or None, f["depto"], f["q"], 1_000_000, 0)
    nombre_depto = next((d["nombre"] for d in f["departamentos"] if d["id_departamento"] == f["depto"]), "")
    subtitulo = exportar_service.texto_filtros(
        Desde=formato_fecha(f["desde"]) if f["desde"] else "", Hasta=formato_fecha(f["hasta"]) if f["hasta"] else "",
        Departamento=nombre_depto, Colaborador=f["q"])
    datos = [(formato_fecha(r["fecha"]), r["hora_marcacion"], r["tipo_marcacion"], r["id_colaborador"], r["nombres"],
              r["departamento"] or "", r["forma_marcacion"] or "", r["fuente"] or "") for r in filas]
    wb = exportar_service.libro("Marcaciones", subtitulo,
                                ["Fecha", "Hora", "Marcación", "Código", "Colaborador", "Departamento", "Forma", "Fuente"], datos)
    sufijo = f"_{f['desde']}_a_{f['hasta']}" if f["desde"] and f["hasta"] else ""
    return exportar_service.enviar(db, wb, f"marcaciones{sufijo}.xlsx", f"{total} marcaciones. {subtitulo}")


@bp.route('/corregir', methods=['POST'])
@login_requerido('ver_marcaciones', ademas='corregir_marcaciones')
def corregir():
    from flask import abort, flash, redirect, session, url_for
    from hmac import compare_digest
    from app.services.correccion_service import corregir as aplicar
    token = session.get('csrf_correccion','')
    if not token or not compare_digest(token, request.form.get('csrf','')):
        abort(400)
    try:
        aplicar(get_db(), session['id_usuario'], departamento_forzado(), request.form)
        flash('Corrección registrada.', 'exito')
    except PermissionError:
        abort(403)
    except ValueError as e:
        flash(str(e), 'error')
    return redirect(url_for('marcaciones.historial', q=request.form.get('id_colaborador','')))
