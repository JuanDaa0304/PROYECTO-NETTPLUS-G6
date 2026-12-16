"""Genera archivos de prueba para el Sprint 3: horarios y turnos (RF-01-10) y solicitudes de
permisos, ausencias, vacaciones y horas extras (RF-01-9).

IMPORTANTE: NetPlus todavía no nos ha enviado un ejemplo real de estos reportes de Z-BioTime.
El formato (nombres de columnas) es un SUPUESTO basado en la reunión con NetPlus: las solicitudes
traen de qué hora a qué hora, el motivo y el estado del flujo de aprobación; los horarios son fijos,
rotativos o temporales por colaborador. Cuando llegue el archivo real se ajustan los diccionarios
COLUMNAS de horarios_servicio.py y novedades_servicio.py.

Uso:  python datos/generadores/generar_horarios_solicitudes.py
Lee marcaciones_demo_hoja_unica.xlsx para justificar días en los que alguien realmente no marcó.
Crea: horarios_demo.xlsx, solicitudes_demo.xlsx y solicitudes_demo_actualizacion.xlsx (datos ficticios).
"""
import os
from datetime import date, timedelta

import pandas as pd
from openpyxl import Workbook

# Los archivos de ejemplo se leen y se guardan en datos/ejemplos (este script está en datos/generadores)
CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ejemplos")
INICIO, FIN = date(2026, 10, 21), date(2026, 11, 20)
COL_HORARIOS = ["Id del Empleado", "Nombres", "Departamento", "Tipo de Horario", "Hora de Inicio", "Hora de Fin",
                "Fecha Inicio", "Fecha Fin"]
COL_SOLICITUDES = ["Id del Empleado", "Nombres", "Departamento", "Tipo de Solicitud", "Fecha Inicio", "Hora Inicio",
                   "Fecha Fin", "Hora Fin", "Motivo", "Estado"]


def _personas_y_dias():
    df = pd.read_excel(os.path.join(CARPETA, "marcaciones_demo_hoja_unica.xlsx"), header=1, dtype=str)
    df = df[df["Fecha"].notna()]
    personas = df.drop_duplicates("Id del Empleado")[["Id del Empleado", "Nombres", "Departamento"]].values.tolist()
    marcados = set(zip(df["Id del Empleado"], df["Fecha"]))
    entradas = df[df["Tipo de Marcación"] == "Entrada"].groupby(["Id del Empleado", "Fecha"])["Hora"].min().to_dict()
    return personas, marcados, entradas


def _habiles():
    d = INICIO
    while d <= FIN:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def _libro(nombre, titulo, columnas, filas):
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31]
    ws.append([titulo])
    ws.append(columnas)
    for f in filas:
        ws.append(f)
    wb.save(os.path.join(CARPETA, nombre))


def horarios(personas):
    filas = []
    for pid, nom, dep in personas:
        if dep == "SOPORTE TECNICO":
            filas.append([pid, nom, dep, "Rotativo", "08:30", "19:00", "01-10-2026", ""])
        else:
            filas.append([pid, nom, dep, "Fijo", "08:00", "19:00", "01-10-2026", ""])
    # turno temporal: Mario Jaramillo entra a las 09:00 la semana del 16 al 20 de noviembre
    filas.append(["12", "MARIO JARAMILLO", "LOGISTICA", "Temporal", "09:00", "18:00", "16-11-2026", "20-11-2026"])
    # errores intencionales para probar la validación
    filas.append(["22", "KARINA CUENCA", "SOPORTE TECNICO", "Temporal", "07:00", "", "10-11-2026", "14-11-2026"])  # sin hora fin
    filas.append(["23", "JOSE SARANGO", "SOPORTE TECNICO", "Temporal", "07:00", "16:00", "20-11-2026", "10-11-2026"])  # vigencia al revés
    filas.append(list(filas[0]))  # duplicado
    _libro("horarios_demo.xlsx", "Reporte de Horarios", COL_HORARIOS, filas)


def solicitudes(personas, marcados, entradas):
    info = {p[0]: p for p in personas}
    ausencias = [(pid, d) for d in _habiles() for pid in info if (pid, d.strftime("%d-%m-%Y")) not in marcados]
    tardes = [(k[0], k[1]) for k, h in entradas.items() if h > "08:20"]
    filas, pendiente = [], None
    tipos = [("Vacaciones", "Vacaciones programadas", "Aprobado"), ("Ausencia", "Cita médica (IESS)", "Aprobado"),
             ("Permiso", "Calamidad doméstica", "Aprobado"), ("Ausencia", "Trámite personal", "Pendiente"),
             ("Permiso", "Asunto personal", "Rechazado"), ("Ausencia", "Enfermedad", "Aprobado")]
    for (pid, d), (tipo, motivo, estado) in zip(ausencias, tipos):
        _, nom, dep = info[pid]
        fila = [pid, nom, dep, tipo, d.strftime("%d-%m-%Y"), "", d.strftime("%d-%m-%Y"), "", motivo, estado]
        filas.append(fila)
        if estado == "Pendiente":
            pendiente = fila
    if tardes:  # llegó tarde pero con permiso aprobado de 08:00 a 09:00
        pid, f = tardes[0]
        _, nom, dep = info[pid]
        filas.append([pid, nom, dep, "Permiso", f, "08:00", f, "09:00", "Retiro de documentos en el banco", "Aprobado"])
    extras = [("11", "20-11-2026", "19:00", "21:00", "Aprobado"), ("21", "18-11-2026", "19:00", "22:30", "Aprobado"),
              ("22", "18-11-2026", "19:00", "21:00", "Pendiente"), ("31", "13-11-2026", "19:00", "20:00", "Rechazado"),
              ("41", "06-11-2026", "19:00", "23:00", "Aprobado")]
    for pid, f, hi, hf, estado in extras:
        _, nom, dep = info[pid]
        filas.append([pid, nom, dep, "Horas extras", f, hi, f, hf, "Cierre de mantenimiento de red", estado])
    # errores intencionales para probar la validación
    filas.append(["12", "MARIO JARAMILLO", "LOGISTICA", "Permiso", "05-11-2026", "", "05-11-2026", "", "Trámite", "En revisión"])
    filas.append(["13", "PAOLA RIOFRIO", "LOGISTICA", "Vacaciones", "20-11-2026", "", "10-11-2026", "", "Vacaciones", "Aprobado"])
    filas.append(["32", "FERNANDO CARRION", "VENTAS", "Horas extras", "12-11-2026", "19:00", "12-11-2026", "", "Inventario", "Aprobado"])
    _libro("solicitudes_demo.xlsx", "Reporte de Solicitudes", COL_SOLICITUDES, filas)

    # Reporte del día siguiente: el líder aprobó la solicitud pendiente
    if pendiente:
        aprobada = list(pendiente)
        aprobada[-1] = "Aprobado"
        _libro("solicitudes_demo_actualizacion.xlsx", "Reporte de Solicitudes", COL_SOLICITUDES, [aprobada])
    return pendiente


def main():
    personas, marcados, entradas = _personas_y_dias()
    horarios(personas)
    pendiente = solicitudes(personas, marcados, entradas)
    print("Archivos creados en", CARPETA, "· solicitud pendiente:", pendiente)


if __name__ == "__main__":
    main()
