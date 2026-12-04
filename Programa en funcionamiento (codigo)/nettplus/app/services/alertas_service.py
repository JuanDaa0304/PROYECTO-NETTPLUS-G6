"""Alertas automáticas (campanita de la barra superior y pantalla «Alertas»).

Se calculan con las estadísticas del periodo de corte de referencia y los umbrales de la tabla
parametros: faltas sin justificar, atrasos, días con marcación incompleta, horas extras altas,
solicitudes pendientes desde hace varios días y la última carga fallida.
Cada alerta tiene una clave; si el usuario la marca como vista no vuelve a contar en la campanita,
salvo que el valor cambie (p. ej. de 2 a 3 faltas).
"""
import hashlib
from datetime import date, timedelta

from app.services import estadisticas_service as est
from app.services import parametros
from app.services.periodo import nombre_periodo

NIVELES = {"alta": ("Alta", "mal", 0), "media": ("Media", "alerta", 1), "baja": ("Informativa", "info", 2)}

_CACHE = {}


def _huella(db, id_departamento):
    """Cambia cuando hay datos nuevos o se cambian los parámetros: invalida la caché."""
    partes = [
        str(id_departamento), date.today().isoformat(),
        str(db.execute("SELECT COALESCE(MAX(id_importacion), 0) FROM importaciones").fetchone()[0]),
        str(db.execute("SELECT COALESCE(MAX(id_novedad), 0) || '-' || COUNT(*) FROM novedades").fetchone()[0]),
        str(sorted(parametros.todos().items())),
        str(db.execute("SELECT COUNT(*) || '-' || COALESCE(MAX(fecha), '') FROM feriados").fetchone()[0]),
        str(db.execute("SELECT COUNT(*) FROM colaboradores WHERE estado_laboral = 'ACTIVO'").fetchone()[0]),
    ]
    return hashlib.md5("|".join(partes).encode()).hexdigest()


def calcular(db, id_departamento=None, incluir_cargas=True):
    clave_cache = (db.execute("PRAGMA database_list").fetchone()[2], _huella(db, id_departamento), incluir_cargas)
    if clave_cache in _CACHE:
        return _CACHE[clave_cache]

    ini, fin = est.periodo_referencia(db)
    periodo = nombre_periodo(ini, fin)
    ev = est.evaluar(db, ini, fin, id_departamento)
    u_faltas = parametros.entero("alerta_faltas")
    u_atrasos = parametros.entero("alerta_atrasos")
    u_incompletas = parametros.entero("alerta_incompletas")
    u_horas = parametros.entero("alerta_horas_extras")
    u_dias = parametros.entero("alerta_dias_pendiente")

    alertas = []

    def agregar(tipo, nivel, colaborador, titulo, detalle, valor, enlace=None):
        alertas.append({
            "clave": f"{tipo}:{colaborador['id_colaborador'] if colaborador else '-'}:{ini.isoformat()}:{valor}",
            "tipo": tipo, "nivel": nivel, "titulo": titulo, "detalle": detalle, "valor": valor,
            "id_colaborador": colaborador["id_colaborador"] if colaborador else None,
            "nombres": colaborador["nombres"] if colaborador else None,
            "departamento": colaborador["departamento"] if colaborador else None, "enlace": enlace,
        })

    for c in ev["colaboradores"]:
        t = c["totales"]
        if u_faltas and t["faltas"] >= u_faltas:
            dias = [est._a_date(f).strftime("%d/%m") for f, d in c["dias"].items() if d["estado"] == "falta"]
            agregar("faltas", "alta", c, f"{t['faltas']} faltas sin justificar",
                    f"Corte {periodo}: {', '.join(dias[:8])}{'…' if len(dias) > 8 else ''}", t["faltas"])
        if u_atrasos and t["atrasos"] >= u_atrasos:
            agregar("atrasos", "media", c, f"{t['atrasos']} atrasos en el corte",
                    f"{t['min_atraso']} minutos de atraso acumulados · puntualidad {t['puntualidad_pct']} %", t["atrasos"])
        if u_incompletas and t["incompletos"] >= u_incompletas:
            agregar("incompletas", "media", c, f"{t['incompletos']} días con marcación incompleta",
                    "Entrada sin salida o marcaciones repetidas: conviene revisarlas", t["incompletos"])
        if u_horas and t["horas_extras"] > u_horas:
            agregar("horas_extras", "baja", c, f"{t['horas_extras']:g} horas extras aprobadas",
                    f"Supera el límite configurado de {u_horas} horas en el corte", t["horas_extras"])

    # Solicitudes pendientes desde hace varios días
    limite = (date.today() - timedelta(days=u_dias)).isoformat()
    sql = ("SELECT n.*, c.nombres, d.nombre AS departamento FROM novedades n JOIN colaboradores c ON c.id_colaborador = n.id_colaborador "
           "LEFT JOIN departamentos d ON d.id_departamento = c.id_departamento "
           "WHERE n.estado_aprobacion = 'PENDIENTE' AND n.fecha_inicio <= ?")
    params = [limite]
    if id_departamento:
        sql += " AND c.id_departamento = ?"; params.append(id_departamento)
    for n in db.execute(sql + " ORDER BY n.fecha_inicio", params).fetchall():
        dias = (date.today() - date.fromisoformat(n["fecha_inicio"])).days
        tipo = est.ETIQUETA_NOVEDAD.get(n["tipo_novedad"], n["tipo_novedad"]).lower()
        alertas.append({
            "clave": f"pendiente:{n['id_novedad']}", "tipo": "pendiente", "nivel": "baja",
            "titulo": f"Solicitud de {tipo} pendiente", "detalle": f"Desde el {est._a_date(n['fecha_inicio']).strftime('%d/%m/%Y')} ({dias} días sin respuesta)",
            "valor": dias, "id_colaborador": n["id_colaborador"], "nombres": n["nombres"],
            "departamento": n["departamento"], "enlace": None,
        })

    if incluir_cargas:
        ultima = db.execute("SELECT * FROM importaciones ORDER BY id_importacion DESC LIMIT 1").fetchone()
        if ultima and ultima["resultado"] == "FALLIDA":
            alertas.append({
                "clave": f"carga:{ultima['id_importacion']}", "tipo": "carga", "nivel": "alta",
                "titulo": "La última carga falló", "detalle": f"{ultima['nombre_archivo']} · revisa el motivo en el registro de cargas",
                "valor": ultima["id_importacion"], "id_colaborador": None, "nombres": None, "departamento": None,
                "enlace": ("importacion.detalle", {"id_importacion": ultima["id_importacion"]}),
            })

    alertas.sort(key=lambda a: (NIVELES[a["nivel"]][2], -float(a["valor"] or 0)))
    resultado = {"periodo": periodo, "alertas": alertas}
    if len(_CACHE) > 50:
        _CACHE.clear()
    _CACHE[clave_cache] = resultado
    return resultado


def vistas(db, id_usuario):
    return {f[0] for f in db.execute("SELECT clave FROM alertas_vistas WHERE id_usuario = ?", (id_usuario,))}


def marcar_vistas(db, id_usuario, claves):
    db.executemany("INSERT OR IGNORE INTO alertas_vistas (id_usuario, clave) VALUES (?, ?)",
                   [(id_usuario, c) for c in claves])
    db.commit()


def resumen_para(db, id_usuario, id_departamento, incluir_cargas):
    """Alertas del usuario con la marca de vista y el número de no vistas (para la campanita)."""
    datos = calcular(db, id_departamento, incluir_cargas)
    ya_vistas = vistas(db, id_usuario)
    lista = [{**a, "vista": a["clave"] in ya_vistas} for a in datos["alertas"]]
    return {"periodo": datos["periodo"], "alertas": lista, "nuevas": sum(1 for a in lista if not a["vista"])}
