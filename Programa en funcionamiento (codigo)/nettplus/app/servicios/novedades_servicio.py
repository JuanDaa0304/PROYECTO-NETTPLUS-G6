"""SERVICIO · Importar permisos, ausencias, vacaciones y horas extras desde Excel (RF-01-9).

Los nombres de columnas (COLUMNAS) son un supuesto por confirmar con el archivo real de NetPlus.
Si una solicitud pendiente vuelve aprobada o rechazada, solo se actualiza su estado.
"""
from app.modelos import auditoria_modelo, importacion_modelo, novedad_modelo
from app.servicios import cierre_servicio, importacion_servicio

COLUMNAS = {
    "id del empleado": "id", "id empleado": "id", "codigo": "id",
    "nombres": "nombres", "nombre": "nombres", "departamento": "depto",
    "tipo de solicitud": "tipo", "tipo de novedad": "tipo", "tipo": "tipo", "solicitud": "tipo",
    "fecha inicio": "desde", "fecha de inicio": "desde", "desde": "desde",
    "fecha fin": "hasta", "fecha de fin": "hasta", "hasta": "hasta",
    "hora inicio": "hora_inicio", "hora de inicio": "hora_inicio",
    "hora fin": "hora_fin", "hora de fin": "hora_fin",
    "motivo": "motivo", "observacion": "motivo",
    "estado": "estado", "estado de aprobacion": "estado",
}
REQUERIDAS = ("id", "tipo", "desde", "estado")
OBLIGATORIOS = {"id": "Id del Empleado", "tipo": "Tipo de Solicitud", "desde": "Fecha Inicio", "estado": "Estado"}
TIPOS = {"permiso": "PERMISO", "ausencia": "AUSENCIA", "ausentismo": "AUSENCIA", "falta": "AUSENCIA",
         "vacaciones": "VACACIONES", "vacacion": "VACACIONES", "horas extras": "HORAS EXTRAS",
         "hora extra": "HORAS EXTRAS", "horas extra": "HORAS EXTRAS", "horas suplementarias": "HORAS EXTRAS",
         "suplementarias": "HORAS EXTRAS", "extraordinarias": "HORAS EXTRAS"}
# Catálogos para filtros y etiquetas (única definición, la usan las pantallas)
CATALOGO_TIPOS = [("PERMISO", "Permiso"), ("AUSENCIA", "Ausencia"), ("VACACIONES", "Vacaciones"), ("HORAS EXTRAS", "Horas extras")]
CATALOGO_ESTADOS = [("APROBADO", "Aprobado"), ("PENDIENTE", "Pendiente"), ("RECHAZADO", "Rechazado")]
ESTADOS = {"aprobado": "APROBADO", "aprobada": "APROBADO", "pendiente": "PENDIENTE",
           "rechazado": "RECHAZADO", "rechazada": "RECHAZADO"}


def _tipo(texto):
    """Reconoce el tipo de solicitud aunque venga escrito distinto."""
    t = importacion_servicio.normalizar(texto)
    if t in TIPOS:
        return TIPOS[t]
    for clave, valor in TIPOS.items():
        if clave in t:
            return valor
    return None


def _horas(inicio, fin):
    """Horas entre inicio y fin (si pasa la medianoche también)."""
    if not inicio or not fin:
        return None
    a = int(inicio[:2]) * 60 + int(inicio[3:])
    b = int(fin[:2]) * 60 + int(fin[3:])
    if b <= a:
        b += 24 * 60  # horas extras que pasan la medianoche
    return round((b - a) / 60, 2)


def procesar_archivo(db, archivo, id_usuario):
    """Lee el Excel, valida fila por fila, guarda las solicitudes y anota las incidencias."""
    error = importacion_servicio.validar_archivo(archivo)
    if error == "Debes seleccionar un archivo.":
        return {"ok": False, "mensaje": error}
    if error:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, error, "SOLICITUDES")
    try:
        filas = importacion_servicio.leer_tabla(archivo, COLUMNAS, REQUERIDAS)
    except Exception:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, importacion_servicio.MENSAJE_ARCHIVO_ILEGIBLE, "SOLICITUDES")
    if filas is None:
        return importacion_servicio.registrar_fallida(db, archivo, id_usuario, "No se reconoce el reporte de solicitudes: faltan las columnas "
                                     "Id del Empleado, Tipo de Solicitud, Fecha Inicio y Estado.", "SOLICITUDES")

    id_imp = importacion_modelo.crear(db, id_usuario, archivo.filename, "HOJA_UNICA", "SOLICITUDES")
    incidencias, nuevas, actualizadas, vistos = [], 0, 0, set()
    for _hoja, n, dato in filas:
        vacios = [txt for c, txt in OBLIGATORIOS.items() if not dato.get(c)]
        if vacios:
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: falta {', '.join(vacios)}"))
            continue
        tipo, estado = _tipo(dato["tipo"]), ESTADOS.get(importacion_servicio.normalizar(dato["estado"]))
        if not tipo or not estado:
            campo = f"tipo «{dato['tipo']}»" if not tipo else f"estado «{dato['estado']}»"
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: {campo} no reconocido"))
            continue
        desde = importacion_servicio.fecha_valida(dato["desde"])
        hasta = importacion_servicio.fecha_valida(dato["hasta"]) if dato.get("hasta") else desde
        h_ini = importacion_servicio.hora_valida(dato["hora_inicio"]) if dato.get("hora_inicio") else None
        h_fin = importacion_servicio.hora_valida(dato["hora_fin"]) if dato.get("hora_fin") else None
        if not desde or not hasta or (dato.get("hora_inicio") and not h_ini) or (dato.get("hora_fin") and not h_fin):
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: fecha u hora no válida"))
            continue
        if hasta < desde:  # RN-05
            incidencias.append((n, "INCONSISTENTE", f"Fila {n}: la fecha fin ({importacion_servicio.dma(hasta)}) es anterior a la de inicio ({importacion_servicio.dma(desde)})"))
            continue
        if tipo == "HORAS EXTRAS" and not (h_ini and h_fin):
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: las horas extras necesitan hora de inicio y de fin"))
            continue
        if cierre_servicio.esta_cerrado(db, desde, hasta):
            incidencias.append((n, "PERIODO CERRADO", f"Fila {n}: las fechas tocan un periodo cerrado"))
            continue
        id_col = importacion_servicio.colaborador_de_fila(db, dato)
        if not id_col:
            incidencias.append((n, "INCOMPLETO", f"Fila {n}: el colaborador {dato['id']} no está registrado y la fila no trae su nombre"))
            continue
        clave = (id_col, tipo, desde, h_ini)
        if clave in vistos:
            incidencias.append((n, "DUPLICADO", f"Fila {n}: solicitud repetida en el mismo archivo"))
            continue
        vistos.add(clave)
        previa = novedad_modelo.buscar(db, *clave)
        if previa:
            if previa["estado_aprobacion"] == estado:
                incidencias.append((n, "DUPLICADO", f"Fila {n}: {tipo.lower()} de {(dato.get('nombres') or id_col).title()} ({id_col}) del {importacion_servicio.dma(desde)} ya estaba cargado"))
            else:
                novedad_modelo.actualizar_estado(db, previa["id_novedad"], estado, id_imp)
                actualizadas += 1
            continue
        novedad_modelo.insertar(db, id_imp, {"id": id_col, "tipo": tipo, "desde": desde, "hasta": hasta,
                                           "hora_inicio": h_ini, "hora_fin": h_fin, "horas": _horas(h_ini, h_fin),
                                           "motivo": dato.get("motivo"), "estado": estado})
        nuevas += 1

    guardadas = nuevas + actualizadas
    errores = len(incidencias)
    resultado = "FALLIDA" if not guardadas else ("CON OBSERVACIONES" if incidencias else "EXITOSA")
    importacion_modelo.guardar_incidencias(db, id_imp, incidencias)
    importacion_modelo.cerrar(db, id_imp, len(filas), guardadas, errores, resultado)
    auditoria_modelo.registrar(db, id_usuario, "IMPORTACION",
                             f"Solicitudes {archivo.filename}: {nuevas} nuevas, {actualizadas} con estado actualizado, "
                             f"{errores} con error ({resultado})")
    db.commit()
    texto = f"Se cargaron {nuevas} solicitudes nuevas"
    if actualizadas:
        texto += f" y se actualizó el estado de {actualizadas}"
    return {"ok": bool(guardadas), "id_importacion": id_imp, "resultado": resultado,
            "mensaje": texto + f" (de {len(filas)} filas)."}
