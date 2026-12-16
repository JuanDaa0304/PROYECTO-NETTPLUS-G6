"""Crea las cuentas de prueba y carga los archivos de ejemplo en la base de datos.

Uso:  python cargar_demo.py
(equivale a:  flask --app run demo)
"""
from app import create_app
from app.modelos.base_datos import get_db
from app.servicios.datos_demo_servicio import cargar_archivos_demo, cargar_usuarios_demo

app = create_app()
with app.app_context():
    db = get_db()
    creados = cargar_usuarios_demo(db)
    print("Usuarios de prueba creados:", ", ".join(creados) if creados else "ninguno (ya existían)")
    if db.execute("SELECT COUNT(*) FROM registros_asistencia").fetchone()[0] == 0:
        admin = db.execute("SELECT id_usuario FROM usuarios WHERE nombre_usuario = 'admin'").fetchone()
        for nombre, mensaje in cargar_archivos_demo(db, admin[0] if admin else None):
            print(f"  {nombre}: {mensaje}")
    else:
        print("La base ya tiene marcaciones: no se cargan los archivos de ejemplo.")
