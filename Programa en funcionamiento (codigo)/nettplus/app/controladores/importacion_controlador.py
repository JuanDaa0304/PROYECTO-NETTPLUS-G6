"""CONTROLADOR · Carga de archivos Excel (módulo M1: RF-01-1 a RF-01-10)

Direcciones (URL): /cargas/...
Pantallas (HTML):  vistas/pantallas/importacion/ (cargar, vista_previa, detalle, registro)
Recorrido:  cargar -> vista_previa -> confirmar -> detalle
"""
import os
import secrets
import time

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.modelos.base_datos import get_db
from app.modelos import importacion_modelo
from app.seguridad import login_requerido
from app.servicios import horarios_servicio, importacion_servicio, novedades_servicio

# Tipo de reporte elegido en la pantalla de carga -> servicio que lo procesa
PROCESADORES = {
    "MARCACIONES": importacion_servicio.procesar_archivo,
    "HORARIOS": horarios_servicio.procesar_archivo,
    "SOLICITUDES": novedades_servicio.procesar_archivo,
}
NOMBRES = {"MARCACIONES": "marcaciones", "HORARIOS": "horarios y turnos", "SOLICITUDES": "permisos y horas extras"}

bp = Blueprint("importacion", __name__, url_prefix="/cargas")


def _procesar(db, archivo, tipo):
    """Elige el servicio según el tipo de reporte, guarda los datos y manda al detalle de la carga."""
    procesar = PROCESADORES.get(tipo, importacion_servicio.procesar_archivo)
    resultado = procesar(db, archivo, session["id_usuario"])
    if "id_importacion" not in resultado:
        flash(resultado["mensaje"], "error")
        return redirect(url_for("importacion.cargar", tipo=tipo))
    flash(resultado["mensaje"], "exito" if resultado["ok"] else "error")
    return redirect(url_for("importacion.detalle", id_importacion=resultado["id_importacion"],
                            **({"celebrar": 1} if resultado.get("resultado") == "EXITOSA" else {})))


def _carpeta():
    """Carpeta temporal de la vista previa. Borra los archivos de más de un día."""
    carpeta = current_app.config["CARPETA_TEMPORAL"]
    os.makedirs(carpeta, exist_ok=True)
    # limpieza: archivos de vista previa con más de un día
    for nombre in os.listdir(carpeta):
        ruta = os.path.join(carpeta, nombre)
        if os.path.isfile(ruta) and time.time() - os.path.getmtime(ruta) > 86400:
            os.remove(ruta)
    return carpeta


def _previa(token):
    """Busca un archivo que está en vista previa."""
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
    """SE LLEGA DESDE: menú «Carga de archivos» o botón «Cargar archivo» del Inicio
    HACE:           GET muestra el formulario; POST (botón «Revisar archivo») guarda el Excel en una carpeta temporal
    MANDA A:        importacion/cargar.html y, al subir el archivo, vista_previa
    """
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
        if extension.lower() not in importacion_servicio.EXTENSIONES:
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
    return render_template("pantallas/importacion/cargar.html", recientes=importacion_modelo.listar(get_db(), 5), tipo=tipo)


@bp.route("/vista-previa/<token>")
@login_requerido("importar")
def vista_previa(token):
    """SE LLEGA DESDE: botón «Revisar archivo»
    HACE:           revisa el Excel sin guardar nada (importacion_servicio.analizar)
    MANDA A:        importacion/vista_previa.html
    """
    previa, ruta = _previa(token)
    if not previa:
        flash("La vista previa ya no está disponible. Vuelve a elegir el archivo.", "aviso")
        return redirect(url_for("importacion.cargar"))
    analisis = importacion_servicio.analizar(ruta, previa["tipo"])
    return render_template("pantallas/importacion/vista_previa.html", previa=previa, token=token, a=analisis,
                           nombre_tipo=NOMBRES[previa["tipo"]])


@bp.route("/vista-previa/<token>/confirmar", methods=["POST"])
@login_requerido("importar")
def confirmar(token):
    """SE LLEGA DESDE: botón de confirmar de la vista previa
    HACE:           guarda los datos en la base (_procesar)
    MANDA A:        detalle de la carga
    """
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
    """SE LLEGA DESDE: botón de cancelar de la vista previa
    HACE:           borra el archivo temporal; no guarda nada
    MANDA A:        vuelve a Carga de archivos
    """
    previa, ruta = _previa(token)
    tipo = previa["tipo"] if previa else "MARCACIONES"
    if previa:
        _descartar(token, ruta)
    flash("Carga cancelada: no se guardó nada.", "aviso")
    return redirect(url_for("importacion.cargar", tipo=tipo))


def _descartar(token, ruta):
    """Borra el archivo temporal de la vista previa."""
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
    """SE LLEGA DESDE: menú «Registro de cargas»
    HACE:           lista todas las cargas hechas
    MANDA A:        importacion/registro.html
    """
    return render_template("pantallas/importacion/registro.html", cargas=importacion_modelo.listar(get_db()))


@bp.route("/<int:id_importacion>")
@login_requerido("ver_cargas")
def detalle(id_importacion):
    """SE LLEGA DESDE: «Ver detalle» en el registro, o al terminar una carga
    HACE:           busca una carga y sus incidencias
    MANDA A:        importacion/detalle.html
    """
    db = get_db()
    carga = importacion_modelo.obtener(db, id_importacion)
    if carga is None:
        abort(404)
    return render_template("pantallas/importacion/detalle.html", c=carga, incidencias=importacion_modelo.incidencias(db, id_importacion),
                           celebrar=request.args.get("celebrar") == "1" and carga["resultado"] == "EXITOSA")
