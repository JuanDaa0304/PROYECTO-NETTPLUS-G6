"""MODELO · Parámetros de negocio (tabla parametros)."""


def editables(db):
    """Parámetros que se muestran en pantalla."""
    return db.execute(
        "SELECT * FROM parametros WHERE grupo <> '_interno' "
        "ORDER BY CASE grupo WHEN 'Asistencia' THEN 0 WHEN 'Alertas' THEN 1 ELSE 2 END, rowid").fetchall()


def valores(db):
    """{clave: valor} de todos los parámetros."""
    return {f["clave"]: f["valor"] for f in db.execute("SELECT clave, valor FROM parametros").fetchall()}


def guardar(db, clave, valor):
    """Cambia el valor de un parámetro."""
    db.execute("UPDATE parametros SET valor = ? WHERE clave = ?", (valor, clave))
