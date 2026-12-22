"""MODELO · Copia de seguridad de la base de datos (RNF-05, RNF-06)."""
import sqlite3


def copiar(ruta_base, ruta_copia):
    """Copia la base con el respaldo en línea de SQLite, aunque alguien la esté usando. Devuelve True si quedó íntegra."""
    origen, copia = sqlite3.connect(ruta_base), sqlite3.connect(ruta_copia)
    try:
        origen.backup(copia)
        return copia.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        copia.close()
        origen.close()
