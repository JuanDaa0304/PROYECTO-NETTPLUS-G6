"""Datos de demostración: usuarios de prueba y archivos de ejemplo.

Ya no se crean solos al arrancar el sistema. Para una base nueva de pruebas ejecutar:

    python cargar_demo.py

Crea las cuentas de prueba (si no existen) y carga los archivos de data/ejemplos.
"""
import os

from werkzeug.datastructures import FileStorage
from werkzeug.security import generate_password_hash

EJEMPLOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ejemplos")

# (usuario, nombre, clave, nombre del rol, nombre del departamento o None)
USUARIOS_DEMO = [
    ("admin", "Administrador RR.HH.", "admin123", "Asistente de RR.HH.", None),
    ("desarrollo", "Desarrollo Organizacional", "desarrollo123", "Desarrollo organizacional", None),
    ("jefe", "Jefe de Logística", "jefe123", "Jefe de área", "Logística"),
    ("contabilidad", "Contabilidad", "conta123", "Contabilidad", None),
]


def cargar_usuarios_demo(db):
    """Crea las cuentas de prueba que falten. El departamento del jefe se busca por nombre;
    si todavía no existe se crea con el código que usa Z-BioTime en los archivos de ejemplo (7)."""
    creados = []
    for usuario, nombre, clave, rol, depto in USUARIOS_DEMO:
        if db.execute("SELECT 1 FROM usuarios WHERE nombre_usuario = ?", (usuario,)).fetchone():
            continue
        id_rol = db.execute("SELECT id_rol FROM roles WHERE nombre = ?", (rol,)).fetchone()[0]
        id_depto = None
        if depto:
            fila = db.execute("SELECT id_departamento FROM departamentos WHERE nombre = ?", (depto,)).fetchone()
            if fila is None:
                db.execute("INSERT OR IGNORE INTO departamentos (id_departamento, nombre) VALUES (7, ?)", (depto,))
                fila = db.execute("SELECT id_departamento FROM departamentos WHERE nombre = ?", (depto,)).fetchone()
            id_depto = fila[0] if fila else None
        db.execute("INSERT INTO usuarios (nombre_usuario, nombre, contrasena_hash, id_rol, id_departamento) VALUES (?, ?, ?, ?, ?)",
                   (usuario, nombre, generate_password_hash(clave), id_rol, id_depto))
        creados.append(usuario)
    db.commit()
    return creados


def cargar_archivos_demo(db, id_usuario):
    from app.services import horario_service, importacion_service, novedad_service
    resultados = []
    for nombre, procesar in (("marcaciones_demo_hoja_unica.xlsx", importacion_service.procesar_archivo),
                             ("horarios_demo.xlsx", horario_service.procesar_archivo),
                             ("solicitudes_demo.xlsx", novedad_service.procesar_archivo)):
        ruta = os.path.join(EJEMPLOS, nombre)
        with open(ruta, "rb") as f:
            r = procesar(db, FileStorage(stream=f, filename=nombre), id_usuario)
        resultados.append((nombre, r.get("mensaje")))
    return resultados


def registrar_comando(app):
    @app.cli.command("demo")
    def demo():
        """Crea los usuarios de prueba y carga los archivos de ejemplo."""
        from app.db import get_db
        db = get_db()
        print("Usuarios creados:", ", ".join(cargar_usuarios_demo(db)) or "ninguno (ya existían)")
        admin = db.execute("SELECT id_usuario FROM usuarios WHERE nombre_usuario = 'admin'").fetchone()
        for nombre, mensaje in cargar_archivos_demo(db, admin[0] if admin else None):
            print(f"  {nombre}: {mensaje}")
