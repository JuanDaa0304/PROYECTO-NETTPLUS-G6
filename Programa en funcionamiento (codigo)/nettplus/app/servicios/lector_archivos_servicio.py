"""SERVICIO · Leer los reportes de Z-BioTime en Excel o CSV (Sprint 4 · SCRUM-41, RF-01-1).

Los tres reportes (marcaciones, horarios y solicitudes) pueden llegar como Excel (.xlsx / .xls)
o como CSV. Este módulo los convierte siempre al mismo formato para que el resto del sistema
no tenga que saber de dónde vino el archivo:

    {nombre_de_la_hoja: DataFrame con todas las celdas como texto y sin encabezado}

El CSV se trata como un libro con una sola hoja llamada «CSV».
"""
import csv
import io
import os

import pandas as pd

EXTENSIONES_ADMITIDAS = {".xlsx", ".xls", ".csv"}
TEXTO_EXTENSIONES = ".xlsx, .xls y .csv"

# Codificaciones que se prueban en orden. Z-BioTime exporta en UTF-8 (a veces con BOM);
# Excel en Windows guarda los CSV en Windows-1252 (cp1252).
CODIFICACIONES_CSV = ("utf-8-sig", "cp1252")
SEPARADORES_CSV = (",", ";", "\t")
FILAS_PARA_DETECTAR_SEPARADOR = 15


def nombre_del_archivo(archivo):
    """Devuelve el nombre del archivo, tanto si es una ruta en disco como si es un archivo subido."""
    return getattr(archivo, "filename", None) or str(archivo)


def extension_de(archivo):
    """Extensión en minúsculas, con el punto (por ejemplo «.csv»)."""
    return os.path.splitext(nombre_del_archivo(archivo))[1].lower()


def es_extension_admitida(archivo):
    return extension_de(archivo) in EXTENSIONES_ADMITIDAS


def leer_hojas(archivo):
    """Lee el archivo completo y devuelve {nombre_hoja: DataFrame} con todas las celdas como texto.

    `archivo` puede ser una ruta (str) o un archivo subido desde el formulario (FileStorage).
    Lanza una excepción si el archivo está dañado o no se puede leer.
    """
    if extension_de(archivo) == ".csv":
        return {"CSV": _leer_csv(archivo)}
    return pd.read_excel(archivo, sheet_name=None, header=None, dtype=str)


def _leer_bytes(archivo):
    if isinstance(archivo, (str, os.PathLike)):
        with open(archivo, "rb") as entrada:
            return entrada.read()
    archivo.seek(0)
    return archivo.read()


def _decodificar(contenido):
    for codificacion in CODIFICACIONES_CSV:
        try:
            return contenido.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise ValueError("No se reconoce la codificación del CSV.")


def _detectar_separador(texto):
    """Elige el separador que más se repite en las primeras filas.
    Se usa el máximo por fila porque la fila de título puede tener menos columnas que los datos."""
    primeras_filas = texto.splitlines()[:FILAS_PARA_DETECTAR_SEPARADOR]

    def repeticiones(separador):
        return max((fila.count(separador) for fila in primeras_filas), default=0)

    return max(SEPARADORES_CSV, key=repeticiones)


def _leer_csv(archivo):
    texto = _decodificar(_leer_bytes(archivo))
    filas = list(csv.reader(io.StringIO(texto), delimiter=_detectar_separador(texto)))
    if not filas:
        raise ValueError("El CSV está vacío.")
    return pd.DataFrame(filas, dtype=str)
