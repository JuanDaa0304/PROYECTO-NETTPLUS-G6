"""Pruebas de aceptación del Sprint 4 (cada prueba usa una base SQLite temporal).

- SCRUM-40 · RF-04-7: exportar reportes a PDF.
- SCRUM-41 · RF-01-1, RF-01-9, RF-01-10: importar el archivo real de NetPlus (Excel o CSV).
- SCRUM-42 · RF-05-5: registrar correcciones de marcación conservando la original.
"""
import re
import sqlite3
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook
from werkzeug.datastructures import FileStorage

from conftest import EJEMPLOS, ingresar
from app import create_app
from app.modelos.base_datos import get_db
from app.modelos import asistencia_modelo
from app.servicios import asistencia_servicio, horarios_servicio, importacion_servicio, novedades_servicio, pdf_servicio
from app.servicios.correccion_servicio import CorreccionNoValida, FueraDeAlcance, registrar_correccion

ARCHIVO_REAL_NETPLUS = "Reporte de Marcaciones_ejemplo_NetPlus.xlsx"  # copia anonimizada del reporte real
ENCABEZADOS_MARCACIONES = ["Id del Empleado", "Nombres", "ID de Departamento", "Departamento", "ID del Cargo",
                           "Fecha", "Hora", "Tipo de Marcación", "Tipo", "Fuente de Datos"]


# ---------------------------------------------------------------------------
# Ayudantes
# ---------------------------------------------------------------------------

def id_de_usuario(db, nombre_usuario="admin"):
    return db.execute("SELECT id_usuario FROM usuarios WHERE nombre_usuario = ?", (nombre_usuario,)).fetchone()[0]


def subir(db, nombre_o_bytes, nombre_archivo=None, servicio=importacion_servicio):
    """Procesa un archivo de ejemplo (por nombre) o un contenido en bytes como si se subiera desde la pantalla."""
    if isinstance(nombre_o_bytes, bytes):
        flujo, nombre = BytesIO(nombre_o_bytes), nombre_archivo
    else:
        flujo, nombre = open(Path(EJEMPLOS) / nombre_o_bytes, "rb"), nombre_o_bytes
    with flujo:
        return servicio.procesar_archivo(db, FileStorage(stream=flujo, filename=nombre), id_de_usuario(db))


def excel_en_bytes(filas, titulo="Reporte"):
    libro = Workbook()
    hoja = libro.active
    hoja.append([titulo])
    for fila in filas:
        hoja.append(fila)
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def token_csrf_de_la_pagina(cliente, url="/marcaciones/"):
    html = cliente.get(url).get_data(as_text=True)
    encontrado = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return encontrado.group(1) if encontrado else None


def primera_marcacion(db, id_departamento=None):
    sql = ("SELECT r.* FROM registros_asistencia r JOIN colaboradores c ON c.id_colaborador = r.id_colaborador "
           + ("WHERE c.id_departamento = ? " if id_departamento else "") + "ORDER BY r.id_registro LIMIT 1")
    return db.execute(sql, (id_departamento,) if id_departamento else ()).fetchone()


# ---------------------------------------------------------------------------
# SCRUM-41 · Importación del archivo real de NetPlus
# ---------------------------------------------------------------------------

def test_scrum41_importa_el_reporte_real_de_netplus(app):
    with app.app_context():
        db = get_db()
        assert importacion_servicio.analizar(str(Path(EJEMPLOS) / ARCHIVO_REAL_NETPLUS))["ok"]
        resultado = subir(db, ARCHIVO_REAL_NETPLUS)
        assert resultado["ok"] and resultado["cargados"] == resultado["leidos"] == 22


@pytest.mark.parametrize("nombre", ["marcaciones_demo_hoja_unica.xlsx", "marcaciones_demo_por_colaborador.xlsx",
                                    "Marcaciones_prueba_NetPlus.xlsx", ARCHIVO_REAL_NETPLUS,
                                    "Marcaciones_prueba_NetPlus.csv"])
def test_scrum41_cada_formato_de_ejemplo_se_carga_y_no_se_duplica(app, nombre):
    with app.app_context():
        db = get_db()
        assert subir(db, nombre)["ok"]
        cantidad = asistencia_modelo.contar(db)
        assert not subir(db, nombre)["ok"]  # la segunda vez todas las filas son duplicadas
        assert asistencia_modelo.contar(db) == cantidad


def test_scrum41_csv_con_punto_y_coma_y_codificacion_de_windows(app):
    contenido = ("Reporte de Marcaciones\n" + ";".join(ENCABEZADOS_MARCACIONES) + "\n"
                 "501;José Peña;7;LOGÍSTICA;19;01-12-2026;07:58;Entrada;Rostro&Huella;Dispositivo\n"
                 "501;José Peña;7;LOGÍSTICA;19;01-12-2026;17:02;Salida;Rostro&Huella;Dispositivo\n").encode("cp1252")
    with app.app_context():
        db = get_db()
        resultado = subir(db, contenido, "marcaciones_windows.csv")
        assert resultado["ok"] and resultado["cargados"] == 2
        assert db.execute("SELECT nombres FROM colaboradores WHERE id_colaborador = '501'").fetchone()[0] == "José Peña"


def test_scrum41_reconoce_nombres_de_columna_alternativos(app):
    filas = [["ID de Empleado", "Nombre", "Departamento", "Fecha", "Hora", "Estado de Marcación"],
             ["601", "ANA RUIZ", "VENTAS", "2026-12-01", "08:00:00", "Check In"],
             ["601", "ANA RUIZ", "VENTAS", "2026-12-01", "17:00:00", "Check Out"]]
    with app.app_context():
        db = get_db()
        resultado = subir(db, excel_en_bytes(filas), "zbiotime_otra_version.xlsx")
        assert resultado["cargados"] == 2
        tipos = [f[0] for f in db.execute("SELECT tipo_marcacion FROM registros_asistencia ORDER BY hora_marcacion")]
        assert tipos == ["Entrada", "Salida"]


def test_scrum41_tipo_de_marcacion_no_valido_queda_como_incidencia(app):
    filas = [ENCABEZADOS_MARCACIONES,
             ["701", "LUIS MORA", "7", "LOGISTICA", "19", "01-12-2026", "08:00", "Entrada", "", ""],
             ["701", "LUIS MORA", "7", "LOGISTICA", "19", "01-12-2026", "12:00", "Almuerzo", "", ""]]
    with app.app_context():
        db = get_db()
        resultado = subir(db, excel_en_bytes(filas), "con_tipo_raro.xlsx")
        assert resultado["cargados"] == 1 and resultado["errores"] == 1
        detalle = db.execute("SELECT descripcion FROM incidencias_importacion WHERE id_importacion = ?",
                             (resultado["id_importacion"],)).fetchall()
        assert any("Tipo de Marcación no válido" in fila[0] for fila in detalle)


def test_scrum41_horarios_y_solicitudes_tambien_en_csv(app, tmp_path):
    with app.app_context():
        db = get_db()
        assert subir(db, "marcaciones_demo_hoja_unica.xlsx")["ok"]
        for nombre, servicio in (("horarios_demo.xlsx", horarios_servicio), ("solicitudes_demo.xlsx", novedades_servicio)):
            tabla = pd.read_excel(Path(EJEMPLOS) / nombre, header=None, dtype=str)
            csv = tabla.to_csv(index=False, header=False).encode("utf-8-sig")
            assert subir(db, csv, nombre.replace(".xlsx", ".csv"), servicio)["ok"]


def test_scrum41_atraso_con_horario_individual_o_con_la_hora_general(app):
    """Si la persona tiene horario importado se compara con su hora de inicio; si no, con la hora general (08:00)."""
    marcaciones = [ENCABEZADOS_MARCACIONES,
                   ["801", "CON HORARIO", "7", "LOGISTICA", "19", "01-12-2026", "08:20", "Entrada", "", ""],
                   ["802", "SIN HORARIO", "7", "LOGISTICA", "19", "01-12-2026", "08:20", "Entrada", "", ""]]
    horarios = [["Id del Empleado", "Nombres", "Departamento", "Tipo de Horario", "Hora de Inicio", "Hora de Fin",
                 "Fecha Inicio", "Fecha Fin"],
                ["801", "CON HORARIO", "LOGISTICA", "Fijo", "08:30", "17:30", "01-11-2026", ""]]
    with app.app_context():
        db = get_db()
        assert subir(db, excel_en_bytes(marcaciones), "marcaciones.xlsx")["ok"]
        assert subir(db, excel_en_bytes(horarios), "horarios.xlsx", horarios_servicio)["ok"]
        detalle, _ = asistencia_servicio.parte_diario(db, "2026-12-01")
        atraso = {fila["id_colaborador"]: fila["atraso"] for fila in detalle}
        assert not atraso["801"]       # entró 08:20 con horario 08:30: a tiempo
        assert atraso["802"] == 20     # entró 08:20 con la hora general 08:00: 20 minutos tarde


# ---------------------------------------------------------------------------
# SCRUM-40 · Reportes en PDF
# ---------------------------------------------------------------------------

def test_scrum40_pdf_en_parte_diario_personal_y_nomina(cliente, app):
    with app.app_context():
        subir(get_db(), "marcaciones_demo_hoja_unica.xlsx")
    ingresar(cliente)
    for url in ("/informes/parte-diario/exportar", "/personal/exportar"):
        respuesta = cliente.get(url + "?formato=pdf")
        assert respuesta.status_code == 200 and respuesta.mimetype == "application/pdf"
        assert respuesta.data.startswith(b"%PDF")
    cliente.get("/logout")
    ingresar(cliente, "contabilidad", "conta123")
    respuesta = cliente.get("/nomina/exportar?formato=pdf")
    assert respuesta.status_code == 200 and respuesta.data.startswith(b"%PDF")
    with app.app_context():
        eventos = get_db().execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'EXPORTACION_PDF'").fetchone()[0]
        assert eventos == 3


def test_scrum40_sin_formato_sigue_descargando_excel(cliente, app):
    ingresar(cliente)
    respuesta = cliente.get("/personal/exportar")
    assert respuesta.mimetype.endswith("spreadsheetml.sheet")


def test_scrum40_los_botones_de_pdf_aparecen_en_las_tres_pantallas(cliente):
    ingresar(cliente)
    for url in ("/informes/parte-diario", "/personal/"):
        assert "Exportar a PDF" in cliente.get(url, follow_redirects=True).get_data(as_text=True)
    cliente.get("/logout")
    ingresar(cliente, "contabilidad", "conta123")
    assert "Exportar a PDF" in cliente.get("/nomina/", follow_redirects=True).get_data(as_text=True)


def test_scrum40_el_jefe_solo_exporta_su_departamento(cliente, app, monkeypatch):
    """Aunque cambie el departamento en la URL, el PDF solo trae colaboradores de su área."""
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        id_depto_jefe = db.execute("SELECT id_departamento FROM usuarios WHERE nombre_usuario = 'jefe'").fetchone()[0]
        otro = db.execute("SELECT id_departamento FROM departamentos WHERE id_departamento != ? LIMIT 1",
                          (id_depto_jefe,)).fetchone()[0]
        nombre_depto_jefe = db.execute("SELECT nombre FROM departamentos WHERE id_departamento = ?",
                                       (id_depto_jefe,)).fetchone()[0]
    capturado = {}
    original = pdf_servicio.generar_pdf

    def espiar(titulo, subtitulo, generado, encabezados, filas):
        capturado["filas"] = filas
        return original(titulo, subtitulo, generado, encabezados, filas)

    monkeypatch.setattr(pdf_servicio, "generar_pdf", espiar)
    ingresar(cliente, "jefe", "jefe123")
    assert cliente.get(f"/personal/exportar?formato=pdf&departamento={otro}").status_code == 200
    assert capturado["filas"] and all(fila[2] == nombre_depto_jefe for fila in capturado["filas"])


def test_scrum40_si_el_pdf_falla_vuelve_a_la_pantalla_con_sus_filtros(cliente, monkeypatch):
    def fallar(*_):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(pdf_servicio, "generar_pdf", fallar)
    ingresar(cliente)
    respuesta = cliente.get("/informes/parte-diario/exportar?formato=pdf&fecha=2026-10-21")
    assert respuesta.status_code == 302
    assert "/informes/parte-diario" in respuesta.headers["Location"] and "fecha=2026-10-21" in respuesta.headers["Location"]
    assert "formato" not in respuesta.headers["Location"]


def test_scrum40_pdf_de_varias_paginas():
    filas = [(f"{i:04d}", f"Colaborador {i}", "Logística", "Listo") for i in range(300)]
    pdf = pdf_servicio.generar_pdf("Prueba", "Filtros: ninguno", "Generado por pytest",
                                  ["Código", "Nombre", "Departamento", "Estado"], filas).getvalue()
    paginas = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    assert pdf.startswith(b"%PDF") and paginas > 1


# ---------------------------------------------------------------------------
# SCRUM-42 · Correcciones de marcación
# ---------------------------------------------------------------------------

def test_scrum42_modificar_conserva_la_marcacion_original(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        original = primera_marcacion(db)
        registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "MODIFICAR", "id_marcacion": str(original["id_registro"]), "fecha": original["fecha"],
            "hora": "00:01", "tipo": "Entrada", "motivo": "El reloj tenía la hora mal"})
        guardada = db.execute("SELECT hora_marcacion FROM registros_asistencia WHERE id_registro = ?",
                              (original["id_registro"],)).fetchone()[0]
        vigente = db.execute("SELECT hora_marcacion, corregida FROM marcaciones_vigentes WHERE id_registro = ?",
                             (original["id_registro"],)).fetchone()
        assert guardada == original["hora_marcacion"]            # la original no se toca
        assert tuple(vigente) == ("00:01", 1)                     # las consultas ven la corrección


def test_scrum42_anular_quita_la_marcacion_de_las_consultas(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        original = primera_marcacion(db)
        total = asistencia_modelo.contar(db)
        registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "ANULAR", "id_marcacion": str(original["id_registro"]), "motivo": "Marcación de prueba"})
        assert asistencia_modelo.contar(db) == total - 1
        assert db.execute("SELECT 1 FROM registros_asistencia WHERE id_registro = ?", (original["id_registro"],)).fetchone()


def test_scrum42_agregar_y_luego_modificar_la_marcacion_agregada(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        persona = primera_marcacion(db)["id_colaborador"]
        id_agregada = registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "AGREGAR", "id_colaborador": persona, "fecha": "2026-12-01", "hora": "18:00",
            "tipo": "Salida", "motivo": "Olvidó marcar la salida"})
        assert db.execute("SELECT 1 FROM marcaciones_vigentes WHERE id_registro = ?", (-id_agregada,)).fetchone()
        registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "MODIFICAR", "id_marcacion": str(-id_agregada), "fecha": "2026-12-01", "hora": "18:30",
            "tipo": "Salida", "motivo": "La hora correcta era 18:30"})
        horas = [f[0] for f in db.execute("SELECT hora_marcacion FROM marcaciones_vigentes "
                                          "WHERE id_colaborador = ? AND fecha = '2026-12-01'", (persona,))]
        assert horas == ["18:30"]
        assert db.execute("SELECT COUNT(*) FROM correcciones_marcacion").fetchone()[0] == 2


@pytest.mark.parametrize("datos, mensaje", [
    ({"accion": "ANULAR", "motivo": ""}, "motivo"),
    ({"accion": "ANULAR", "motivo": "x" * 501}, "500"),
    ({"accion": "BORRAR", "motivo": "x"}, "agregar, modificar o anular"),
    ({"accion": "ANULAR", "id_marcacion": "abc", "motivo": "x"}, "No se encontró"),
    ({"accion": "AGREGAR", "id_colaborador": "NO-EXISTE", "fecha": "2026-12-01", "hora": "08:00",
      "tipo": "Entrada", "motivo": "x"}, "No existe"),
    ({"accion": "AGREGAR", "id_colaborador": "11", "fecha": "2026-13-45", "hora": "08:00",
      "tipo": "Entrada", "motivo": "x"}, "fecha"),
    ({"accion": "AGREGAR", "id_colaborador": "11", "fecha": "2026-12-01", "hora": "08:00",
      "tipo": "Almuerzo", "motivo": "x"}, "Entrada o Salida"),
])
def test_scrum42_datos_no_validos_muestran_un_mensaje_claro(app, datos, mensaje):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        with pytest.raises(CorreccionNoValida, match=mensaje):
            registrar_correccion(db, id_de_usuario(db), None, datos)
        assert db.execute("SELECT COUNT(*) FROM correcciones_marcacion").fetchone()[0] == 0


def test_scrum42_no_permite_dos_marcaciones_a_la_misma_hora(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        existente = primera_marcacion(db)
        with pytest.raises(CorreccionNoValida, match="misma hora|a esa hora"):
            registrar_correccion(db, id_de_usuario(db), None, {
                "accion": "AGREGAR", "id_colaborador": existente["id_colaborador"], "fecha": existente["fecha"],
                "hora": existente["hora_marcacion"], "tipo": "Salida", "motivo": "x"})


def test_scrum42_fuera_del_departamento_permitido(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        marcacion = primera_marcacion(db)
        otro_departamento = -1
        with pytest.raises(FueraDeAlcance):
            registrar_correccion(db, id_de_usuario(db), otro_departamento, {
                "accion": "ANULAR", "id_marcacion": str(marcacion["id_registro"]), "motivo": "x"})


def test_scrum42_volver_a_importar_no_revive_una_marcacion_anulada(app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        marcacion = primera_marcacion(db)
        registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "ANULAR", "id_marcacion": str(marcacion["id_registro"]), "motivo": "Duplicada en el reloj"})
        total = asistencia_modelo.contar(db)
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        assert asistencia_modelo.contar(db) == total


def test_scrum42_la_correccion_cambia_el_parte_diario(app):
    """Agregar la entrada de alguien que no marcó lo saca de «Sin marcación» en el parte diario."""
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        fecha = asistencia_modelo.ultima_fecha(db)
        detalle, _ = asistencia_servicio.parte_diario(db, fecha)
        ausente = next((f for f in detalle if f["estado"] == "Sin marcación"), None)
        if ausente is None:
            pytest.skip("Los datos de ejemplo no tienen ausentes en la última fecha")
        registrar_correccion(db, id_de_usuario(db), None, {
            "accion": "AGREGAR", "id_colaborador": ausente["id_colaborador"], "fecha": fecha, "hora": "07:55",
            "tipo": "Entrada", "motivo": "El reloj no registró su huella"})
        detalle, _ = asistencia_servicio.parte_diario(db, fecha)
        nuevo = next(f for f in detalle if f["id_colaborador"] == ausente["id_colaborador"])
        assert nuevo["estado"] != "Sin marcación" and nuevo["primera_entrada"] == "07:55"


def test_scrum42_flujo_web_con_permiso_csrf_y_trazabilidad(cliente, app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        marcacion = primera_marcacion(db)
    ingresar(cliente)  # Asistente de RR.HH.: tiene «corregir_marcaciones» por defecto
    token = token_csrf_de_la_pagina(cliente)
    assert token
    volver = f"/marcaciones/?q={marcacion['id_colaborador']}&desde={marcacion['fecha']}&hasta={marcacion['fecha']}"
    respuesta = cliente.post("/marcaciones/corregir", data={
        "csrf_token": token, "accion": "MODIFICAR", "id_marcacion": marcacion["id_registro"],
        "fecha": marcacion["fecha"], "hora": "06:59", "tipo": marcacion["tipo_marcacion"],
        "motivo": "Hora mal registrada", "volver": volver})
    assert respuesta.status_code == 302 and respuesta.headers["Location"].endswith(volver)  # conserva los filtros
    html = cliente.get(volver).get_data(as_text=True)
    assert "06:59" in html and "Corregida" in html and "Correcciones registradas" in html
    with app.app_context():
        detalle = get_db().execute("SELECT detalle FROM eventos_auditoria WHERE accion = 'CORRECCION_MARCACION'").fetchone()[0]
        assert "Antes:" in detalle and "Después:" in detalle and "Hora mal registrada" in detalle


def test_scrum42_la_ruta_exige_permiso_y_token(cliente, app):
    ingresar(cliente, "contabilidad", "conta123")  # sin «corregir_marcaciones»
    assert cliente.post("/marcaciones/corregir", data={"accion": "AGREGAR"}).status_code == 302
    cliente.get("/logout")
    ingresar(cliente)
    assert cliente.post("/marcaciones/corregir", data={"accion": "AGREGAR", "csrf_token": "falso"}).status_code == 400


def test_scrum42_el_jefe_con_permiso_no_corrige_otra_area(cliente, app):
    with app.app_context():
        db = get_db()
        subir(db, "marcaciones_demo_hoja_unica.xlsx")
        jefe = db.execute("SELECT id_rol, id_departamento FROM usuarios WHERE nombre_usuario = 'jefe'").fetchone()
        db.execute("INSERT OR IGNORE INTO rol_permiso (id_rol, codigo) VALUES (?, 'corregir_marcaciones')", (jefe[0],))
        db.commit()
        de_otra_area = db.execute(
            "SELECT r.id_registro FROM registros_asistencia r JOIN colaboradores c ON c.id_colaborador = r.id_colaborador "
            "WHERE c.id_departamento != ? LIMIT 1", (jefe[1],)).fetchone()[0]
    ingresar(cliente, "jefe", "jefe123")
    token = token_csrf_de_la_pagina(cliente)
    respuesta = cliente.post("/marcaciones/corregir", data={
        "csrf_token": token, "accion": "ANULAR", "id_marcacion": de_otra_area, "motivo": "x"})
    assert respuesta.status_code == 403


def test_scrum42_no_redirige_a_otro_sitio(cliente, app):
    ingresar(cliente)
    token = token_csrf_de_la_pagina(cliente)
    respuesta = cliente.post("/marcaciones/corregir", data={
        "csrf_token": token, "accion": "ANULAR", "id_marcacion": "abc", "motivo": "x",
        "volver": "https://sitio-externo.com/marcaciones/"})
    assert respuesta.headers["Location"].endswith("/marcaciones/")
    assert "sitio-externo" not in respuesta.headers["Location"]


def test_scrum42_migracion_de_una_base_anterior(tmp_path):
    """Una base del Sprint 3 recibe la tabla, la vista y el permiso para el Asistente de RR.HH. una sola vez."""
    from app.configuracion import Config

    class ConfigPrueba(Config):
        TESTING = True
        DATABASE = str(tmp_path / "anterior.db")
        SECRET_KEY = "prueba"
        CARPETA_TEMPORAL = str(tmp_path / "tmp")

    create_app(ConfigPrueba)
    conexion = sqlite3.connect(ConfigPrueba.DATABASE)
    conexion.executescript("DROP VIEW marcaciones_vigentes; DROP TABLE correcciones_marcacion; "
                           "DELETE FROM rol_permiso WHERE codigo = 'corregir_marcaciones'; "
                           "DELETE FROM parametros WHERE clave = '_permisos_sprint4';")
    conexion.commit()

    create_app(ConfigPrueba)  # arranque con la versión del Sprint 4
    objetos = {f[0] for f in conexion.execute("SELECT name FROM sqlite_master")}
    assert {"correcciones_marcacion", "marcaciones_vigentes"} <= objetos
    roles = [f[0] for f in conexion.execute("SELECT id_rol FROM rol_permiso WHERE codigo = 'corregir_marcaciones'")]
    assert roles == [1]

    conexion.execute("DELETE FROM rol_permiso WHERE codigo = 'corregir_marcaciones'")  # el administrador lo quita
    conexion.commit()
    create_app(ConfigPrueba)
    assert not conexion.execute("SELECT 1 FROM rol_permiso WHERE codigo = 'corregir_marcaciones'").fetchone()
    conexion.close()
