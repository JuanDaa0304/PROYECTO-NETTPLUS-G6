"""M2 Gestión de colaboradores (RF-02-3, RF-02-4), ficha con estadísticas por persona y notas internas.
Exportación a Excel (RF-04-6). Quien no ve todos los departamentos solo ve el suyo."""
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.db import get_db
from app.repositories import asistencia_repo, auditoria_repo, colaborador_repo, novedad_repo
from app.routes._filtros import periodo_y_alcance
from app.seguridad import departamento_forzado, login_requerido, usuario_actual
from app.services import estadisticas_service as est
from app.services import exportar_service
from app.services.asistencia_service import formato_fecha
from app.services.periodo import nombre_periodo, periodo_anterior

bp = Blueprint("personal", __name__, url_prefix="/personal")


def _consulta(db):
    texto = request.args.get("q", "").strip()
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_forzado()
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return texto, depto, departamentos, forzado


def _ordenar(colaboradores, stats, orden):
    if orden in ("puntualidad", "atrasos", "faltas"):
        clave = {"puntualidad": lambda c: (stats.get(c["id_colaborador"], {}).get("puntualidad_pct") or -1),
                 "atrasos": lambda c: -(stats.get(c["id_colaborador"], {}).get("atrasos") or 0),
                 "faltas": lambda c: -(stats.get(c["id_colaborador"], {}).get("faltas") or 0)}[orden]
        colaboradores = sorted(colaboradores, key=clave)
    return colaboradores


@bp.route("/")
@login_requerido("ver_personal")
def lista():
    db = get_db()
    texto, depto, departamentos, forzado = _consulta(db)
    colaboradores = colaborador_repo.listar(db, texto, depto)
    # Estadísticas de cada persona en el corte de referencia
    ini, fin = est.periodo_referencia(db)
    ev = est.evaluar(db, ini, fin, depto)
    stats = {c["id_colaborador"]: c["totales"] for c in ev["colaboradores"]}
    orden = request.args.get("orden", "")
    colaboradores = _ordenar(colaboradores, stats, orden)
    return render_template("personal/lista.html", colaboradores=colaboradores, departamentos=departamentos, q=texto,
                           depto=depto, solo_su_area=bool(forzado), stats=stats, periodo=nombre_periodo(ini, fin),
                           periodo_clave=ini.isoformat(), orden=orden)


@bp.route("/<id_colaborador>")
@login_requerido("ver_personal")
def ficha(id_colaborador):
    """Ficha del colaborador: indicadores del corte, calendario de colores, comparación con el corte anterior,
    horario vigente, solicitudes, marcaciones y notas internas."""
    db = get_db()
    colaborador = colaborador_repo.obtener(db, id_colaborador)
    forzado = departamento_forzado()
    if colaborador is None or (forzado and colaborador["id_departamento"] != forzado):
        abort(404)
    p = periodo_y_alcance(db)
    ev = est.evaluar(db, p["inicio"], p["fin"], id_colaborador=id_colaborador)
    datos = ev["colaboradores"][0] if ev["colaboradores"] else None
    a_ini, a_fin = periodo_anterior(p["inicio"])
    ev_ant = est.evaluar(db, a_ini, a_fin, id_colaborador=id_colaborador)
    anterior = ev_ant["colaboradores"][0]["totales"] if ev_ant["colaboradores"] else None
    tendencia = []
    ini = p["inicio"]
    for _ in range(6):
        i, f = ini, est.periodo_de(ini)[1]
        e = est.evaluar(db, i, f, id_colaborador=id_colaborador)
        if e["colaboradores"] and e["colaboradores"][0]["totales"]["evaluados"]:
            tendencia.append({"periodo": nombre_periodo(i, f), **e["colaboradores"][0]["totales"]})
        ini = periodo_anterior(ini)[0]
    horario = db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? AND fecha_inicio_vigencia <= date('now') "
        "AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= date('now')) ORDER BY fecha_inicio_vigencia DESC LIMIT 1",
        (id_colaborador,)).fetchone() or db.execute(
        "SELECT * FROM horarios WHERE id_colaborador = ? ORDER BY fecha_inicio_vigencia DESC LIMIT 1", (id_colaborador,)).fetchone()
    novedades = novedad_repo.listar(db, id_colaborador, None, desde=p["inicio"].isoformat(), hasta=p["fin"].isoformat())
    novedades = [n for n in novedades if n["id_colaborador"] == id_colaborador]
    marcaciones, _ = asistencia_repo.historial(db, p["inicio"].isoformat(), p["fin"].isoformat(), None, id_colaborador, 400, 0)
    marcaciones = [m for m in marcaciones if m["id_colaborador"] == id_colaborador]
    notas = db.execute("SELECT n.*, u.nombre AS autor FROM notas_colaborador n LEFT JOIN usuarios u ON u.id_usuario = n.id_usuario "
                       "WHERE n.id_colaborador = ? ORDER BY n.id_nota DESC", (id_colaborador,)).fetchall()
    return render_template("personal/ficha.html", c=colaborador, p=p, datos=datos, t=datos["totales"] if datos else None,
                           anterior=anterior, nombre_anterior=nombre_periodo(a_ini, a_fin), tendencia=tendencia[::-1],
                           semanas=est.semanas(p["inicio"], p["fin"]), estados=est.ESTADOS, horario=horario,
                           novedades=novedades, marcaciones=marcaciones, notas=notas)


@bp.route("/<id_colaborador>/notas", methods=["POST"])
@login_requerido("gestionar_notas")
def agregar_nota(id_colaborador):
    db = get_db()
    colaborador = colaborador_repo.obtener(db, id_colaborador)
    forzado = departamento_forzado()
    if colaborador is None or (forzado and colaborador["id_departamento"] != forzado):
        abort(404)
    texto = request.form.get("texto", "").strip()[:500]
    if texto:
        db.execute("INSERT INTO notas_colaborador (id_colaborador, id_usuario, texto) VALUES (?, ?, ?)",
                   (id_colaborador, session["id_usuario"], texto))
        auditoria_repo.registrar(db, session["id_usuario"], "NOTA_AGREGADA", f"{colaborador['nombres']} ({id_colaborador}): {texto[:80]}")
        db.commit()
        flash("Nota guardada.", "exito")
    else:
        flash("Escribe el texto de la nota.", "error")
    return redirect(url_for("personal.ficha", id_colaborador=id_colaborador, **({"periodo": request.form["periodo"]} if request.form.get("periodo") else {})) + "#notas")


@bp.route("/<id_colaborador>/notas/<int:id_nota>/eliminar", methods=["POST"])
@login_requerido("gestionar_notas")
def eliminar_nota(id_colaborador, id_nota):
    db = get_db()
    nota = db.execute("SELECT * FROM notas_colaborador WHERE id_nota = ? AND id_colaborador = ?", (id_nota, id_colaborador)).fetchone()
    if nota is None:
        abort(404)
    if nota["id_usuario"] != usuario_actual()["id_usuario"]:
        flash("Solo quien escribió la nota puede eliminarla.", "error")
    else:
        db.execute("DELETE FROM notas_colaborador WHERE id_nota = ?", (id_nota,))
        auditoria_repo.registrar(db, session["id_usuario"], "NOTA_ELIMINADA", f"{id_colaborador}: {nota['texto'][:80]}")
        db.commit()
        flash("Nota eliminada.", "exito")
    return redirect(url_for("personal.ficha", id_colaborador=id_colaborador) + "#notas")


@bp.route("/exportar")
@login_requerido("ver_personal", ademas="exportar")
def exportar():
    db = get_db()
    texto, depto, departamentos, _ = _consulta(db)
    filas = colaborador_repo.listar(db, texto, depto)
    ini, fin = est.periodo_referencia(db)
    stats = {c["id_colaborador"]: c["totales"] for c in est.evaluar(db, ini, fin, depto)["colaboradores"]}
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "Sin departamento asignado" if depto == -1 else "Todos")
    subtitulo = exportar_service.texto_filtros(Departamento=nombre_depto, Búsqueda=texto) + f" · Estadísticas del corte {nombre_periodo(ini, fin)}"
    orden = request.args.get("orden", "")
    filas = _ordenar(filas, stats, orden)
    datos = []
    for c in filas:
        t = stats.get(c["id_colaborador"], {})
        datos.append((c["id_colaborador"], c["nombres"], c["departamento"] or "", c["estado_laboral"].capitalize(),
                      c["marcaciones"], formato_fecha(c["ultima_fecha"]) if c["ultima_fecha"] else "",
                      t.get("asistencia_pct"), t.get("puntualidad_pct"), t.get("atrasos"), t.get("faltas")))
    wb = exportar_service.libro("Personal", subtitulo,
                                ["Código", "Nombres", "Departamento", "Estado", "Marcaciones", "Última marcación",
                                 "Asistencia %", "Puntualidad %", "Atrasos", "Faltas"], datos)
    return exportar_service.enviar_formato(db, wb, "personal.xlsx", f"{len(filas)} colaboradores. {subtitulo}", request.args.get("formato"))
