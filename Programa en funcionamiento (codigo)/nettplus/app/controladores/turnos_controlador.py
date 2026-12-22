"""CONTROLADOR · Turnos: catálogo y asignación a mano

Direcciones (URL): /turnos/...
Pantallas (HTML):  vuelve siempre a vistas/pantallas/novedades/horarios.html
"""
from flask import Blueprint, abort, flash, redirect, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo, turno_modelo
from app.seguridad import departamento_forzado, login_requerido
from app.servicios import turnos_servicio

bp = Blueprint("turnos", __name__, url_prefix="/turnos")


def _hacer(accion):
    """Ejecuta la acción y convierte los errores de negocio en avisos en pantalla."""
    try:
        accion()
    except PermissionError:
        abort(403)
    except ValueError as e:
        get_db().rollback()
        flash(str(e), "error")


@bp.route("/asignar", methods=["POST"])
@login_requerido("gestionar_turnos")
def asignar():
    """SE LLEGA DESDE: formulario «Asignar un turno»
    HACE:           asigna el turno a las personas elegidas
    MANDA A:        vuelve a Horarios y turnos
    """
    def accion():
        turno, nombres, repetidos = turnos_servicio.asignar(
            get_db(), session["id_usuario"], departamento_forzado(), request.form.get("id_turno", type=int),
            request.form.getlist("personas"), request.form.get("desde"), request.form.get("hasta"))
        if nombres:
            flash(f"Turno «{turno}» asignado a {len(nombres)} persona(s).", "exito")
        if repetidos:
            flash(f"Ya tenían ese turno u otro con la misma hora en esas fechas: {', '.join(repetidos)}.", "aviso")
    _hacer(accion)
    return redirect(url_for("novedades.horarios"))


@bp.route("/asignacion/<int:id_horario>/terminar", methods=["POST"])
@login_requerido("gestionar_turnos")
def terminar(id_horario):
    """SE LLEGA DESDE: «Cambiar» → «Cambiar fecha final»
    HACE:           cambia hasta cuándo rige el horario
    MANDA A:        vuelve a Horarios y turnos
    """
    def accion():
        turnos_servicio.terminar(get_db(), session["id_usuario"], departamento_forzado(), id_horario, request.form.get("hasta"))
        flash("Se cambió la fecha final. Después vuelve a regir su horario normal.", "exito")
    _hacer(accion)
    return redirect(url_for("novedades.horarios"))


@bp.route("/asignacion/<int:id_horario>/quitar", methods=["POST"])
@login_requerido("gestionar_turnos")
def quitar(id_horario):
    """SE LLEGA DESDE: «Cambiar» → «Quitar»
    HACE:           borra el horario asignado
    MANDA A:        vuelve a Horarios y turnos
    """
    def accion():
        turnos_servicio.quitar(get_db(), session["id_usuario"], departamento_forzado(), id_horario)
        flash("Horario quitado. Los atrasos se recalculan con su horario normal.", "exito")
    _hacer(accion)
    return redirect(url_for("novedades.horarios"))


@bp.route("/catalogo", methods=["POST"])
@bp.route("/catalogo/<int:id_turno>", methods=["POST"])
@login_requerido("gestionar_turnos", ademas="ver_todos_departamentos")
def guardar(id_turno=None):
    """SE LLEGA DESDE: «Crear un turno» o «Editar» del catálogo
    HACE:           valida y guarda el turno
    MANDA A:        vuelve a Horarios y turnos
    """
    def accion():
        nombre = turnos_servicio.guardar_turno(get_db(), session["id_usuario"], request.form, request.form.getlist("dias"), id_turno)
        flash(f"Turno «{nombre}» guardado." + (" Los turnos ya asignados conservan las horas anteriores." if id_turno else ""), "exito")
    _hacer(accion)
    return redirect(url_for("novedades.horarios") + "#catalogo")


@bp.route("/catalogo/<int:id_turno>/estado", methods=["POST"])
@login_requerido("gestionar_turnos", ademas="ver_todos_departamentos")
def estado(id_turno):
    """SE LLEGA DESDE: «Activar» o «Desactivar» del catálogo
    HACE:           cambia el estado del turno
    MANDA A:        vuelve a Horarios y turnos
    """
    db = get_db()
    turno = turno_modelo.obtener(db, id_turno) or abort(404)
    turno_modelo.cambiar_estado(db, id_turno)
    auditoria_modelo.registrar(db, session["id_usuario"], "TURNO_EDITADO", f"{turno['nombre']}: {'desactivado' if turno['activo'] else 'activado'}")
    db.commit()
    flash(f"Turno «{turno['nombre']}» {'desactivado' if turno['activo'] else 'activado'}.", "exito")
    return redirect(url_for("novedades.horarios") + "#catalogo")
