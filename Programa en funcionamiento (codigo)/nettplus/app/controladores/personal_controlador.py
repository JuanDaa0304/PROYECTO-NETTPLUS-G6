"""CONTROLADOR · Colaboradores y su ficha (módulo M2: RF-02-3, RF-02-4)

Direcciones (URL): /personal/...
Pantallas (HTML):  vistas/pantallas/personal/lista.html y vistas/pantallas/personal/ficha.html
"""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo, auditoria_modelo, colaborador_modelo, horario_modelo, nota_modelo, novedad_modelo, salida_modelo
from app.controladores.filtros_comunes import periodo_y_alcance
from app.seguridad import departamento_forzado, login_requerido, usuario_actual
from app.servicios import estadisticas_servicio, exportar_servicio, salidas_servicio
from app.servicios.asistencia_servicio import formato_fecha
from app.servicios.periodo_servicio import nombre_periodo, periodo_anterior, periodo_de
from app.servicios.turnos_servicio import texto_dias

bp = Blueprint("personal", __name__, url_prefix="/personal")


def _consulta(db):
    """Lee los filtros de la pantalla (texto, departamento y estado). Sin elegir estado se ven los activos."""
    texto = request.args.get("q", "").strip()
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_modelo.departamentos(db)
    forzado = departamento_forzado()
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    estado = {"inactivos": "INACTIVO", "todos": ""}.get(request.args.get("estado"), "ACTIVO")
    return texto, depto, departamentos, forzado, estado


@bp.route("/")
@login_requerido("ver_personal")
def lista():
    """SE LLEGA DESDE: menú «Personal», o la tarjeta «Colaboradores» del Inicio
    HACE:           lista los colaboradores con su asistencia, puntualidad, atrasos y faltas
    MANDA A:        personal/lista.html
    """
    db = get_db()
    texto, depto, departamentos, forzado, estado = _consulta(db)
    colaboradores = colaborador_modelo.listar(db, texto, depto, estado)
    # Estadísticas de cada persona en el corte de referencia
    ini, fin = estadisticas_servicio.periodo_referencia(db)
    ev = estadisticas_servicio.evaluar(db, ini, fin, depto)
    stats = {c["id_colaborador"]: c["totales"] for c in ev["colaboradores"]}
    orden = request.args.get("orden", "")
    if orden in ("puntualidad", "atrasos", "faltas"):
        clave = {"puntualidad": lambda c: (stats.get(c["id_colaborador"], {}).get("puntualidad_pct") or -1),
                 "atrasos": lambda c: -(stats.get(c["id_colaborador"], {}).get("atrasos") or 0),
                 "faltas": lambda c: -(stats.get(c["id_colaborador"], {}).get("faltas") or 0)}[orden]
        colaboradores = sorted(colaboradores, key=clave)
    return render_template("pantallas/personal/lista.html", colaboradores=colaboradores, departamentos=departamentos, q=texto,
                           depto=depto, solo_su_area=bool(forzado), stats=stats, periodo=nombre_periodo(ini, fin),
                           periodo_clave=ini.isoformat(), orden=orden, estado=estado)


@bp.route("/<id_colaborador>")
@login_requerido("ver_personal")
def ficha(id_colaborador):
    """SE LLEGA DESDE: el nombre de un colaborador (en Personal, rankings, parte diario, alertas, búsqueda...)
    HACE:           calcula sus estadísticas del corte, calendario, evolución, solicitudes, marcaciones y notas
    MANDA A:        personal/ficha.html
    """
    db = get_db()
    colaborador = colaborador_modelo.obtener(db, id_colaborador)
    forzado = departamento_forzado()
    if colaborador is None or (forzado and colaborador["id_departamento"] != forzado):
        abort(404)
    p = periodo_y_alcance(db)
    ev = estadisticas_servicio.evaluar(db, p["inicio"], p["fin"], id_colaborador=id_colaborador)
    datos = ev["colaboradores"][0] if ev["colaboradores"] else None
    a_ini, a_fin = periodo_anterior(p["inicio"])
    ev_ant = estadisticas_servicio.evaluar(db, a_ini, a_fin, id_colaborador=id_colaborador)
    anterior = ev_ant["colaboradores"][0]["totales"] if ev_ant["colaboradores"] else None
    tendencia = []
    ini = p["inicio"]
    for _ in range(6):
        i, f = ini, periodo_de(ini)[1]
        e = estadisticas_servicio.evaluar(db, i, f, id_colaborador=id_colaborador)
        if e["colaboradores"] and e["colaboradores"][0]["totales"]["evaluados"]:
            tendencia.append({"periodo": nombre_periodo(i, f), **e["colaboradores"][0]["totales"]})
        ini = periodo_anterior(ini)[0]
    horario = horario_modelo.vigente_o_ultimo(db, id_colaborador)
    turnos = horario_modelo.turnos_de(db, id_colaborador, p["inicio"].isoformat())
    novedades = novedad_modelo.listar(db, id_colaborador, None, desde=p["inicio"].isoformat(), hasta=p["fin"].isoformat())
    novedades = [n for n in novedades if n["id_colaborador"] == id_colaborador]
    marcaciones, _ = asistencia_modelo.historial(db, p["inicio"].isoformat(), p["fin"].isoformat(), None, id_colaborador, 400, 0)
    marcaciones = [m for m in marcaciones if m["id_colaborador"] == id_colaborador]
    notas = nota_modelo.listar(db, id_colaborador)
    return render_template("pantallas/personal/ficha.html", c=colaborador, p=p, datos=datos, t=datos["totales"] if datos else None,
                           anterior=anterior, nombre_anterior=nombre_periodo(a_ini, a_fin), tendencia=tendencia[::-1],
                           semanas=estadisticas_servicio.semanas(p["inicio"], p["fin"]), estados=estadisticas_servicio.ESTADOS, horario=horario,
                           novedades=novedades, marcaciones=marcaciones, notas=notas, turnos=turnos, texto_dias=texto_dias,
                           salidas=salida_modelo.listar(db, id_colaborador), motivos=salidas_servicio.MOTIVOS, hoy=date.today().isoformat())


def _cambiar_salida(id_colaborador, accion):
    """Ejecuta la acción, muestra los errores de negocio como aviso y vuelve a la ficha."""
    try:
        flash(accion(get_db(), session["id_usuario"], departamento_forzado()), "exito")
    except PermissionError:
        abort(404)
    except ValueError as e:
        get_db().rollback()
        flash(str(e), "error")
    return redirect(url_for("personal.ficha", id_colaborador=id_colaborador) + "#salida")


@bp.route("/<id_colaborador>/salida", methods=["POST"])
@login_requerido("gestionar_salidas")
def registrar_salida(id_colaborador):
    """SE LLEGA DESDE: «Registrar salida» de la ficha
    HACE:           guarda el último día de trabajo; no borra a la persona
    MANDA A:        vuelve a la ficha
    """
    def accion(db, id_usuario, alcance):
        nombre, dia = salidas_servicio.registrar(db, id_usuario, alcance, id_colaborador, request.form)
        return f"Salida de {nombre} registrada. Cuenta normal hasta el {formato_fecha(dia)} y su historial se conserva."
    return _cambiar_salida(id_colaborador, accion)


@bp.route("/<id_colaborador>/reactivar", methods=["POST"])
@login_requerido("gestionar_salidas")
def reactivar(id_colaborador):
    """SE LLEGA DESDE: «Reactivar» de la ficha
    HACE:           anota desde qué día vuelve a trabajar
    MANDA A:        vuelve a la ficha
    """
    def accion(db, id_usuario, alcance):
        nombre, dia = salidas_servicio.reactivar(db, id_usuario, alcance, id_colaborador, request.form.get("fecha_regreso"))
        return f"{nombre} está activo otra vez desde el {formato_fecha(dia)}."
    return _cambiar_salida(id_colaborador, accion)


@bp.route("/<id_colaborador>/notas", methods=["POST"])
@login_requerido("gestionar_notas")
def agregar_nota(id_colaborador):
    """SE LLEGA DESDE: botón «Agregar nota» de la ficha
    HACE:           guarda la nota y lo anota en la trazabilidad
    MANDA A:        vuelve a la ficha
    """
    db = get_db()
    colaborador = colaborador_modelo.obtener(db, id_colaborador)
    forzado = departamento_forzado()
    if colaborador is None or (forzado and colaborador["id_departamento"] != forzado):
        abort(404)
    texto = request.form.get("texto", "").strip()[:500]
    if texto:
        nota_modelo.agregar(db, id_colaborador, session["id_usuario"], texto)
        auditoria_modelo.registrar(db, session["id_usuario"], "NOTA_AGREGADA", f"{colaborador['nombres']} ({id_colaborador}): {texto[:80]}")
        db.commit()
        flash("Nota guardada.", "exito")
    else:
        flash("Escribe el texto de la nota.", "error")
    return redirect(url_for("personal.ficha", id_colaborador=id_colaborador, **({"periodo": request.form["periodo"]} if request.form.get("periodo") else {})) + "#notas")


@bp.route("/<id_colaborador>/notas/<int:id_nota>/eliminar", methods=["POST"])
@login_requerido("gestionar_notas")
def eliminar_nota(id_colaborador, id_nota):
    """SE LLEGA DESDE: enlace «Eliminar» de una nota
    HACE:           la borra, solo si la escribió el mismo usuario
    MANDA A:        vuelve a la ficha
    """
    db = get_db()
    nota = nota_modelo.obtener(db, id_nota, id_colaborador)
    if nota is None:
        abort(404)
    if nota["id_usuario"] != usuario_actual()["id_usuario"]:
        flash("Solo quien escribió la nota puede eliminarla.", "error")
    else:
        nota_modelo.eliminar(db, id_nota)
        auditoria_modelo.registrar(db, session["id_usuario"], "NOTA_ELIMINADA", f"{id_colaborador}: {nota['texto'][:80]}")
        db.commit()
        flash("Nota eliminada.", "exito")
    return redirect(url_for("personal.ficha", id_colaborador=id_colaborador) + "#notas")


@bp.route("/exportar")
@login_requerido("ver_personal", ademas="exportar")
def exportar():
    """SE LLEGA DESDE: botón «Exportar a Excel» de Personal
    HACE:           arma el Excel con los mismos filtros de la pantalla
    MANDA A:        descarga personal.xlsx
    """
    db = get_db()
    texto, depto, departamentos, _, estado = _consulta(db)
    filas = colaborador_modelo.listar(db, texto, depto, estado)
    ini, fin = estadisticas_servicio.periodo_referencia(db)
    stats = {c["id_colaborador"]: c["totales"] for c in estadisticas_servicio.evaluar(db, ini, fin, depto)["colaboradores"]}
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "")
    subtitulo = exportar_servicio.texto_filtros(Departamento=nombre_depto, Búsqueda=texto, Estado=estado.capitalize()) + f" · Estadísticas del corte {nombre_periodo(ini, fin)}"
    datos = []
    for c in filas:
        t = stats.get(c["id_colaborador"], {})
        datos.append((c["id_colaborador"], c["nombres"], c["departamento"] or "", c["estado_laboral"].capitalize(),
                      c["marcaciones"], formato_fecha(c["ultima_fecha"]) if c["ultima_fecha"] else "",
                      t.get("asistencia_pct"), t.get("puntualidad_pct"), t.get("atrasos"), t.get("faltas")))
    encabezados = ["Código", "Nombres", "Departamento", "Estado", "Marcaciones", "Última marcación",
                   "Asistencia %", "Puntualidad %", "Atrasos", "Faltas"]
    # Sprint 4 · SCRUM-40: Excel por defecto, PDF con ?formato=pdf
    return exportar_servicio.enviar_reporte(db, "Personal", subtitulo, encabezados, datos,
                                            nombre_base="personal", detalle=f"{len(filas)} colaboradores. {subtitulo}",
                                            pantalla_de_origen="personal.lista")
