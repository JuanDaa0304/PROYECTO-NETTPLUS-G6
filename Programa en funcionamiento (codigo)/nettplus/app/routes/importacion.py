"""M1 Importación de datos (RF-01-1 a RF-01-8). Sprint 3: horarios (RF-01-10) y solicitudes (RF-01-9).

Desde el 03/12/2026 la carga tiene vista previa: el archivo se revisa primero (columnas reconocidas,
filas y una muestra) y solo se guarda cuando el usuario confirma.
"""
import os
import secrets
import time

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.db import get_db
from app.repositories import importacion_repo
from app.seguridad import login_requerido
from app.services import horario_service, importacion_service, novedad_service

# Tipo de reporte elegido en la pantalla de carga -> servicio que lo procesa
PROCESADORES = {
    "MARCACIONES": importacion_service.procesar_archivo,
    "HORARIOS": horario_service.procesar_archivo,
    "SOLICITUDES": novedad_service.procesar_archivo,
}
NOMBRES = {"MARCACIONES": "marcaciones", "HORARIOS": "horarios y turnos", "SOLICITUDES": "permisos y horas extras"}

bp = Blueprint("importacion", __name__, url_prefix="/cargas")


def _procesar(db, archivo, tipo):
    procesar = PROCESADORES.get(tipo, importacion_service.procesar_archivo)
    resultado = procesar(db, archivo, session["id_usuario"])
    if "id_importacion" not in resultado:
        flash(resultado["mensaje"], "error")
        return redirect(url_for("importacion.cargar", tipo=tipo))
    flash(resultado["mensaje"], "exito" if resultado["ok"] else "error")
    return redirect(url_for("importacion.detalle", id_importacion=resultado["id_importacion"],
                            **({"celebrar": 1} if resultado.get("resultado") == "EXITOSA" else {})))


def _carpeta():
    carpeta = current_app.config["CARPETA_TEMPORAL"]
    os.makedirs(carpeta, exist_ok=True)
    # limpieza: archivos de vista previa con más de un día
    for nombre in os.listdir(carpeta):
        ruta = os.path.join(carpeta, nombre)
        if os.path.isfile(ruta) and time.time() - os.path.getmtime(ruta) > 86400:
            os.remove(ruta)
    return carpeta


def _previa(token):
    previa = session.get("previas", {}).get(token)
    if not previa:
        return None, None
    ruta = os.path.join(current_app.config["CARPETA_TEMPORAL"], previa["archivo"])
    if not os.path.exists(ruta):
        return None, None
    return previa, ruta


@bp.route("/nueva", methods=["GET", "POST"])
@login_requerido("importar")
def cargar():
    tipo = request.form.get("tipo", request.args.get("tipo", "MARCACIONES"))
    tipo = tipo if tipo in PROCESADORES else "MARCACIONES"
    if request.method == "POST":
        archivo = request.files.get("archivo")
        if request.form.get("accion") != "previsualizar":
            return _procesar(get_db(), archivo, tipo)  # carga directa (sin vista previa)
        if archivo is None or archivo.filename == "":
            flash("Debes seleccionar un archivo.", "error")
            return redirect(url_for("importacion.cargar", tipo=tipo))
        _, extension = os.path.splitext(archivo.filename)
        if extension.lower() not in importacion_service.EXTENSIONES:
            return _procesar(get_db(), archivo, tipo)  # queda registrada como FALLIDA (RF-01-8)
        token = secrets.token_urlsafe(10)
        guardado = f"{token}{extension.lower()}"
        archivo.save(os.path.join(_carpeta(), guardado))
        previas = session.get("previas", {})
        previas = dict(list(previas.items())[-4:])  # solo las últimas
        previas[token] = {"archivo": guardado, "nombre": secure_filename(archivo.filename) or archivo.filename,
                          "original": archivo.filename, "tipo": tipo}
        session["previas"] = previas
        return redirect(url_for("importacion.vista_previa", token=token))
    return render_template("importacion/cargar.html", recientes=importacion_repo.listar(get_db(), 5), tipo=tipo)


@bp.route("/vista-previa/<token>")
@login_requerido("importar")
def vista_previa(token):
    previa, ruta = _previa(token)
    if not previa:
        flash("La vista previa ya no está disponible. Vuelve a elegir el archivo.", "aviso")
        return redirect(url_for("importacion.cargar"))
    analisis = importacion_service.analizar(ruta, previa["tipo"])
    return render_template("importacion/vista_previa.html", previa=previa, token=token, a=analisis,
                           nombre_tipo=NOMBRES[previa["tipo"]])


@bp.route("/vista-previa/<token>/confirmar", methods=["POST"])
@login_requerido("importar")
def confirmar(token):
    previa, ruta = _previa(token)
    if not previa:
        flash("La vista previa ya no está disponible. Vuelve a elegir el archivo.", "aviso")
        return redirect(url_for("importacion.cargar"))
    with open(ruta, "rb") as f:
        respuesta = _procesar(get_db(), FileStorage(stream=f, filename=previa["original"]), previa["tipo"])
    _descartar(token, ruta)
    return respuesta


@bp.route("/vista-previa/<token>/cancelar", methods=["POST"])
@login_requerido("importar")
def cancelar(token):
    previa, ruta = _previa(token)
    tipo = previa["tipo"] if previa else "MARCACIONES"
    if previa:
        _descartar(token, ruta)
    flash("Carga cancelada: no se guardó nada.", "aviso")
    return redirect(url_for("importacion.cargar", tipo=tipo))


def _descartar(token, ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass
    previas = session.get("previas", {})
    previas.pop(token, None)
    session["previas"] = previas


@bp.route("/")
@login_requerido("ver_cargas")
def registro():
    return render_template("importacion/registro.html", cargas=importacion_repo.listar(get_db()))


@bp.route("/<int:id_importacion>")
@login_requerido("ver_cargas")
def detalle(id_importacion):
    db = get_db()
    carga = importacion_repo.obtener(db, id_importacion)
    if carga is None:
        abort(404)
    return render_template("importacion/detalle.html", c=carga, incidencias=importacion_repo.incidencias(db, id_importacion),
                           celebrar=request.args.get("celebrar") == "1" and carga["resultado"] == "EXITOSA")
