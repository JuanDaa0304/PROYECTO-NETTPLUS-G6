"""Pruebas unitarias (RNF-18). Ejecutar con:  python -m pytest"""
import os
from datetime import date

from conftest import EJEMPLOS, ingresar
from app.services.periodo import periodo_de


def subir(cliente, nombre):
    with open(os.path.join(EJEMPLOS, nombre), "rb") as f:
        r = cliente.post("/cargas/nueva", data={"archivo": (f, nombre)},
                         content_type="multipart/form-data")
        return cliente.post(r.headers["Location"] + "/confirmar", follow_redirects=True) if "/vista-previa/" in r.headers.get("Location", "") else cliente.get(r.headers["Location"], follow_redirects=True)


def test_periodo_de_corte_21_al_20():
    assert periodo_de(date(2026, 11, 23)) == (date(2026, 11, 21), date(2026, 12, 20))
    assert periodo_de(date(2026, 11, 20)) == (date(2026, 10, 21), date(2026, 11, 20))
    assert periodo_de(date(2026, 1, 5)) == (date(2025, 12, 21), date(2026, 1, 20))


def test_login_correcto_e_incorrecto(cliente):
    assert "Usuario o contraseña incorrectos" in ingresar(cliente, "admin", "mala").get_data(as_text=True)
    assert "Hola" in ingresar(cliente).get_data(as_text=True)


def test_pagina_protegida_sin_sesion(cliente):
    respuesta = cliente.get("/marcaciones/")
    assert respuesta.status_code == 302 and "/login" in respuesta.headers["Location"]


def test_menu_segun_rol(cliente):
    html = ingresar(cliente, "contabilidad", "conta123").get_data(as_text=True)
    assert "Cierre de periodo" in html and "Carga de marcaciones" not in html
    assert cliente.get("/cargas/nueva", follow_redirects=True).get_data(as_text=True).count("no tiene permiso") == 1


def test_carga_detecta_duplicados_e_incompletos(cliente):
    ingresar(cliente)
    html = subir(cliente, "marcaciones_demo_hoja_unica.xlsx").get_data(as_text=True)
    assert "Duplicado" in html and "Incompleto" in html and "Con observaciones" in html
    # volver a subir el mismo archivo: todo duplicado, no se guarda nada nuevo
    html = subir(cliente, "marcaciones_demo_hoja_unica.xlsx").get_data(as_text=True)
    assert "Fallida" in html


def test_formato_una_hoja_por_colaborador(cliente):
    ingresar(cliente)
    html = subir(cliente, "marcaciones_demo_por_colaborador.xlsx").get_data(as_text=True)
    assert "una hoja por colaborador" in html


def test_archivo_no_excel(cliente):
    ingresar(cliente)
    from io import BytesIO
    html = cliente.post("/cargas/nueva", data={"archivo": (BytesIO(b"hola"), "datos.txt")},
                        content_type="multipart/form-data", follow_redirects=True).get_data(as_text=True)
    assert "Formato no compatible" in html


def test_consultas_y_parte_diario(cliente):
    ingresar(cliente)
    subir(cliente, "Reporte de Marcaciones_ejemplo_NetPlus.xlsx")
    assert "Prueba 1" in cliente.get("/personal/").get_data(as_text=True)
    assert "Prueba 1" in cliente.get("/marcaciones/?q=4").get_data(as_text=True)
    html = cliente.get("/informes/parte-diario?fecha=2026-10-17").get_data(as_text=True)
    assert "Atraso" in html  # entró 08:24


def test_carga_rechazada_queda_registrada(cliente):
    """RF-01-8 / RN-03: una carga con formato no válido también queda registrada como FALLIDA."""
    ingresar(cliente)
    from io import BytesIO
    html = cliente.post("/cargas/nueva", data={"archivo": (BytesIO(b"hola"), "datos.txt")},
                        content_type="multipart/form-data", follow_redirects=True).get_data(as_text=True)
    assert "Fallida" in html and "Formato" in html
    assert "datos.txt" in cliente.get("/cargas/").get_data(as_text=True)


def test_jefe_solo_ve_su_departamento(cliente):
    """RF-02-3: el Jefe de área (demo: Logística, código 7) solo ve a su departamento."""
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    cliente.get("/logout")
    ingresar(cliente, "jefe", "jefe123")
    personal = cliente.get("/personal/").get_data(as_text=True)
    assert "Lucia Armijos" in personal and "Valeria Leon" not in personal
    # aunque pida otro departamento por la URL, sigue viendo solo el suyo
    assert "Valeria Leon" not in cliente.get("/personal/?departamento=5").get_data(as_text=True)
    assert "Valeria Leon" not in cliente.get("/marcaciones/?q=31").get_data(as_text=True)
    assert "Valeria Leon" not in cliente.get("/informes/parte-diario?fecha=2026-11-20").get_data(as_text=True)


# ---------------------------------------------------------------------------
# Sprint 3
# ---------------------------------------------------------------------------

def subir_tipo(cliente, nombre, tipo):
    with open(os.path.join(EJEMPLOS, nombre), "rb") as f:
        r = cliente.post("/cargas/nueva", data={"archivo": (f, nombre), "tipo": tipo},
                         content_type="multipart/form-data")
        return cliente.post(r.headers["Location"] + "/confirmar", follow_redirects=True) if "/vista-previa/" in r.headers.get("Location", "") else cliente.get(r.headers["Location"], follow_redirects=True)


def test_login_tiene_boton_para_ver_la_clave(cliente):
    html = cliente.get("/login").get_data(as_text=True)
    assert 'id="ver-clave"' in html and "Mostrar contraseña" in html and "nettplus.js" in html


def test_menu_con_plan_de_sprints(cliente):
    """Indicadores y Trazabilidad ya están programados; solo el Cierre de periodo sigue planificado (Sprint 5)."""
    html = ingresar(cliente, "desarrollo", "desarrollo123").get_data(as_text=True)
    assert '<span class="pendiente">Sprint 5</span>' in html and '<span class="pendiente">Sprint 4</span>' not in html
    assert '<span class="pendiente">Sprint 3</span>' not in html
    assert "Planificado para el Sprint 5" in cliente.get("/modulo/cierre").get_data(as_text=True)


def test_importar_horarios_y_atraso_segun_turno(cliente, app):
    """RF-01-10: se importan horarios; el parte diario mide el atraso con el horario vigente (RN-10)."""
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    html = subir_tipo(cliente, "horarios_demo.xlsx", "HORARIOS").get_data(as_text=True)
    assert "horarios y turnos" in html and "Con observaciones" in html
    assert "Duplicado" in html and "Incompleto" in html and "Inconsistente" in html
    with app.app_context():
        from app.db import get_db
        from app.services import asistencia_service
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM horarios").fetchone()[0] == 13
        # Soporte técnico entra a las 08:30: una entrada a las 08:20 ya no es atraso
        fila = db.execute("SELECT r.fecha, MIN(r.hora_marcacion) AS h FROM registros_asistencia r JOIN colaboradores c "
                          "ON c.id_colaborador = r.id_colaborador WHERE c.id_departamento = 3 AND r.tipo_marcacion = 'Entrada' "
                          "GROUP BY r.id_colaborador, r.fecha HAVING h > '08:06' AND h <= '08:35' LIMIT 1").fetchone()
        detalle, _ = asistencia_service.parte_diario(db, fila["fecha"], 3)
        persona = [d for d in detalle if d["primera_entrada"] == fila["h"]][0]
        assert persona["estado"] == "A tiempo" and "08:30" in persona["horario"]
        # turno temporal de Mario Jaramillo (09:00) del 16 al 20/11 prevalece sobre el fijo
        detalle, _ = asistencia_service.parte_diario(db, "2026-11-17", 7)
        assert [d for d in detalle if d["id_colaborador"] == "12"][0]["horario"].startswith("09:00")


def test_importar_solicitudes_justifica_y_actualiza_estado(cliente):
    """RF-01-9: ausencia aprobada = día justificado; una pendiente que luego se aprueba se actualiza."""
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    html = subir_tipo(cliente, "solicitudes_demo.xlsx", "SOLICITUDES").get_data(as_text=True)
    assert "permisos y horas extras" in html and "no reconocido" in html and "Con observaciones" in html
    parte = cliente.get("/informes/parte-diario?fecha=2026-10-21").get_data(as_text=True)
    assert "Justificado" in parte and "Vacaciones (aprobado)" in parte
    parte = cliente.get("/informes/parte-diario?fecha=2026-10-27").get_data(as_text=True)
    assert "Ausencia (pendiente)" in parte
    html = subir_tipo(cliente, "solicitudes_demo_actualizacion.xlsx", "SOLICITUDES").get_data(as_text=True)
    assert "Exitosa" in html
    assert "Ausencia (aprobado)" in cliente.get("/informes/parte-diario?fecha=2026-10-27").get_data(as_text=True)
    lista = cliente.get("/novedades/?tipo=HORAS+EXTRAS&estado=APROBADO").get_data(as_text=True)
    assert "Ricardo Guaman" in lista and "Valeria Leon" not in lista


def test_archivo_equivocado_en_pestana_de_solicitudes(cliente):
    ingresar(cliente)
    html = subir_tipo(cliente, "marcaciones_demo_hoja_unica.xlsx", "SOLICITUDES").get_data(as_text=True)
    assert "Fallida" in html and "No se reconoce el reporte de solicitudes" in html


def test_exportar_a_excel(cliente, app):
    """RF-04-6 / SCRUM-23: exporta con los mismos filtros y deja auditoría."""
    from io import BytesIO
    from openpyxl import load_workbook
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    r = cliente.get("/marcaciones/exportar?desde=2026-11-02&hasta=2026-11-06&departamento=7")
    assert r.status_code == 200 and "spreadsheetml" in r.mimetype
    ws = load_workbook(BytesIO(r.data)).active
    filas = [f for f in ws.iter_rows(min_row=6, values_only=True) if f[0] and f[3]]
    assert filas and all(f[5] == "Logistica" for f in filas)
    assert all("11/2026" in f[0] for f in filas)
    for url in ("/informes/parte-diario/exportar?fecha=2026-11-20", "/personal/exportar", "/novedades/exportar"):
        assert cliente.get(url).status_code == 200
    with app.app_context():
        from app.db import get_db
        assert get_db().execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion = 'EXPORTACION'").fetchone()[0] == 4


def test_jefe_exporta_solo_su_departamento(cliente):
    from io import BytesIO
    from openpyxl import load_workbook
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    cliente.get("/logout")
    ingresar(cliente, "jefe", "jefe123")
    ws = load_workbook(BytesIO(cliente.get("/personal/exportar?departamento=5").data)).active
    nombres = [f[1] for f in ws.iter_rows(min_row=6, values_only=True) if f[1]]
    assert "Lucia Armijos" in nombres and "Valeria Leon" not in nombres
