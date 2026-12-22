"""SERVICIO · Importar horarios y turnos desde Excel (RF-01-10).

Los nombres de columnas (COLUMNAS) son un supuesto por confirmar con el archivo real de NetPlus.
"""
from app.modelos import auditoria_modelo, horario_modelo, importacion_modelo
from app.servicios import cierre_servicio, importacion_servicio

COLUMNAS = {
    "id del empleado": "id", "id empleado": "id", "codigo": "id",
    "nombres": "nombres", "nombre": "nombres", "departamento": "depto",
    "tipo de horario": "tipo", "horario": "tipo", "turno": "tipo", "tipo de turno": "tipo",
    "hora de inicio": "hora_inicio", "hora inicio": "hora_inicio", "entrada": "hora_inicio",
    "hora de fin": "hora_fin", "hora fin": "hora_fin", "salida": "hora_fin",
    "fecha inicio": "desde", "fecha de inicio": "desde", "desde": "desde", "vigencia desde": "desde",
    "fecha fin": "hasta", "fecha de fin": "hasta", "hasta": "hasta", "vigencia hasta": "hasta",
}
REQUERIDAS = ("id", "hora_inicio", "hora_fin", "desde")
OBLIGATORIOS = {"id": "Id del Empleado", "hora_inicio": "Hora de Inicio", "hora_fin": "Hora de Fin", "desde": "Fecha Inicio"}
TIPOS = {"fijo": "FIJO", "rotativo": "ROTATIVO", "temporal": "TEMPORAL", "turno": "ROTATIVO", "jornada": "FIJO"}


def procesar_archivo(db, archivo, id_usuario):
    """Lee el Excel, valida fila por fila, guarda los horarios correctos y anota las incidencias."""
    error = importacion_servicio.validar_archivo(archivo)
    if error == "Debes seleccionar un archivo.":
        return {"ok": False, "mensaje": error}
    if error:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, error, "HORARIOS")
    try:
        filas = importacion_servicio.leer_tabla(archivo, COLUMNAS, REQUERIDAS)
    except Exception:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, importacion_servicio.MENSAJE_ARCHIVO_ILEGIBLE, "HORARIOS")
    if filas is None:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, "No se reconoce el reporte de horarios: faltan las columnas "
                                     "Id del Empleado, Hora de Inicio, Hora de Fin y Fecha Inicio.", "HORARIOS")

    id_imp = importacion_modelo.crear(db, id_usuario, archivo.filename, "HOJA_UNICA", "HORARIOS")
    incidencias, validos, vistos = [], [], set()
    for _hoja, n, dato in filas:
        vacios = [txt for c, txt in OBLIGATORIOS.items() if not dato.get(c)]
        if vacios:
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: falta {', '.join(vacios)}"))
            continue
        inicio, fin = importacion_servicio.hora_valida(dato["hora_inicio"]), importacion_servicio.hora_valida(dato["hora_fin"])
        desde = importacion_servicio.fecha_valida(dato["desde"])
        hasta = importacion_servicio.fecha_valida(dato["hasta"]) if dato.get("hasta") else None
        if not inicio or not fin or not desde or (dato.get("hasta") and not hasta):
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: hora o fecha no válida"))
            continue
        if hasta and hasta < desde:  # RN-05
            incidencias.append((n, "INCONSISTENTE", f"Fila {n}: la vigencia termina ({importacion_servicio.dma(hasta)}) antes de empezar ({importacion_servicio.dma(desde)})"))
            continue
        if cierre_servicio.esta_cerrado(db, desde, hasta or "9999-12-31"):
            incidencias.append((n, "PERIODO CERRADO", f"Fila {n}: la vigencia toca un periodo cerrado"))
            continue
        id_col = importacion_servicio.colaborador_de_fila(db, dato)
        if not id_col:
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: el colaborador {dato['id']} no está registrado y la fila no trae su nombre"))
            continue
        clave = (id_col, desde, inicio)
        if clave in vistos or horario_modelo.existe(db, *clave):
            incidencias.append((n, "DUPLICADO", f"Fila {n}: {(dato.get('nombres') or id_col).title()} ({id_col}) ya tiene el horario de las {inicio} desde el {importacion_servicio.dma(desde)}"))
            continue
        vistos.add(clave)
        tipo = TIPOS.get(importacion_servicio.normalizar(dato.get("tipo") or "fijo").split(" ")[0], (dato.get("tipo") or "FIJO").upper())
        validos.append({"id": id_col, "tipo": tipo, "hora_inicio": inicio, "hora_fin": fin, "desde": desde, "hasta": hasta})

    horario_modelo.insertar_lote(db, id_imp, validos)
    resultado = "FALLIDA" if not validos else ("CON OBSERVACIONES" if incidencias else "EXITOSA")
    importacion_modelo.guardar_incidencias(db, id_imp, incidencias)
    importacion_modelo.cerrar(db, id_imp, len(filas), len(validos), len(incidencias), resultado)
    auditoria_modelo.registrar(db, id_usuario, "IMPORTACION",
                             f"Horarios {archivo.filename}: {len(validos)} cargados, {len(incidencias)} con error ({resultado})")
    db.commit()
    return {"ok": bool(validos), "id_importacion": id_imp, "resultado": resultado,
            "mensaje": f"Se cargaron {len(validos)} de {len(filas)} horarios."}
