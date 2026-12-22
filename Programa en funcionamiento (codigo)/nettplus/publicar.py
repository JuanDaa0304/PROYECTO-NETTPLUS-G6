"""Arranque para un servidor real (RNF-03). En la computadora de desarrollo se usa run.py.

Va detrás de un servidor web con certificado HTTPS (Nginx, Caddy o el del proveedor), que reenvía a este puerto:
    NETTPLUS_HTTPS=1  FLASK_SECRET_KEY=<clave larga y secreta>  python publicar.py
"""
import os
import sys

from waitress import serve

from app import create_app

if not os.environ.get("FLASK_SECRET_KEY"):
    sys.exit("Falta FLASK_SECRET_KEY: define una clave larga y secreta antes de publicar.")

if __name__ == "__main__":
    serve(create_app(), host="127.0.0.1", port=int(os.environ.get("NETTPLUS_PUERTO", "8000")), threads=8)
