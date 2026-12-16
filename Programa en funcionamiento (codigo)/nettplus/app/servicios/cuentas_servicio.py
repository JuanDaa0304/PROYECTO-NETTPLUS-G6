"""SERVICIO · Reglas de las contraseñas. Lo usan Cuentas y roles y Mi perfil."""
import secrets


def clave_temporal():
    """Genera una contraseña temporal al azar."""
    return "Np-" + secrets.token_urlsafe(6)


def validar_clave(clave):
    """Mínimo 8 caracteres, con letras y números. Devuelve el error o None."""
    if len(clave) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if clave.isalpha() or clave.isdigit():
        return "La contraseña debe combinar letras y números."
    return None
