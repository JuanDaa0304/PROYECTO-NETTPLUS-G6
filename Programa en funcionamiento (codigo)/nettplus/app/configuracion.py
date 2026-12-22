"""CONFIGURACIÓN técnica: base de datos, carpeta temporal, tamaño máximo del Excel y filas por página.

Las reglas de negocio (hora de entrada, tolerancia, corte...) NO están aquí: están en la tabla
«parametros» y se cambian desde la pantalla «Parámetros y feriados».
"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config:
    # Clave de sesión: se toma de la variable de entorno; si no existe se genera una.
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))

    # Base de datos SQLite dentro de la carpeta datos/
    DATABASE = os.environ.get("NETTPLUS_DB", os.path.join(BASE_DIR, "datos", "nettplus.db"))

    # Carpeta temporal para la vista previa de los archivos antes de importarlos
    CARPETA_TEMPORAL = os.environ.get("NETTPLUS_TMP", os.path.join(BASE_DIR, "datos", "tmp"))

    # Límite de tamaño del archivo Excel (10 MB)
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    # Cuenta de administrador que se crea la primera vez (se pide cambiar la clave al ingresar)
    ADMIN_USUARIO = os.environ.get("NETTPLUS_ADMIN_USUARIO", "administrador")
    ADMIN_CLAVE = os.environ.get("NETTPLUS_ADMIN_CLAVE", "Nettplus2026")

    # Respaldos de la base (vacío = carpeta «respaldos» junto a la base de datos)
    CARPETA_RESPALDOS = os.environ.get("NETTPLUS_RESPALDOS", "")

    # RNF-03: poner en 1 cuando el sistema se publique detrás de un servidor con HTTPS
    HTTPS = os.environ.get("NETTPLUS_HTTPS", "") == "1"

    # La sesión no se puede leer desde JavaScript ni usarse desde formularios de otras páginas
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Registros por página en las tablas
    POR_PAGINA = 25
