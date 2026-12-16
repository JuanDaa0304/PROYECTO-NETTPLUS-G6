"""MODELO · Notas internas de la ficha (tabla notas_colaborador)."""


def listar(db, id_colaborador):
    """Notas de un colaborador."""
    return db.execute("SELECT n.*, u.nombre AS autor FROM notas_colaborador n LEFT JOIN usuarios u ON u.id_usuario = n.id_usuario "
                      "WHERE n.id_colaborador = ? ORDER BY n.id_nota DESC", (id_colaborador,)).fetchall()


def obtener(db, id_nota, id_colaborador):
    """Una nota."""
    return db.execute("SELECT * FROM notas_colaborador WHERE id_nota = ? AND id_colaborador = ?", (id_nota, id_colaborador)).fetchone()


def agregar(db, id_colaborador, id_usuario, texto):
    """Guarda una nota."""
    db.execute("INSERT INTO notas_colaborador (id_colaborador, id_usuario, texto) VALUES (?, ?, ?)",
               (id_colaborador, id_usuario, texto))


def eliminar(db, id_nota):
    """Borra una nota."""
    db.execute("DELETE FROM notas_colaborador WHERE id_nota = ?", (id_nota,))
