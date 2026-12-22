"""CONTROLADOR · Permisos y horas extras · Horarios y turnos (RF-01-9, RF-01-10)

Direcciones (URL): /novedades/...
Pantallas (HTML):  vistas/pantallas/novedades/lista.html y vistas/pantallas/novedades/horarios.html
"""
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import colaborador_modelo, horario_modelo, novedad_modelo, turno_modelo
from app.seguridad import departamento_forzado, login_requerido, tiene_permiso
from app.servicios import exportar_servicio, novedades_servicio, solicitudes_servicio, turnos_servicio
from app.servicios.asistencia_servicio import formato_fecha
from app.servicios.periodo_servicio import periodo_anterior, periodo_de

bp = Blueprint("novedades", __name__, url_prefix="/novedades")

TIPOS = novedades_servicio.CATALOGO_TIPOS
ESTADOS = novedades_servicio.CATALOGO_ESTADOS


def _alcance(db):
    """Departamento elegido, respetando el límite del Jefe de área."""
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_modelo.departamentos(db)
    forzado = departamento_forzado()
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return depto, departamentos, bool(forzado)


def _consulta_novedades(db):
    """Lee los filtros y busca las solicitudes."""
    depto, departamentos, solo = _alcance(db)
    a = request.args
    filtros = {"q": a.get("q", "").strip(), "tipo": a.get("tipo", ""), "estado": a.get("estado", ""),
               "desde": a.get("desde", ""), "hasta": a.get("hasta", ""), "revision": a.get("revision", "")}
    filas = novedad_modelo.listar(db, filtros["q"], depto, filtros["tipo"], filtros["estado"],
                                filtros["desde"] or None, filtros["hasta"] or None, filtros["revision"])
    return filas, filtros, depto, departamentos, solo


@bp.route("/")
@login_requerido("ver_novedades")
def lista():
    """SE LLEGA DESDE: menú «Permisos y horas extras», o la tarjeta «Horas extras aprobadas» del Inicio
    HACE:           lista las solicitudes y cuenta pendientes y horas aprobadas
    MANDA A:        novedades/lista.html
    """
    filas, filtros, depto, departamentos, solo = _consulta_novedades(get_db())
    horas_aprobadas = sum((f["horas"] or 0) for f in filas if f["tipo_novedad"] == "HORAS EXTRAS" and f["estado_aprobacion"] == "APROBADO")
    pendientes = sum(1 for f in filas if f["estado_aprobacion"] == "PENDIENTE")
    return render_template("pantallas/novedades/lista.html", filas=filas, f=filtros, depto=depto, departamentos=departamentos,
                           solo_su_area=solo, tipos=TIPOS, estados=ESTADOS, horas_aprobadas=horas_aprobadas,
                           pendientes=pendientes, personas=_personas(get_db()) if tiene_permiso("registrar_novedades") else [],
                           sin_revisar=sum(1 for f in filas if f["estado_revision"] == "SIN REVISAR" and f["estado_aprobacion"] != "PENDIENTE"))


def _personas(db):
    """Personas que el usuario puede elegir en los formularios: activas o que salieron desde el corte anterior."""
    desde = periodo_anterior(periodo_de(date.today())[0])[0].isoformat()
    return [c for c in colaborador_modelo.listar(db, "", departamento_forzado())
            if c["estado_laboral"] == "ACTIVO" or (c["fecha_salida"] or "") >= desde]


def _hacer(accion):
    """Ejecuta la acción, muestra los errores de negocio como aviso y vuelve a la lista con sus filtros."""
    try:
        accion()
    except PermissionError:
        abort(403)
    except ValueError as e:
        get_db().rollback()
        flash(str(e), "error")
    return redirect(url_for("novedades.lista", **{k: v for k, v in request.args.items()}))


@bp.route("/registrar", methods=["POST"])
@login_requerido("registrar_novedades")
def registrar():
    """SE LLEGA DESDE: formulario «Registrar una solicitud»
    HACE:           valida y guarda la solicitud
    MANDA A:        vuelve a la lista
    """
    def accion():
        nombre, estado = solicitudes_servicio.registrar(get_db(), session["id_usuario"], departamento_forzado(), request.form,
                                                     tiene_permiso("aprobar_novedades"))
        flash(f"Solicitud de {nombre} registrada como {estado.lower()}.", "exito")
    return _hacer(accion)


@bp.route("/<int:id_novedad>/decidir", methods=["POST"])
@login_requerido("aprobar_novedades")
def decidir(id_novedad):
    """SE LLEGA DESDE: botones «Aprobar» y «Rechazar» de una solicitud
    HACE:           guarda la decisión
    MANDA A:        vuelve a la lista
    """
    def accion():
        nombre = solicitudes_servicio.decidir(get_db(), session["id_usuario"], departamento_forzado(), id_novedad, request.form.get("decision"))
        flash(f"Solicitud de {nombre}: {request.form['decision'].lower()}.", "exito")
    return _hacer(accion)


@bp.route("/revisar", methods=["POST"])
@login_requerido("revisar_novedades")
def revisar():
    """SE LLEGA DESDE: «Revisar» o «Marcar … como revisadas» (lista, ficha y parte diario)
    HACE:           marca las novedades como revisadas (RF-04-4)
    MANDA A:        vuelve a la pantalla desde donde se marcó
    """
    def accion():
        n = solicitudes_servicio.revisar(get_db(), session["id_usuario"], departamento_forzado(), request.form.getlist("id", type=int))
        flash(f"{n} novedad(es) marcadas como revisadas." if n else "No había novedades que marcar.", "exito" if n else "aviso")
    respuesta, f = _hacer(accion), request.form
    if f.get("volver") == "ficha" and f.get("id_colaborador"):
        return redirect(url_for("personal.ficha", id_colaborador=f["id_colaborador"], periodo=f.get("periodo") or None))
    if f.get("volver") == "parte":
        return redirect(url_for("informes.parte_diario", fecha=f.get("fecha") or None, departamento=f.get("departamento") or None))
    return respuesta


@bp.route("/exportar")
@login_requerido("ver_novedades", ademas="exportar")
def exportar():
    """SE LLEGA DESDE: botón «Exportar a Excel» de Permisos y horas extras
    HACE:           arma el Excel con los mismos filtros
    MANDA A:        descarga permisos_y_horas_extras.xlsx
    """
    db = get_db()
    filas, filtros, depto, departamentos, _ = _consulta_novedades(db)
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "")
    subtitulo = exportar_servicio.texto_filtros(Tipo=filtros["tipo"].capitalize(), Estado=filtros["estado"].capitalize(),
                                               Revisión=filtros["revision"].capitalize(),
                                               Departamento=nombre_depto, Colaborador=filtros["q"],
                                               Desde=formato_fecha(filtros["desde"]) if filtros["desde"] else "",
                                               Hasta=formato_fecha(filtros["hasta"]) if filtros["hasta"] else "")
    datos = [(n["id_colaborador"], n["nombres"], n["departamento"] or "", n["tipo_novedad"].capitalize(),
              formato_fecha(n["fecha_inicio"]), formato_fecha(n["fecha_fin"]), n["hora_inicio"] or "", n["hora_fin"] or "",
              n["horas"], n["motivo"] or "", n["estado_aprobacion"].capitalize(), n["estado_revision"].capitalize()) for n in filas]
    encabezados = ["Código", "Colaborador", "Departamento", "Tipo", "Desde", "Hasta", "Hora inicio", "Hora fin", "Horas",
                   "Motivo", "Estado", "Revisión"]
    return exportar_servicio.enviar_reporte(db, "Permisos y horas extras", subtitulo, encabezados, datos,
                                            nombre_base="permisos_y_horas_extras", detalle=f"{len(filas)} solicitudes. {subtitulo}",
                                            pantalla_de_origen="novedades.lista")


@bp.route("/horarios")
@login_requerido("ver_horarios")
def horarios():
    """SE LLEGA DESDE: menú «Horarios y turnos»
    HACE:           lista los horarios de cada colaborador
    MANDA A:        novedades/horarios.html
    """
    db = get_db()
    depto, departamentos, solo = _alcance(db)
    q = request.args.get("q", "").strip()
    return render_template("pantallas/novedades/horarios.html", filas=horario_modelo.listar(db, q, depto), q=q, depto=depto,
                           departamentos=departamentos, solo_su_area=solo, dias=turnos_servicio.DIAS, texto_dias=turnos_servicio.texto_dias,
                           turnos=turno_modelo.listar(db), personas=_personas(db) if tiene_permiso("gestionar_turnos") else [])
