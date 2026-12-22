"""SERVICIO · Importar marcaciones desde Excel o CSV (módulo M1).

procesar_archivo() es la principal: RF-01-2 formato · RF-01-3 campos · RF-01-4 duplicados ·
RF-01-5 incompletos · RF-01-6 inconsistencias · RF-01-7 guardar · RF-01-8 registrar el resultado.
analizar() es la vista previa. Horarios y novedades reutilizan las funciones de lectura.

Sprint 4 · SCRUM-41 (adaptar la importación al archivo real de NetPlus):
- Los tres reportes se pueden subir en Excel o CSV (ver lector_archivos_servicio.py).
- Se reconocen también los nombres de columna alternativos que usa Z-BioTime según su versión.
- El tipo de marcación se valida: solo «Entrada» o «Salida» (también «Check In» / «Check Out»).
- Las columnas obligatorias se revisan en todas las hojas, no solo en la primera.
"""
import re
import unicodedata
from datetime import datetime

import pandas as pd

from app.modelos import asistencia_modelo, auditoria_modelo, colaborador_modelo, importacion_modelo
from app.servicios import cierre_servicio, lector_archivos_servicio

EXTENSIONES = lector_archivos_servicio.EXTENSIONES_ADMITIDAS
MENSAJE_FORMATO_NO_ADMITIDO = f"Formato no compatible. Solo se admiten archivos {lector_archivos_servicio.TEXTO_EXTENSIONES}."
MENSAJE_ARCHIVO_ILEGIBLE = "No se pudo leer el archivo. Verifica que sea un Excel o CSV válido y que no esté dañado."

# Columnas del "Reporte de Marcaciones" de Z-BioTime (nombre normalizado -> campo interno).
# Se incluyen los nombres alternativos que aparecen según la versión o el idioma del sistema (SCRUM-41).
COLUMNAS = {
    "id del empleado": "id", "id de empleado": "id", "id empleado": "id", "codigo": "id",
    "codigo de empleado": "id", "employee id": "id",
    "nombres": "nombres", "nombre": "nombres", "nombre completo": "nombres",
    "id de departamento": "id_depto", "id del departamento": "id_depto",
    "departamento": "depto",
    "id del cargo": "id_cargo", "id de cargo": "id_cargo",
    "fecha": "fecha", "fecha de marcacion": "fecha",
    "hora": "hora", "hora de marcacion": "hora",
    "tipo de marcacion": "tipo_marcacion", "estado de marcacion": "tipo_marcacion",
    "tipo": "forma", "tipo de verificacion": "forma",
    "fuente de datos": "fuente", "fuente": "fuente",
}
OBLIGATORIOS = {"id": "Id del Empleado", "fecha": "Fecha", "hora": "Hora", "tipo_marcacion": "Tipo de Marcación"}

# Valores aceptados en «Tipo de Marcación» (normalizados) -> valor que se guarda
TIPOS_DE_MARCACION = {
    "entrada": "Entrada", "check in": "Entrada", "check-in": "Entrada", "ingreso": "Entrada",
    "salida": "Salida", "check out": "Salida", "check-out": "Salida",
}


def _dma(fecha_iso):
    """2026-11-03 -> 03/11/2026."""
    return f"{fecha_iso[8:10]}/{fecha_iso[5:7]}/{fecha_iso[:4]}"


def _norm(texto):
    """Quita tildes y mayúsculas para comparar los encabezados del Excel."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto).strip().lower()


def _vacio(valor):
    """True si la celda está vacía."""
    return valor is None or (isinstance(valor, float) and pd.isna(valor)) or str(valor).strip() in ("", "nan", "NaT")


def _fecha(valor):
    """Lee una fecha en cualquiera de los formatos aceptados."""
    texto = str(valor).strip()
    for formato in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).date().isoformat()
        except ValueError:
            pass
    return None


def _hora(valor):
    """Lee una hora y la deja como HH:MM."""
    texto = str(valor).strip()
    for formato in ("%H:%M", "%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).strftime("%H:%M")
        except ValueError:
            pass
    return None


def tipo_de_marcacion(valor):
    """Devuelve «Entrada» o «Salida», o None si el valor no es un tipo de marcación válido."""
    return TIPOS_DE_MARCACION.get(_norm(valor))


def _id_texto(valor):
    """Excel a veces convierte el código 4 en 4.0: lo corrige."""
    texto = str(valor).strip()
    return texto[:-2] if texto.endswith(".0") else texto


def _id_departamento(db, id_texto, nombre):
    """Id del departamento. Si el Excel trae un código no numérico, lo busca o lo crea por su nombre."""
    nombre = nombre.title() if nombre else None
    if id_texto and str(id_texto).isdigit():
        if nombre:
            colaborador_modelo.guardar_departamento(db, int(id_texto), nombre)
        return int(id_texto)
    if not nombre:
        return None
    existente = colaborador_modelo.id_departamento_por_nombre(db, nombre)
    if existente is not None:
        return existente
    nuevo = colaborador_modelo.siguiente_id_departamento(db)
    colaborador_modelo.guardar_departamento(db, nuevo, nombre)
    return nuevo


def mapa_de_columnas(encabezado, columnas):
    """Relaciona cada campo interno con el número de columna donde está en la fila `encabezado`.
    Si un campo aparece dos veces, se usa la primera columna."""
    mapa = {}
    for numero_columna, celda in enumerate(encabezado):
        campo = columnas.get(_norm(celda))
        if campo and campo not in mapa:
            mapa[campo] = numero_columna
    return mapa


def leer_hojas(archivo):
    """RF-01-2: lee las hojas del Excel o CSV y encuentra la fila de encabezados de cada una.
    Una hoja se reconoce si en sus primeras 15 filas hay una con el código del empleado y la fecha.
    Devuelve [(nombre_hoja, DataFrame, fila_de_encabezados, mapa_de_columnas)]."""
    encontradas = []
    for nombre_hoja, df in lector_archivos_servicio.leer_hojas(archivo).items():
        for numero_fila in range(min(len(df), 15)):
            mapa = mapa_de_columnas(df.iloc[numero_fila].tolist(), COLUMNAS)
            if "id" in mapa and "fecha" in mapa:
                encontradas.append((nombre_hoja, df, numero_fila, mapa))
                break
    return encontradas


def columnas_obligatorias_faltantes(hojas):
    """Nombres de las columnas obligatorias que faltan en al menos una de las hojas reconocidas."""
    return [texto for campo, texto in OBLIGATORIOS.items() if any(campo not in mapa for _, _, _, mapa in hojas)]


def registrar_fallida(db, archivo, id_usuario, motivo, tipo="MARCACIONES"):
    """RF-01-8 / RN-03: deja registrada como FALLIDA una carga rechazada."""
    id_imp = importacion_modelo.crear(db, id_usuario, archivo.filename, None, tipo)
    importacion_modelo.guardar_incidencias(db, id_imp, [(None, "FORMATO", motivo)])
    importacion_modelo.cerrar(db, id_imp, 0, 0, 0, "FALLIDA")
    auditoria_modelo.registrar(db, id_usuario, "IMPORTACION", f"{archivo.filename}: FALLIDA ({motivo})")
    db.commit()
    return {"ok": False, "id_importacion": id_imp, "resultado": "FALLIDA", "mensaje": motivo}


def procesar_archivo(db, archivo, id_usuario):
    """Importa el Excel de marcaciones y devuelve el resultado."""
    if archivo is None or archivo.filename == "":
        return {"ok": False, "mensaje": "Debes seleccionar un archivo."}
    if not lector_archivos_servicio.es_extension_admitida(archivo):
        return registrar_fallida(db, archivo, id_usuario, MENSAJE_FORMATO_NO_ADMITIDO)

    try:
        hojas = leer_hojas(archivo)
    except Exception:
        return registrar_fallida(db, archivo, id_usuario, MENSAJE_ARCHIVO_ILEGIBLE)
    if not hojas:
        return registrar_fallida(db, archivo, id_usuario, "No se reconoce el formato: no se encontró la fila de encabezados "
                                                           "(Id del Empleado, Fecha, Hora, Tipo de Marcación).")

    faltan = columnas_obligatorias_faltantes(hojas)
    if faltan:
        return registrar_fallida(db, archivo, id_usuario, "Faltan columnas obligatorias: " + ", ".join(faltan) + ".")

    formato = "HOJA_UNICA" if len(hojas) == 1 else "HOJA_POR_COLABORADOR"
    id_imp = importacion_modelo.crear(db, id_usuario, archivo.filename, formato)

    incidencias, validos, vistos = [], [], set()
    leidos = 0
    for nombre_hoja, df, fila_enc, mapa in hojas:
        prefijo = f"Hoja {nombre_hoja}, " if formato == "HOJA_POR_COLABORADOR" else ""
        for i in range(fila_enc + 1, len(df)):
            fila = df.iloc[i].tolist()
            if all(_vacio(v) for v in fila):
                continue
            leidos += 1
            n_fila = i + 1
            dato = {campo: (None if _vacio(fila[col]) else str(fila[col]).strip()) for campo, col in mapa.items()}

            vacios = [OBLIGATORIOS[c] for c in OBLIGATORIOS if not dato.get(c)]
            if vacios:
                incidencias.append((n_fila, "INCOMPLETO", f"{prefijo}fila {n_fila}: falta {', '.join(vacios)}"))
                continue
            fecha, hora = _fecha(dato["fecha"]), _hora(dato["hora"])
            if not fecha or not hora:
                campo = "Fecha" if not fecha else "Hora"
                incidencias.append((n_fila, "INCOMPLETO", f"{prefijo}fila {n_fila}: {campo} no válida ({dato[campo.lower()]})"))
                continue

            tipo = tipo_de_marcacion(dato["tipo_marcacion"])
            if not tipo:
                incidencias.append((n_fila, "INCOMPLETO", f"{prefijo}fila {n_fila}: Tipo de Marcación no válido "
                                                          f"({dato['tipo_marcacion']}). Debe ser Entrada o Salida"))
                continue

            if cierre_servicio.esta_cerrado(db, fecha):
                incidencias.append((n_fila, "PERIODO CERRADO", f"{prefijo}fila {n_fila}: el {_dma(fecha)} pertenece a un periodo cerrado"))
                continue

            id_col = _id_texto(dato["id"])
            clave = (id_col, fecha, hora)
            if clave in vistos or asistencia_modelo.existe(db, *clave):
                incidencias.append((n_fila, "DUPLICADO", f"{prefijo}fila {n_fila}: {dato.get('nombres') or id_col} ({id_col}) ya tiene una marcación el {_dma(fecha)} a las {hora}"))
                continue
            vistos.add(clave)
            validos.append({
                "id": id_col, "nombres": dato.get("nombres") or f"Colaborador {id_col}",
                "id_depto": _id_texto(dato["id_depto"]) if dato.get("id_depto") else None,
                "depto": dato.get("depto"), "id_cargo": dato.get("id_cargo"),
                "fecha": fecha, "hora": hora, "tipo": tipo,
                "forma": dato.get("forma"), "fuente": dato.get("fuente"),
            })

    # RF-02-1 / RF-02-2: registrar o actualizar colaboradores y departamentos
    for v in validos:
        id_depto = _id_departamento(db, v.get("id_depto"), v.get("depto"))
        colaborador_modelo.guardar(db, v["id"], v["nombres"].title(), id_depto, v["id_cargo"])

    # RF-01-7: almacenar registros válidos
    asistencia_modelo.insertar_lote(db, id_imp, validos)

    # RF-01-6: inconsistencias por colaborador y día
    nombres = {v["id"]: v["nombres"].title() for v in validos}
    dias = sorted({(v["id"], v["fecha"]) for v in validos})
    for id_col, fecha in dias:
        tipos = asistencia_modelo.tipos_del_dia(db, id_col, fecha)
        repetido = any(a == b for a, b in zip(tipos, tipos[1:]))
        if len(tipos) % 2 == 1 or repetido or (tipos and tipos[0] != "Entrada"):
            incidencias.append((None, "INCONSISTENTE",
                                f"{nombres[id_col]} ({id_col}), {_dma(fecha)}: {' → '.join(tipos)}. "
                                + ("Falta una marcación de salida." if len(tipos) % 2 == 1 else "Hay marcaciones del mismo tipo seguidas.")))

    errores = sum(1 for inc in incidencias if inc[1] != "INCONSISTENTE")
    inconsistentes = len(incidencias) - errores
    if not validos:
        resultado = "FALLIDA"
    elif incidencias:
        resultado = "CON OBSERVACIONES"
    else:
        resultado = "EXITOSA"

    importacion_modelo.guardar_incidencias(db, id_imp, incidencias)
    importacion_modelo.cerrar(db, id_imp, leidos, len(validos), errores, resultado)
    auditoria_modelo.registrar(db, id_usuario, "IMPORTACION",
                             f"{archivo.filename}: {len(validos)} cargados, {errores} con error, {inconsistentes} inconsistencias ({resultado})")
    db.commit()

    return {
        "ok": bool(validos), "id_importacion": id_imp, "resultado": resultado, "formato": formato,
        "leidos": leidos, "cargados": len(validos), "errores": errores, "inconsistentes": inconsistentes,
        "colaboradores": len({v["id"] for v in validos}),
        "mensaje": f"Se cargaron {len(validos)} de {leidos} marcaciones.",
    }


# ---------------------------------------------------------------------------
# Sprint 3: lectura común para los reportes de horarios (RF-01-10) y de solicitudes (RF-01-9)
# ---------------------------------------------------------------------------

def leer_tabla(archivo, columnas, requeridas):
    """Lee los Excel de horarios y de solicitudes. Devuelve None si no tienen las columnas necesarias."""
    filas, reconocida = [], False
    for nombre_hoja, df in lector_archivos_servicio.leer_hojas(archivo).items():
        for i in range(min(len(df), 15)):
            mapa = mapa_de_columnas(df.iloc[i].tolist(), columnas)
            if all(r in mapa for r in requeridas):
                reconocida = True
                for k in range(i + 1, len(df)):
                    fila = df.iloc[k].tolist()
                    if all(_vacio(v) for v in fila):
                        continue
                    dato = {c: (None if _vacio(fila[col]) else str(fila[col]).strip()) for c, col in mapa.items()}
                    filas.append((nombre_hoja, k + 1, dato))
                break
    return filas if reconocida else None


def validar_archivo(archivo):
    """RF-01-1: revisa que haya archivo y que sea Excel o CSV. Devuelve el error o None."""
    if archivo is None or archivo.filename == "":
        return "Debes seleccionar un archivo."
    if not lector_archivos_servicio.es_extension_admitida(archivo):
        return MENSAJE_FORMATO_NO_ADMITIDO
    return None


def colaborador_de_fila(db, dato):
    """RF-02-1: busca al colaborador; si no existe y la fila trae su nombre, lo registra."""
    id_col = _id_texto(dato["id"])
    if colaborador_modelo.obtener(db, id_col):
        return id_col
    if dato.get("nombres"):
        id_depto = _id_departamento(db, None, dato.get("depto"))
        colaborador_modelo.guardar(db, id_col, dato["nombres"].title(), id_depto, None)
        return id_col
    return None


fecha_valida = _fecha
hora_valida = _hora
normalizar = _norm
dma = _dma


# ---------------------------------------------------------------------------
# Vista previa antes de importar (03/12/2026): revisa el archivo sin guardar nada
# ---------------------------------------------------------------------------

def analizar(ruta, tipo="MARCACIONES"):
    """Vista previa: dice qué reconoce el sistema del Excel, sin guardar nada."""
    from app.servicios import horarios_servicio, novedades_servicio
    columnas, obligatorios = {
        "MARCACIONES": (COLUMNAS, OBLIGATORIOS),
        "HORARIOS": (horarios_servicio.COLUMNAS, horarios_servicio.OBLIGATORIOS),
        "SOLICITUDES": (novedades_servicio.COLUMNAS, novedades_servicio.OBLIGATORIOS),
    }[tipo]
    salida = {"ok": False, "hojas": 0, "hojas_reconocidas": [], "columnas": [], "faltan": list(obligatorios.values()),
              "filas": 0, "colaboradores": 0, "desde": None, "hasta": None, "encabezados": [], "muestra": [], "error": None}
    try:
        hojas = lector_archivos_servicio.leer_hojas(ruta)
    except Exception:
        salida["error"] = MENSAJE_ARCHIVO_ILEGIBLE
        return salida
    salida["hojas"] = len(hojas)
    ids, fechas = set(), []
    for nombre_hoja, df in hojas.items():
        mejor, fila_enc, mapa_mejor = 0, None, {}
        for i in range(min(len(df), 15)):
            mapa = mapa_de_columnas(df.iloc[i].tolist(), columnas)
            if len(mapa) > mejor:
                mejor, fila_enc, mapa_mejor = len(mapa), i, mapa
        if fila_enc is None or mejor < 2:
            continue
        salida["hojas_reconocidas"].append(nombre_hoja)
        if not salida["columnas"]:
            originales = df.iloc[fila_enc].tolist()
            inverso = {j: campo for campo, j in mapa_mejor.items()}
            salida["columnas"] = [(str(v) if not _vacio(v) else f"(columna {j + 1})", inverso.get(j))
                                  for j, v in enumerate(originales)]
            salida["faltan"] = [texto for campo, texto in obligatorios.items() if campo not in mapa_mejor]
            usados = sorted(mapa_mejor.values())
            salida["encabezados"] = [str(originales[j]) for j in usados]
        for k in range(fila_enc + 1, len(df)):
            fila = df.iloc[k].tolist()
            if all(_vacio(v) for v in fila):
                continue
            salida["filas"] += 1
            if "id" in mapa_mejor and not _vacio(fila[mapa_mejor["id"]]):
                ids.add(_id_texto(fila[mapa_mejor["id"]]))
            campo_fecha = "fecha" if "fecha" in mapa_mejor else ("desde" if "desde" in mapa_mejor else None)
            if campo_fecha and not _vacio(fila[mapa_mejor[campo_fecha]]):
                f = _fecha(fila[mapa_mejor[campo_fecha]])
                if f:
                    fechas.append(f)
            if len(salida["muestra"]) < 8:
                usados = sorted(mapa_mejor.values())
                salida["muestra"].append(["" if _vacio(fila[j]) else str(fila[j]) for j in usados])
    salida["colaboradores"] = len(ids)
    if fechas:
        salida["desde"], salida["hasta"] = min(fechas), max(fechas)
    salida["ok"] = bool(salida["hojas_reconocidas"]) and not salida["faltan"]
    if not salida["hojas_reconocidas"]:
        salida["error"] = ("No se encontró la fila de encabezados del reporte de " +
                           {"MARCACIONES": "marcaciones", "HORARIOS": "horarios", "SOLICITUDES": "solicitudes"}[tipo] +
                           ". Revisa que elegiste la pestaña correcta.")
    salida["formato"] = ("Una hoja por colaborador" if len(salida["hojas_reconocidas"]) > 1 else "Todos en una sola hoja")
    return salida
