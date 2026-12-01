"""Consultas del Sprint 3: permisos, ausencias, vacaciones y horas extras importados (RF-01-9)
y horarios y turnos por colaborador (RF-01-10). El Jefe de área solo ve su departamento (RF-02-3)."""
from flask import Blueprint, render_template, request

from app.db import get_db
from app.repositories import colaborador_repo, horario_repo, novedad_repo
from app.seguridad import ASISTENTE, CONTABILIDAD, DESARROLLO, JEFE, departamento_del_jefe, login_requerido
from app.services import exportar_service
from app.services.asistencia_service import formato_fecha

bp = Blueprint("novedades", __name__, url_prefix="/novedades")

TIPOS = [("PERMISO", "Permiso"), ("AUSENCIA", "Ausencia"), ("VACACIONES", "Vacaciones"), ("HORAS EXTRAS", "Horas extras")]
ESTADOS = [("APROBADO", "Aprobado"), ("PENDIENTE", "Pendiente"), ("RECHAZADO", "Rechazado")]


def _alcance(db):
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_del_jefe()
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return depto, departamentos, bool(forzado)


def _consulta_novedades(db):
    depto, departamentos, solo = _alcance(db)
    a = request.args
    filtros = {"q": a.get("q", "").strip(), "tipo": a.get("tipo", ""), "estado": a.get("estado", ""),
               "desde": a.get("desde", ""), "hasta": a.get("hasta", "")}
    filas = novedad_repo.listar(db, filtros["q"], depto, filtros["tipo"], filtros["estado"],
                                filtros["desde"] or None, filtros["hasta"] or None)
    return filas, filtros, depto, departamentos, solo


@bp.route("/")
@login_requerido(roles=(ASISTENTE, JEFE, CONTABILIDAD, DESARROLLO))
def lista():
    filas, filtros, depto, departamentos, solo = _consulta_novedades(get_db())
    horas_aprobadas = sum((f["horas"] or 0) for f in filas if f["tipo_novedad"] == "HORAS EXTRAS" and f["estado_aprobacion"] == "APROBADO")
    pendientes = sum(1 for f in filas if f["estado_aprobacion"] == "PENDIENTE")
    return render_template("novedades/lista.html", filas=filas, f=filtros, depto=depto, departamentos=departamentos,
                           solo_su_area=solo, tipos=TIPOS, estados=ESTADOS, horas_aprobadas=horas_aprobadas,
                           pendientes=pendientes)


@bp.route("/exportar")
@login_requerido(roles=(ASISTENTE, JEFE, CONTABILIDAD, DESARROLLO))
def exportar():
    db = get_db()
    filas, filtros, depto, departamentos, _ = _consulta_novedades(db)
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "")
    subtitulo = exportar_service.texto_filtros(Tipo=filtros["tipo"].capitalize(), Estado=filtros["estado"].capitalize(),
                                               Departamento=nombre_depto, Colaborador=filtros["q"],
                                               Desde=formato_fecha(filtros["desde"]) if filtros["desde"] else "",
                                               Hasta=formato_fecha(filtros["hasta"]) if filtros["hasta"] else "")
    datos = [(n["id_colaborador"], n["nombres"], n["departamento"] or "", n["tipo_novedad"].capitalize(),
              formato_fecha(n["fecha_inicio"]), formato_fecha(n["fecha_fin"]), n["hora_inicio"] or "", n["hora_fin"] or "",
              n["horas"], n["motivo"] or "", n["estado_aprobacion"].capitalize()) for n in filas]
    wb = exportar_service.libro("Permisos y horas extras", subtitulo,
                                ["Código", "Colaborador", "Departamento", "Tipo", "Desde", "Hasta", "Hora inicio",
                                 "Hora fin", "Horas", "Motivo", "Estado"], datos)
    return exportar_service.enviar(db, wb, "permisos_y_horas_extras.xlsx", f"{len(filas)} solicitudes. {subtitulo}")


@bp.route("/horarios")
@login_requerido(roles=(ASISTENTE, JEFE, DESARROLLO))
def horarios():
    db = get_db()
    depto, departamentos, solo = _alcance(db)
    q = request.args.get("q", "").strip()
    return render_template("novedades/horarios.html", filas=horario_repo.listar(db, q, depto), q=q, depto=depto,
                           departamentos=departamentos, solo_su_area=solo)
