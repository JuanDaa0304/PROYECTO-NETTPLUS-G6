"""CONTROLADOR · Parámetros de negocio y feriados

Direcciones (URL): /parametros/...
Pantallas (HTML):  vistas/pantallas/parametros/editar.html
"""
import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.modelos.base_datos import get_db
from app.modelos import auditoria_modelo, feriado_modelo, parametro_modelo
from app.seguridad import login_requerido
from app.servicios import parametros_servicio

bp = Blueprint("parametros", __name__, url_prefix="/parametros")

OPCIONES = {"tolerancia_periodo": [("corte", "Corte (21 al 20)"), ("semana", "Semana (lunes a domingo)")]}
DIAS = [(1, "Lun"), (2, "Mar"), (3, "Mié"), (4, "Jue"), (5, "Vie"), (6, "Sáb"), (7, "Dom")]


def _validar(fila, valor):
    """Revisa que el valor sea correcto según su tipo (hora, número o días)."""
    if fila["tipo"] == "hora":
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", valor):
            return f"«{fila['nombre']}» debe ser una hora HH:MM."
    elif fila["tipo"] == "entero":
        if not valor.isdigit():
            return f"«{fila['nombre']}» debe ser un número entero."
        if fila["clave"] == "dia_inicio_corte" and not 2 <= int(valor) <= 28:
            return "El día de inicio del corte debe estar entre 2 y 28."
        if fila["clave"] == "minutos_inactividad" and int(valor) < 1:
            return "La inactividad debe ser de al menos 1 minuto."
    elif fila["tipo"] == "opcion":
        if valor not in dict(OPCIONES[fila["clave"]]):
            return f"Elige una opción válida en «{fila['nombre']}»."
    elif fila["tipo"] == "dias" and not valor:
        return "Elige al menos un día laborable."
    return None


@bp.route("/", methods=["GET", "POST"])
@login_requerido("administrar_parametros")
def editar():
    """SE LLEGA DESDE: menú «Parámetros y feriados»
    HACE:           GET muestra los valores; POST valida y guarda los cambios
    MANDA A:        parametros/editar.html
    """
    db = get_db()
    filas = parametro_modelo.editables(db)
    if request.method == "POST":
        cambios, errores = [], []
        for fila in filas:
            if fila["tipo"] == "dias":
                valor = ",".join(sorted(request.form.getlist(fila["clave"]), key=int))
            else:
                valor = request.form.get(fila["clave"], fila["valor"]).strip()
            error = _validar(fila, valor)
            if error:
                errores.append(error)
            elif valor != fila["valor"]:
                cambios.append((fila["clave"], fila["valor"], valor))
        if errores:
            for e in errores:
                flash(e, "error")
        elif cambios:
            for clave, _antes, valor in cambios:
                parametro_modelo.guardar(db, clave, valor)
            auditoria_modelo.registrar(db, session["id_usuario"], "PARAMETROS_EDITADOS",
                                     "; ".join(f"{c}: {a} → {v}" for c, a, v in cambios))
            db.commit()
            parametros_servicio.limpiar_cache()
            flash(f"Se guardaron {len(cambios)} cambio(s). Los cálculos ya usan los valores nuevos.", "exito")
        else:
            flash("No había cambios que guardar.", "aviso")
        return redirect(url_for("parametros.editar"))
    grupos = {}
    for f in filas:
        grupos.setdefault(f["grupo"], []).append(f)
    anio = request.args.get("anio", date.today().year, type=int)
    feriados = feriado_modelo.del_anio(db, anio)
    anios = feriado_modelo.anios(db)
    return render_template("pantallas/parametros/editar.html", grupos=grupos, feriados=feriados, anio=anio,
                           anios=anios or [str(anio)], dias=DIAS, opciones=OPCIONES)


@bp.route("/feriados", methods=["POST"])
@login_requerido("administrar_parametros")
def agregar_feriado():
    """SE LLEGA DESDE: formulario de feriados
    HACE:           guarda la fecha como feriado (no cuenta como falta)
    MANDA A:        vuelve a Parámetros
    """
    db = get_db()
    fecha, descripcion = request.form.get("fecha", ""), request.form.get("descripcion", "").strip()
    try:
        date.fromisoformat(fecha)
    except ValueError:
        flash("Elige una fecha válida.", "error")
        return redirect(url_for("parametros.editar"))
    if not descripcion:
        flash("Escribe el motivo del feriado.", "error")
        return redirect(url_for("parametros.editar", anio=fecha[:4]))
    feriado_modelo.guardar(db, fecha, descripcion)
    auditoria_modelo.registrar(db, session["id_usuario"], "FERIADO_AGREGADO", f"{fecha}: {descripcion}")
    db.commit()
    flash("Feriado guardado: ese día ya no cuenta como falta.", "exito")
    return redirect(url_for("parametros.editar", anio=fecha[:4]))


@bp.route("/feriados/<fecha>/eliminar", methods=["POST"])
@login_requerido("administrar_parametros")
def eliminar_feriado(fecha):
    """SE LLEGA DESDE: botón de eliminar un feriado
    HACE:           lo borra
    MANDA A:        vuelve a Parámetros
    """
    db = get_db()
    feriado_modelo.eliminar(db, fecha)
    auditoria_modelo.registrar(db, session["id_usuario"], "FERIADO_ELIMINADO", fecha)
    db.commit()
    flash("Feriado eliminado.", "exito")
    return redirect(url_for("parametros.editar", anio=fecha[:4]))
