"""Parámetros de negocio y feriados (antes estaban escritos en el código).

Hora de entrada general y tolerancia (RN-10), día de inicio del corte (RN-04), días laborables,
inactividad (RNF-16) y umbrales de las alertas. Los feriados no cuentan como falta.
"""
import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.db import get_db
from app.repositories import auditoria_repo
from app.seguridad import login_requerido
from app.services import parametros as servicio

bp = Blueprint("parametros", __name__, url_prefix="/parametros")

DIAS = [(1, "Lun"), (2, "Mar"), (3, "Mié"), (4, "Jue"), (5, "Vie"), (6, "Sáb"), (7, "Dom")]


def _validar(fila, valor):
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
    elif fila["tipo"] == "dias" and not valor:
        return "Elige al menos un día laborable."
    return None


@bp.route("/", methods=["GET", "POST"])
@login_requerido("administrar_parametros")
def editar():
    db = get_db()
    filas = db.execute("SELECT * FROM parametros WHERE grupo <> '_interno' ORDER BY CASE grupo WHEN 'Asistencia' THEN 0 WHEN 'Alertas' THEN 1 ELSE 2 END, rowid").fetchall()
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
                db.execute("UPDATE parametros SET valor = ? WHERE clave = ?", (valor, clave))
            auditoria_repo.registrar(db, session["id_usuario"], "PARAMETROS_EDITADOS",
                                     "; ".join(f"{c}: {a} → {v}" for c, a, v in cambios))
            db.commit()
            servicio.limpiar_cache()
            flash(f"Se guardaron {len(cambios)} cambio(s). Los cálculos ya usan los valores nuevos.", "exito")
        else:
            flash("No había cambios que guardar.", "aviso")
        return redirect(url_for("parametros.editar"))
    grupos = {}
    for f in filas:
        grupos.setdefault(f["grupo"], []).append(f)
    anio = request.args.get("anio", date.today().year, type=int)
    feriados = db.execute("SELECT * FROM feriados WHERE fecha LIKE ? ORDER BY fecha", (f"{anio}-%",)).fetchall()
    anios = [r[0] for r in db.execute("SELECT DISTINCT substr(fecha, 1, 4) FROM feriados ORDER BY 1 DESC")]
    return render_template("parametros/editar.html", grupos=grupos, feriados=feriados, anio=anio,
                           anios=anios or [str(anio)], dias=DIAS)


@bp.route("/feriados", methods=["POST"])
@login_requerido("administrar_parametros")
def agregar_feriado():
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
    db.execute("INSERT INTO feriados (fecha, descripcion) VALUES (?, ?) "
               "ON CONFLICT(fecha) DO UPDATE SET descripcion = excluded.descripcion", (fecha, descripcion))
    auditoria_repo.registrar(db, session["id_usuario"], "FERIADO_AGREGADO", f"{fecha}: {descripcion}")
    db.commit()
    flash("Feriado guardado: ese día ya no cuenta como falta.", "exito")
    return redirect(url_for("parametros.editar", anio=fecha[:4]))


@bp.route("/feriados/<fecha>/eliminar", methods=["POST"])
@login_requerido("administrar_parametros")
def eliminar_feriado(fecha):
    db = get_db()
    db.execute("DELETE FROM feriados WHERE fecha = ?", (fecha,))
    auditoria_repo.registrar(db, session["id_usuario"], "FERIADO_ELIMINADO", fecha)
    db.commit()
    flash("Feriado eliminado.", "exito")
    return redirect(url_for("parametros.editar", anio=fecha[:4]))
