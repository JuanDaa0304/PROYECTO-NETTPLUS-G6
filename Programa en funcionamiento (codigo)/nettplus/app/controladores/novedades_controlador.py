"""CONTROLADOR · Permisos y horas extras · Horarios y turnos (RF-01-9, RF-01-10)

Direcciones (URL): /novedades/...
Pantallas (HTML):  vistas/pantallas/novedades/lista.html y vistas/pantallas/novedades/horarios.html
"""
from flask import Blueprint, render_template, request

from app.modelos.base_datos import get_db
from app.modelos import colaborador_modelo, horario_modelo, novedad_modelo
from app.seguridad import departamento_forzado, login_requerido
from app.servicios import exportar_servicio, novedades_servicio
from app.servicios.asistencia_servicio import formato_fecha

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
               "desde": a.get("desde", ""), "hasta": a.get("hasta", "")}
    filas = novedad_modelo.listar(db, filtros["q"], depto, filtros["tipo"], filtros["estado"],
                                filtros["desde"] or None, filtros["hasta"] or None)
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
                           pendientes=pendientes)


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
                                               Departamento=nombre_depto, Colaborador=filtros["q"],
                                               Desde=formato_fecha(filtros["desde"]) if filtros["desde"] else "",
                                               Hasta=formato_fecha(filtros["hasta"]) if filtros["hasta"] else "")
    datos = [(n["id_colaborador"], n["nombres"], n["departamento"] or "", n["tipo_novedad"].capitalize(),
              formato_fecha(n["fecha_inicio"]), formato_fecha(n["fecha_fin"]), n["hora_inicio"] or "", n["hora_fin"] or "",
              n["horas"], n["motivo"] or "", n["estado_aprobacion"].capitalize()) for n in filas]
    wb = exportar_servicio.libro("Permisos y horas extras", subtitulo,
                                ["Código", "Colaborador", "Departamento", "Tipo", "Desde", "Hasta", "Hora inicio",
                                 "Hora fin", "Horas", "Motivo", "Estado"], datos)
    return exportar_servicio.enviar(db, wb, "permisos_y_horas_extras.xlsx", f"{len(filas)} solicitudes. {subtitulo}")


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
                           departamentos=departamentos, solo_su_area=solo)
