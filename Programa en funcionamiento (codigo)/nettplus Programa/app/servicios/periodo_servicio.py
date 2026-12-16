"""SERVICIO · Periodo de corte (RN-04): del día 21 al día 20 del mes siguiente.

El día de inicio se cambia en «Parámetros y feriados».
"""
from datetime import date, datetime

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _dia_corte():
    """Día en que empieza el corte (entre 2 y 28 para que exista en todos los meses)."""
    from app.servicios import parametros_servicio
    dia = parametros_servicio.entero("dia_inicio_corte")
    return min(max(dia, 2), 28)  # entre 2 y 28 para que exista en todos los meses


def periodo_de(fecha, dia_inicio=None):
    """(inicio, fin) del periodo de corte al que pertenece una fecha."""
    dia = dia_inicio or _dia_corte()
    if fecha.day >= dia:
        inicio = date(fecha.year, fecha.month, dia)
        fin_mes, fin_anio = (fecha.month % 12) + 1, fecha.year + (1 if fecha.month == 12 else 0)
        fin = date(fin_anio, fin_mes, dia - 1)
    else:
        ini_mes = 12 if fecha.month == 1 else fecha.month - 1
        ini_anio = fecha.year - 1 if fecha.month == 1 else fecha.year
        inicio = date(ini_anio, ini_mes, dia)
        fin = date(fecha.year, fecha.month, dia - 1)
    return inicio, fin


def periodo_anterior(inicio):
    """El corte anterior."""
    return periodo_de(date.fromordinal(inicio.toordinal() - 1))


def nombre_periodo(inicio, fin):
    """Nombre para mostrar: «21 oct – 20 nov 2026»."""
    return f"{inicio.day} {MESES[inicio.month - 1][:3]} – {fin.day} {MESES[fin.month - 1][:3]} {fin.year}"


def ultimos_periodos(cantidad=6, referencia=None):
    """Últimos cortes, para la lista desplegable de los filtros."""
    ref = referencia or date.today()
    salida = []
    inicio, fin = periodo_de(ref)
    for _ in range(cantidad):
        salida.append((inicio.isoformat(), nombre_periodo(inicio, fin), inicio, fin))
        inicio, fin = periodo_anterior(inicio)
    return salida


def a_fecha(texto):
    """Texto AAAA-MM-DD -> fecha, o None si no es válida."""
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
