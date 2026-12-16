"""MODELO · Alertas que cada usuario ya vio (tabla alertas_vistas)."""


def vistas(db, id_usuario):
    """Alertas que el usuario ya marcó como vistas."""
    return {f[0] for f in db.execute("SELECT clave FROM alertas_vistas WHERE id_usuario = ?", (id_usuario,))}


def marcar_vistas(db, id_usuario, claves):
    """Guarda las alertas vistas."""
    db.executemany("INSERT OR IGNORE INTO alertas_vistas (id_usuario, clave) VALUES (?, ?)",
                   [(id_usuario, c) for c in claves])
