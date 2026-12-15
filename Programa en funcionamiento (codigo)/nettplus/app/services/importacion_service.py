"""Lógica de negocio del módulo M1 Importación de datos.

Cubre: RF-01-1 cargar archivo · RF-01-2 identificar formato · RF-01-3 validar campos
RF-01-4 duplicados · RF-01-5 incompletos · RF-01-6 inconsistencias
RF-01-7 almacenar registros válidos · RF-01-8 registrar resultado (también las cargas rechazadas) · RF-02-1/02-2 colaboradores
"""
import csv
import io
import os
import re
import unicodedata
from datetime import datetime

import pandas as pd


def _dma(fecha_iso):
    return f"{fecha_iso[8:10]}/{fecha_iso[5:7]}/{fecha_iso[:4]}"

from app.repositories import asistencia_repo, auditoria_repo, colaborador_repo, importacion_repo

EXTENSIONES = {".xlsx", ".xls", ".csv"}

# Columnas del "Reporte de Marcaciones" de Z-BioTime (nombre normalizado -> campo interno)
COLUMNAS = {
    "id del empleado": "id", "id empleado": "id", "codigo": "id",
    "nombres": "nombres", "nombre": "nombres",
    "id de departamento": "id_depto",
    "departamento": "depto",
    "id del cargo": "id_cargo",
    "fecha": "fecha",
    "hora": "hora",
    "tipo de marcacion": "tipo_marcacion",
    "tipo": "forma",
    "fuente de datos": "fuente",
}
OBLIGATORIOS = {"id": "Id del Empleado", "fecha": "Fecha", "hora": "Hora", "tipo_marcacion": "Tipo de Marcación"}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto).strip().lower()


def _vacio(valor):
    return valor is None or (isinstance(valor, float) and pd.isna(valor)) or str(valor).strip() in ("", "nan", "NaT")


def _fecha(valor):
    texto = str(valor).strip()
    for formato in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).date().isoformat()
        except ValueError:
            pass
    return None


def _hora(valor):
    texto = str(valor).strip()
    for formato in ("%H:%M", "%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).strftime("%H:%M")
        except ValueError:
            pass
    return None


def _id_texto(valor):
    texto = str(valor).strip()
    return texto[:-2] if texto.endswith(".0") else texto


def _id_departamento(db, id_texto, nombre):
    """Devuelve el id numérico del departamento. Si Z-BioTime trae un código
    no numérico (p. ej. "D01"), se busca o se crea el departamento por su nombre."""
    nombre = nombre.title() if nombre else None
    if id_texto and str(id_texto).isdigit():
        if nombre:
            colaborador_repo.guardar_departamento(db, int(id_texto), nombre)
        return int(id_texto)
    if not nombre:
        return None
    fila = db.execute("SELECT id_departamento FROM departamentos WHERE nombre = ?", (nombre,)).fetchone()
    if fila:
        return fila[0]
    nuevo = db.execute("SELECT COALESCE(MAX(id_departamento), 0) + 1 FROM departamentos").fetchone()[0]
    colaborador_repo.guardar_departamento(db, nuevo, nombre)
    return nuevo


def leer_hojas(archivo):
    """RF-01-2: lee todas las hojas y ubica la fila de encabezados de cada una."""
    hojas = _leer_archivo(archivo)
    encontradas = []
    for nombre_hoja, df in hojas.items():
        for i in range(min(len(df), 15)):
            fila = [_norm(v) for v in df.iloc[i].tolist()]
            if "fecha" in fila and any(c in fila for c in ("id del empleado", "id empleado", "codigo")):
                mapa = {}
                for j, celda in enumerate(fila):
                    if celda in COLUMNAS and COLUMNAS[celda] not in mapa:
                        mapa[COLUMNAS[celda]] = j
                encontradas.append((nombre_hoja, df, i, mapa))
                break
    return encontradas


def registrar_fallida(db, archivo, id_usuario, motivo, tipo="MARCACIONES"):
    """RF-01-8 / RN-03: toda importación queda registrada, también la que se rechaza por formato.
    Guarda la carga como FALLIDA, con el motivo como incidencia, y deja el evento de auditoría."""
    id_imp = importacion_repo.crear(db, id_usuario, archivo.filename, None, tipo)
    importacion_repo.guardar_incidencias(db, id_imp, [(None, "FORMATO", motivo)])
    importacion_repo.cerrar(db, id_imp, 0, 0, 0, "FALLIDA")
    auditoria_repo.registrar(db, id_usuario, "IMPORTACION", f"{archivo.filename}: FALLIDA ({motivo})")
    db.commit()
    return {"ok": False, "id_importacion": id_imp, "resultado": "FALLIDA", "mensaje": motivo}


def procesar_archivo(db, archivo, id_usuario):
    """Procesa el Excel de marcaciones. Devuelve un diccionario con el resultado."""
    if archivo is None or archivo.filename == "":
        return {"ok": False, "mensaje": "Debes seleccionar un archivo."}
    _, extension = os.path.splitext(archivo.filename)
    if extension.lower() not in EXTENSIONES:
        return registrar_fallida(db, archivo, id_usuario, "Formato no compatible. Solo se admiten archivos .xlsx, .xls y .csv.")

    try:
        hojas = leer_hojas(archivo)
    except Exception:
        return registrar_fallida(db, archivo, id_usuario, "No se pudo leer el archivo. Verifica que sea un Excel o CSV válido.")
    if not hojas:
        return registrar_fallida(db, archivo, id_usuario, "No se reconoce el formato: no se encontró la fila de encabezados "
                                                           "(Id del Empleado, Fecha, Hora, Tipo de Marcación).")

    faltan = [texto for campo, texto in OBLIGATORIOS.items() if any(campo not in h[3] for h in hojas)]
    if faltan:
        return registrar_fallida(db, archivo, id_usuario, "Faltan columnas obligatorias: " + ", ".join(faltan) + ".")

    formato = "HOJA_UNICA" if len(hojas) == 1 else "HOJA_POR_COLABORADOR"
    id_imp = importacion_repo.crear(db, id_usuario, archivo.filename, formato)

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

            if _norm(dato["tipo_marcacion"]) not in ("entrada", "salida"):
                incidencias.append((n_fila, "INCOMPLETO", f"{prefijo}fila {n_fila}: tipo de marcación no válido"))
                continue
            id_col = _id_texto(dato["id"])
            clave = (id_col, fecha, hora)
            if clave in vistos or asistencia_repo.existe(db, *clave):
                incidencias.append((n_fila, "DUPLICADO", f"{prefijo}fila {n_fila}: {dato.get('nombres') or id_col} ({id_col}) ya tiene una marcación el {_dma(fecha)} a las {hora}"))
                continue
            vistos.add(clave)
            validos.append({
                "id": id_col, "nombres": dato.get("nombres") or f"Colaborador {id_col}",
                "id_depto": _id_texto(dato["id_depto"]) if dato.get("id_depto") else None,
                "depto": dato.get("depto"), "id_cargo": dato.get("id_cargo"),
                "fecha": fecha, "hora": hora, "tipo": dato["tipo_marcacion"].capitalize(),
                "forma": dato.get("forma"), "fuente": dato.get("fuente"),
            })

    # RF-02-1 / RF-02-2: registrar o actualizar colaboradores y departamentos
    for v in validos:
        id_depto = _id_departamento(db, v.get("id_depto"), v.get("depto"))
        colaborador_repo.guardar(db, v["id"], v["nombres"].title(), id_depto, v["id_cargo"])

    # RF-01-7: almacenar registros válidos
    asistencia_repo.insertar_lote(db, id_imp, validos)

    # RF-01-6: inconsistencias por colaborador y día
    nombres = {v["id"]: v["nombres"].title() for v in validos}
    dias = sorted({(v["id"], v["fecha"]) for v in validos})
    for id_col, fecha in dias:
        tipos = asistencia_repo.tipos_del_dia(db, id_col, fecha)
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

    importacion_repo.guardar_incidencias(db, id_imp, incidencias)
    importacion_repo.cerrar(db, id_imp, leidos, len(validos), errores, resultado)
    auditoria_repo.registrar(db, id_usuario, "IMPORTACION",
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
    """Une las filas de todas las hojas que tengan los encabezados `requeridas` (nombres normalizados).
    Devuelve [(nombre_hoja, numero_fila, {campo: valor})] o None si ninguna hoja tiene el formato."""
    hojas = _leer_archivo(archivo)
    filas, reconocida = [], False
    for nombre_hoja, df in hojas.items():
        for i in range(min(len(df), 15)):
            encabezado = [_norm(v) for v in df.iloc[i].tolist()]
            mapa = {}
            for j, celda in enumerate(encabezado):
                if celda in columnas and columnas[celda] not in mapa:
                    mapa[columnas[celda]] = j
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
    """Controles comunes previos (RF-01-1). Devuelve un mensaje de error o None."""
    if archivo is None or archivo.filename == "":
        return "Debes seleccionar un archivo."
    _, extension = os.path.splitext(archivo.filename)
    if extension.lower() not in EXTENSIONES:
        return "Formato no compatible. Solo se admiten archivos .xlsx, .xls y .csv."
    return None


def colaborador_de_fila(db, dato):
    """RF-02-1: el colaborador debe existir; si no existe y la fila trae su nombre, se registra."""
    id_col = _id_texto(dato["id"])
    if colaborador_repo.obtener(db, id_col):
        return id_col
    if dato.get("nombres"):
        id_depto = _id_departamento(db, None, dato.get("depto"))
        colaborador_repo.guardar(db, id_col, dato["nombres"].title(), id_depto, None)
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
    """Devuelve lo que el sistema reconoce del archivo: hojas, columnas encontradas y faltantes,
    cantidad de filas, colaboradores, rango de fechas y una muestra de las primeras filas."""
    from app.services import horario_service, novedad_service
    columnas, obligatorios = {
        "MARCACIONES": (COLUMNAS, OBLIGATORIOS),
        "HORARIOS": (horario_service.COLUMNAS, horario_service.OBLIGATORIOS),
        "SOLICITUDES": (novedad_service.COLUMNAS, novedad_service.OBLIGATORIOS),
    }[tipo]
    salida = {"ok": False, "hojas": 0, "hojas_reconocidas": [], "columnas": [], "faltan": list(obligatorios.values()),
              "filas": 0, "colaboradores": 0, "desde": None, "hasta": None, "encabezados": [], "muestra": [], "error": None}
    try:
        hojas = _leer_archivo(ruta)
    except Exception:
        salida["error"] = "No se pudo leer el archivo. Verifica que sea un Excel o CSV válido y que no esté dañado."
        return salida
    salida["hojas"] = len(hojas)
    ids, fechas = set(), []
    for nombre_hoja, df in hojas.items():
        mejor, fila_enc, mapa_mejor = 0, None, {}
        for i in range(min(len(df), 15)):
            encabezado = [_norm(v) for v in df.iloc[i].tolist()]
            mapa = {}
            for j, celda in enumerate(encabezado):
                if celda in columnas and columnas[celda] not in mapa:
                    mapa[columnas[celda]] = j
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


def _leer_archivo(archivo):
    """Lee Excel o CSV (UTF-8/Windows-1252; coma, punto y coma o tabulador)."""
    nombre = getattr(archivo, 'filename', str(archivo))
    if not nombre.lower().endswith('.csv'):
        return pd.read_excel(archivo, sheet_name=None, header=None, dtype=str)
    if isinstance(archivo, (str, os.PathLike)):
        with open(archivo, 'rb') as entrada:
            contenido = entrada.read()
    else:
        archivo.seek(0)
        contenido = archivo.read()
    try:
        texto = contenido.decode('utf-8-sig')
    except UnicodeDecodeError:
        texto = contenido.decode('cp1252')
    # La fila de título puede tener menos columnas que los datos.
    delimitador = max((',', ';', '\t'), key=lambda d: max((l.count(d) for l in texto.splitlines()[:15]), default=0))
    filas = list(csv.reader(io.StringIO(texto), delimiter=delimitador))
    return {'CSV': pd.DataFrame(filas)}
