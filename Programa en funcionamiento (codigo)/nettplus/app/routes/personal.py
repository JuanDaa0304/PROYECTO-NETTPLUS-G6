"""M2 Gestión de colaboradores (RF-02-3, RF-02-4) y exportación a Excel (RF-04-6, Sprint 3).
El Jefe de área solo ve su departamento."""
from flask import Blueprint, render_template, request

from app.db import get_db
from app.repositories import colaborador_repo
from app.seguridad import ASISTENTE, DESARROLLO, JEFE, departamento_del_jefe, login_requerido
from app.services import exportar_service
from app.services.asistencia_service import formato_fecha

bp = Blueprint("personal", __name__, url_prefix="/personal")


def _consulta(db):
    texto = request.args.get("q", "").strip()
    depto = request.args.get("departamento", type=int)
    departamentos = colaborador_repo.departamentos(db)
    forzado = departamento_del_jefe()
    if forzado:
        depto = forzado
        departamentos = [d for d in departamentos if d["id_departamento"] == forzado]
    return texto, depto, departamentos, forzado


@bp.route("/")
@login_requerido(roles=(ASISTENTE, JEFE, DESARROLLO))
def lista():
    db = get_db()
    texto, depto, departamentos, forzado = _consulta(db)
    return render_template("personal/lista.html", colaboradores=colaborador_repo.listar(db, texto, depto),
                           departamentos=departamentos, q=texto, depto=depto, solo_su_area=bool(forzado))


@bp.route("/exportar")
@login_requerido(roles=(ASISTENTE, JEFE, DESARROLLO))
def exportar():
    db = get_db()
    texto, depto, departamentos, _ = _consulta(db)
    filas = colaborador_repo.listar(db, texto, depto)
    nombre_depto = next((d["nombre"] for d in departamentos if d["id_departamento"] == depto), "")
    subtitulo = exportar_service.texto_filtros(Departamento=nombre_depto, Búsqueda=texto)
    datos = [(c["id_colaborador"], c["nombres"], c["departamento"] or "", c["estado_laboral"].capitalize(),
              c["marcaciones"], formato_fecha(c["ultima_fecha"]) if c["ultima_fecha"] else "") for c in filas]
    wb = exportar_service.libro("Personal", subtitulo,
                                ["Código", "Nombres", "Departamento", "Estado", "Marcaciones", "Última marcación"], datos)
    return exportar_service.enviar(db, wb, "personal.xlsx", f"{len(filas)} colaboradores. {subtitulo}")
