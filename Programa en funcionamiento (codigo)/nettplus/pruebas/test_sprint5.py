"""Pruebas de lo pedido por NetPlus en la reunión de diciembre y del Sprint 5: turnos a mano, tolerancia,
almuerzo, horas extras, solicitudes, tablero del área, cierre de periodo y respaldos."""
import os
import sqlite3
from datetime import date

import pytest

from conftest import ingresar
from app import create_app
from app.configuracion import Config
from app.modelos import colaborador_modelo
from app.modelos.base_datos import get_db
from app.servicios import alertas_servicio, cierre_servicio, horarios_servicio, salidas_servicio, solicitudes_servicio, turnos_servicio
from app.servicios import estadisticas_servicio as est
from app.servicios.correccion_servicio import registrar_correccion as corregir

NORMAL = [("08:00", "Entrada"), ("12:00", "Salida"), ("15:00", "Entrada"), ("19:00", "Salida")]
RRHH = 1


def persona(db, codigo="1", nombre="Ana Ruiz", depto=7):
    db.execute("INSERT OR IGNORE INTO departamentos VALUES (?, ?)", (depto, f"Depto {depto}"))
    db.execute("INSERT INTO colaboradores (id_colaborador, nombres, id_departamento) VALUES (?, ?, ?)", (codigo, nombre, depto))
    db.commit()


def marcar(db, fecha, marcas, codigo="1"):
    if not db.execute("SELECT 1 FROM importaciones").fetchone():
        db.execute("INSERT INTO importaciones (nombre_archivo, resultado) VALUES ('prueba', 'EXITOSA')")
    db.executemany("INSERT INTO registros_asistencia (id_colaborador, fecha, hora_marcacion, tipo_marcacion, id_importacion) "
                   "VALUES (?, ?, ?, ?, 1)", [(codigo, fecha, h, t) for h, t in marcas])
    db.commit()


def entrando(hora):
    return [(hora, "Entrada")] + NORMAL[1:]


def dia(db, fecha, codigo="1"):
    return est.evaluar(db, fecha, fecha, id_colaborador=codigo)["colaboradores"][0]["dias"][fecha]


def turno(db, nombre):
    return db.execute("SELECT id_turno FROM turnos WHERE nombre = ?", (nombre,)).fetchone()[0]


@pytest.fixture
def db(app):
    with app.app_context():
        base = get_db()
        persona(base)
        yield base


# ---------- cálculo ----------

def test_horas_trabajadas_no_cuentan_el_almuerzo(db):
    marcar(db, "2026-10-13", NORMAL)
    assert dia(db, "2026-10-13")["horas"] == 8.0


def test_tolerancia_se_perdona_tres_dias_y_el_cuarto_es_atraso(db):
    for f in ("2026-10-26", "2026-10-27", "2026-10-28", "2026-10-29"):
        marcar(db, f, entrando("08:04"))
    ev = est.evaluar(db, "2026-10-21", "2026-11-20")["colaboradores"][0]
    assert [ev["dias"][f]["estado"] for f in ("2026-10-26", "2026-10-28", "2026-10-29")] == ["a_tiempo", "a_tiempo", "atraso"]
    assert ev["totales"]["tolerados"] == 3 and ev["totales"]["atrasos"] == 1 and ev["totales"]["min_atraso"] == 4
    # consultar solo ese día da lo mismo que consultar todo el corte
    assert dia(db, "2026-10-29")["estado"] == "atraso" and dia(db, "2026-10-28")["estado"] == "a_tiempo"


def test_tolerancia_vuelve_a_cero_en_otro_corte_y_se_puede_contar_por_semana(db, app):
    for f in ("2026-10-15", "2026-10-16", "2026-10-19", "2026-10-21"):   # el corte cambia el 21
        marcar(db, f, entrando("08:03"))
    assert dia(db, "2026-10-21")["estado"] == "a_tiempo"
    for f in ("2026-10-22", "2026-10-23", "2026-10-26"):
        marcar(db, f, entrando("08:03"))
    assert dia(db, "2026-10-26")["estado"] == "atraso"
    db.execute("UPDATE parametros SET valor = 'semana' WHERE clave = 'tolerancia_periodo'")
    db.commit()
    with app.app_context():
        assert dia(get_db(), "2026-10-26")["estado"] == "a_tiempo"   # lunes: semana nueva


def test_regreso_tarde_del_almuerzo_se_muestra_y_avisa(db):
    for f in ("2026-10-26", "2026-10-27", "2026-10-28"):
        marcar(db, f, NORMAL[:2] + [("15:40", "Entrada"), ("19:00", "Salida")])
    d = dia(db, "2026-10-26")
    assert d["estado"] == "a_tiempo" and d["regreso_tarde"] == 40
    assert any(a["tipo"] == "almuerzo" for a in alertas_servicio.calcular(db)["alertas"])


def test_la_alerta_desaparece_al_corregir_la_marca_olvidada(db):
    for f in ("2026-10-26", "2026-10-27"):
        marcar(db, f, NORMAL[:3])
    assert any(a["tipo"] == "incompletas" for a in alertas_servicio.calcular(db)["alertas"])
    for f in ("2026-10-26", "2026-10-27"):
        corregir(db, RRHH, None, {"accion": "AGREGAR", "id_colaborador": "1", "fecha": f, "hora": "19:00", "tipo": "Salida", "motivo": "Olvidó marcar"})
    assert not any(a["tipo"] == "incompletas" for a in alertas_servicio.calcular(db)["alertas"])


# ---------- turnos ----------

def test_sabado_sin_turno_no_es_falta_y_con_turno_mide_el_atraso(db):
    persona(db, "2", "Luis Paz")
    marcar(db, "2026-10-17", [("08:24", "Entrada"), ("13:00", "Salida")])
    assert dia(db, "2026-10-17")["estado"] == "extra" and dia(db, "2026-10-17")["extra"]["horas"] == 4.6
    assert dia(db, "2026-10-17", "2")["estado"] == "no_laborable"
    turnos_servicio.asignar(db, RRHH, None, turno(db, "Sábado"), ["1", "2"], "2026-10-17", "2026-10-17")
    d = dia(db, "2026-10-17")
    assert d["estado"] == "atraso" and d["atraso"] == 24 and d["extra"] is None
    assert dia(db, "2026-10-17", "2")["estado"] == "falta"


def test_turno_de_noche_se_suma_a_la_jornada(db):
    turnos_servicio.asignar(db, RRHH, None, turno(db, "Noche (lunes a viernes)"), ["1"], "2026-10-26", "2026-10-30")
    marcar(db, "2026-10-26", NORMAL[:3] + [("17:30", "Salida"), ("18:20", "Entrada"), ("23:00", "Salida")])
    d = dia(db, "2026-10-26")
    assert d["atraso_turno"] == 20 and d["estado"] == "atraso" and d["extra"] is None and d["regreso_tarde"] == 0
    marcar(db, "2026-10-27", NORMAL)
    assert dia(db, "2026-10-27")["turnos_faltados"] == 0   # se quedó hasta las 19:00, ya dentro del turno
    marcar(db, "2026-10-28", NORMAL[:3] + [("17:45", "Salida")])
    assert dia(db, "2026-10-28")["turnos_faltados"] == 1
    marcar(db, "2026-10-29", [("18:00", "Entrada"), ("23:00", "Salida")])
    assert dia(db, "2026-10-29")["estado"] == "falta"      # faltó a su jornada normal
    marcar(db, "2026-11-04", [("08:00", "Entrada"), ("19:00", "Salida")])
    assert dia(db, "2026-11-04")["horario"].endswith("General")   # terminó el turno


def test_turno_que_reemplaza_define_los_dias_de_trabajo(db):
    turnos_servicio.guardar_turno(db, RRHH, {"nombre": "Martes a sábado", "hora_inicio": "10:00", "hora_fin": "18:00", "adicional": "0"}, list("23456"))
    turnos_servicio.asignar(db, RRHH, None, turno(db, "Martes a sábado"), ["1"], "2026-10-26", None)
    persona(db, "2", "Luis Paz")
    marcar(db, "2026-10-26", NORMAL, "2")
    marcar(db, "2026-10-27", [("10:00", "Entrada"), ("18:00", "Salida")])
    assert dia(db, "2026-10-26")["estado"] == "no_laborable"   # el lunes descansa
    assert dia(db, "2026-10-27")["estado"] == "a_tiempo"


def test_editar_un_turno_no_cambia_lo_ya_asignado(db):
    t = turno(db, "Sábado")
    turnos_servicio.asignar(db, RRHH, None, t, ["1"], "2026-10-17", None)
    turnos_servicio.guardar_turno(db, RRHH, {"nombre": "Sábado", "hora_inicio": "09:00", "hora_fin": "14:00", "adicional": "1"}, ["6"], t)
    marcar(db, "2026-10-17", [("08:24", "Entrada"), ("13:00", "Salida")])
    assert dia(db, "2026-10-17")["atraso"] == 24


def test_turnos_invalidos_y_repetidos(db):
    base = {"nombre": "X", "hora_inicio": "22:00", "hora_fin": "06:00"}
    with pytest.raises(ValueError):
        turnos_servicio.guardar_turno(db, RRHH, base, ["1"])
    with pytest.raises(ValueError):
        turnos_servicio.guardar_turno(db, RRHH, {**base, "hora_fin": "23:00"}, [])
    t = turno(db, "Sábado")
    turnos_servicio.asignar(db, RRHH, None, t, ["1"], "2026-10-17", None)
    _, nombres, repetidos = turnos_servicio.asignar(db, RRHH, None, t, ["1"], "2026-10-24", None)
    assert not nombres and repetidos == ["Ana Ruiz"]


# ---------- horas extras y solicitudes ----------

def test_horas_extras_detectadas_solo_cuentan_si_se_aprueban(db):
    marcar(db, "2026-10-26", NORMAL[:3] + [("21:00", "Salida")])
    marcar(db, "2026-10-27", NORMAL[:3] + [("19:20", "Salida")])   # menos del mínimo de 30 minutos
    filas = solicitudes_servicio.extras_detectadas(db, "2026-10-21", "2026-11-20")
    assert [(f["fecha"], f["inicio"], f["fin"], f["horas"]) for f in filas] == [("2026-10-26", "19:00", "21:00", 2.0)]
    totales = lambda: est.evaluar(db, "2026-10-21", "2026-11-20")["colaboradores"][0]["totales"]
    assert totales()["horas_extras"] == 0 and totales()["extras_por_decidir"] == 2.0
    solicitudes_servicio.decidir_extra(db, RRHH, None, "1", "2026-10-26", "APROBADO", "Mantenimiento")
    assert totales()["horas_extras"] == 2.0 and totales()["extras_por_decidir"] == 0
    with pytest.raises(ValueError):
        solicitudes_servicio.decidir_extra(db, RRHH, None, "1", "2026-10-26", "APROBADO", "")


def test_permiso_registrado_a_mano_se_aprueba_y_justifica(db):
    persona(db, "2", "Luis Paz")
    marcar(db, "2026-10-26", NORMAL, "2")
    datos = {"id_colaborador": "1", "tipo": "VACACIONES", "desde": "2026-10-26", "hasta": "2026-10-28", "motivo": "Vacaciones", "aprobada": "1"}
    _, estado = solicitudes_servicio.registrar(db, RRHH, None, datos, puede_aprobar=False)
    assert estado == "PENDIENTE" and dia(db, "2026-10-26")["estado"] == "falta"
    with pytest.raises(ValueError):
        solicitudes_servicio.registrar(db, RRHH, None, {**datos, "desde": "2026-10-27"}, True)
    n = db.execute("SELECT id_novedad FROM novedades").fetchone()[0]
    assert solicitudes_servicio.revisar(db, RRHH, None, [n]) == 0   # pendiente: no se puede marcar revisada
    solicitudes_servicio.decidir(db, RRHH, None, n, "APROBADO")
    assert dia(db, "2026-10-26")["estado"] == "justificado"
    assert solicitudes_servicio.revisar(db, RRHH, None, [n]) == 1


# ---------- cierre ----------

def test_cierre_bloquea_cambios_y_conserva_la_nomina(db):
    from datetime import date
    ini, fin = date(2026, 9, 21), date(2026, 10, 20)
    marcar(db, "2026-10-13", entrando("08:30"))
    with pytest.raises(ValueError):
        cierre_servicio.cerrar(db, ini, fin, RRHH, "")   # faltan días por cargar: exige explicar
    cierre_servicio.cerrar(db, ini, fin, RRHH, "Corte de prueba")
    correccion = {"accion": "AGREGAR", "id_colaborador": "1", "fecha": "2026-10-14", "hora": "08:00", "tipo": "Entrada", "motivo": "x"}
    with pytest.raises(ValueError):
        corregir(db, RRHH, None, correccion)
    with pytest.raises(ValueError):
        turnos_servicio.asignar(db, RRHH, None, turno(db, "Sábado"), ["1"], "2026-10-17", None)
    with pytest.raises(ValueError):
        solicitudes_servicio.registrar(db, RRHH, None, {"id_colaborador": "1", "tipo": "PERMISO", "desde": "2026-10-14", "motivo": "x"}, True)
    db.execute("INSERT INTO feriados VALUES ('2026-10-13', 'Cambio posterior')")
    db.commit()
    datos, cierre = cierre_servicio.evaluacion_nomina(db, ini, fin)
    assert cierre and datos["colaboradores"][0]["totales"]["atrasos"] == 1
    with pytest.raises(ValueError):
        cierre_servicio.reabrir(db, ini, fin, RRHH, "")
    cierre_servicio.reabrir(db, ini, fin, RRHH, "Faltaba una marcación")
    corregir(db, RRHH, None, correccion)


def test_no_se_puede_cerrar_un_corte_que_no_termina(db):
    from datetime import date
    from app.servicios.periodo_servicio import periodo_de
    ini, fin = periodo_de(date.today())
    with pytest.raises(ValueError):
        cierre_servicio.cerrar(db, ini, fin, RRHH, "x")


def test_importar_en_periodo_cerrado_rechaza_las_filas(app):
    from datetime import date
    from test_sprint4 import subir as cargar
    with app.app_context():
        db = get_db()
        cargar(db, "marcaciones_demo_hoja_unica.xlsx")
        antes = db.execute("SELECT COUNT(*) FROM registros_asistencia").fetchone()[0]
        cierre_servicio.cerrar(db, date(2026, 10, 21), date(2026, 11, 20), RRHH, "prueba")
        assert not cargar(db, "horarios_demo.xlsx", servicio=horarios_servicio)["ok"]
        assert not cargar(db, "marcaciones_demo_por_colaborador.xlsx")["ok"]
        assert db.execute("SELECT COUNT(*) FROM registros_asistencia").fetchone()[0] == antes


# ---------- pantallas, permisos y alcance ----------

def test_el_supervisor_solo_actua_en_su_area(cliente, app):
    with app.app_context():
        db = get_db()
        persona(db, "1", "Ana Ruiz", 7)
        persona(db, "9", "Otra Area", 5)
        for c in ("1", "9"):
            marcar(db, "2026-10-26", NORMAL[:3] + [("21:00", "Salida")], c)
        t = turno(db, "Sábado")
    ingresar(cliente, "jefe", "jefe123")
    html = cliente.get("/mi-area/").get_data(as_text=True)
    assert "Ana Ruiz" in html and "Otra Area" not in html
    assert "Otra Area" not in cliente.get("/mi-area/?departamento=5").get_data(as_text=True)
    assert "Otra Area" not in cliente.get("/horas-extras/?departamento=5").get_data(as_text=True)
    assert "Otra Area" not in cliente.get("/novedades/horarios").get_data(as_text=True)
    extra = {"id_colaborador": "9", "fecha": "2026-10-26", "decision": "APROBADO"}
    assert cliente.post("/horas-extras/decidir", data=extra).status_code == 403
    assert cliente.post("/turnos/asignar", data={"id_turno": t, "personas": ["9"], "desde": "2026-10-31"}).status_code == 403
    assert cliente.post("/novedades/registrar", data={"id_colaborador": "9", "tipo": "PERMISO", "desde": "2026-10-27", "motivo": "x"}).status_code == 403
    # el catálogo de turnos, el cierre y los respaldos no son suyos
    for url in ("/turnos/catalogo", "/cierre/cerrar", "/respaldos/crear", "/novedades/revisar"):
        assert "no tiene permiso" in cliente.post(url, data={"periodo": "2026-10-21"}, follow_redirects=True).get_data(as_text=True)
    # en su área sí puede
    cliente.post("/horas-extras/decidir", data={**extra, "id_colaborador": "1"})
    cliente.post("/turnos/asignar", data={"id_turno": t, "personas": ["1"], "desde": "2026-10-31"})
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM novedades WHERE estado_aprobacion = 'APROBADO'").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM horarios").fetchone()[0] == 1


def test_marcaciones_muestra_el_atraso_y_exporta_pdf(cliente, app):
    with app.app_context():
        db = get_db()
        persona(db)
        marcar(db, "2026-10-26", [("08:25", "Entrada"), ("12:00", "Salida"), ("15:40", "Entrada"), ("19:00", "Salida")])
    ingresar(cliente)
    html = cliente.get("/marcaciones/").get_data(as_text=True)
    assert "25 min" in html and "40 min" in html and "Almuerzo" in html
    for url in ("/marcaciones/exportar?formato=pdf", "/novedades/exportar?formato=pdf"):
        r = cliente.get(url)
        assert r.status_code == 200 and r.data.startswith(b"%PDF")


def test_respaldo_automatico_manual_y_descarga(cliente, app):
    cliente.get("/login")
    carpeta = os.path.join(os.path.dirname(app.config["DATABASE"]), "respaldos")
    assert len([n for n in os.listdir(carpeta) if "_auto_" in n]) == 1
    ingresar(cliente, "administrador", "Nettplus2026")
    cliente.post("/perfil/clave", data={"actual": "Nettplus2026", "nueva": "NuevaClave1", "repetir": "NuevaClave1"})
    assert "Respaldo creado" in cliente.post("/respaldos/crear", follow_redirects=True).get_data(as_text=True)
    nombre = [n for n in os.listdir(carpeta) if "_manual_" in n][0]
    assert cliente.get(f"/respaldos/{nombre}").data.startswith(b"SQLite format 3")
    assert cliente.get("/respaldos/nettplus.db").status_code == 404
    with sqlite3.connect(os.path.join(carpeta, nombre)) as copia:
        assert copia.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 5


def test_https_protege_la_sesion(tmp_path):
    class C(Config):
        TESTING, HTTPS, SECRET_KEY = True, True, "x"
        DATABASE, CARPETA_TEMPORAL = str(tmp_path / "h.db"), str(tmp_path / "t")
    r = create_app(C).test_client().post("/login", data={"usuario": "administrador", "password": "Nettplus2026"},
                                         headers={"X-Forwarded-Proto": "https"})
    assert "Secure" in r.headers["Set-Cookie"] and "HttpOnly" in r.headers["Set-Cookie"] and "Strict-Transport-Security" in r.headers


def test_base_existente_recibe_los_permisos_una_sola_vez(tmp_path):
    class C(Config):
        TESTING, SECRET_KEY = True, "x"
        DATABASE, CARPETA_TEMPORAL = str(tmp_path / "v.db"), str(tmp_path / "t")
    create_app(C)
    def permisos():
        with sqlite3.connect(C.DATABASE) as c:
            return c.execute("SELECT COUNT(*) FROM rol_permiso WHERE codigo = 'gestionar_turnos'").fetchone()[0]
    assert permisos() == 3
    with sqlite3.connect(C.DATABASE) as c:
        c.execute("DELETE FROM rol_permiso WHERE id_rol = 2 AND codigo = 'gestionar_turnos'")
    create_app(C)
    assert permisos() == 2   # lo que quitó el administrador no vuelve solo


def test_el_administrador_abre_todas_las_pantallas(cliente, app):
    import re
    with app.app_context():
        persona(get_db())
        marcar(get_db(), "2026-10-26", NORMAL)
    ingresar(cliente, "administrador", "Nettplus2026")
    html = cliente.post("/perfil/clave", data={"actual": "Nettplus2026", "nueva": "NuevaClave1", "repetir": "NuevaClave1"},
                        follow_redirects=True).get_data(as_text=True)
    enlaces = set(re.findall(r'<a href="(/[^"]*)" class="[^"]*"\s+(?:aria-current="page"\s+)?data-titulo', html))
    assert len(enlaces) == 19 and all(cliente.get(url).status_code == 200 for url in enlaces), enlaces


# ---------- salida de personal ----------

def salir(db, ultimo_dia, codigo="1", alcance=None):
    return salidas_servicio.registrar(db, RRHH, alcance, codigo, {"fecha_salida": ultimo_dia, "motivo": "Renuncia"})


def estados(db, desde, hasta, codigo="1"):
    ev = est.evaluar(db, desde, hasta, id_colaborador=codigo)["colaboradores"]
    return {f: d["estado"] for f, d in ev[0]["dias"].items()} if ev else None


def test_quien_sale_cuenta_hasta_su_ultimo_dia_y_despues_no_suma_faltas(db):
    persona(db, "2", "Luis Paz")
    for f in ("2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"):
        marcar(db, f, NORMAL, "2")
    marcar(db, "2026-10-13", NORMAL)
    salir(db, "2026-10-14")
    assert estados(db, "2026-10-13", "2026-10-16") == {"2026-10-13": "a_tiempo", "2026-10-14": "falta",
                                                      "2026-10-15": "fuera", "2026-10-16": "fuera"}
    t = est.evaluar(db, "2026-10-13", "2026-10-16", id_colaborador="1")["colaboradores"][0]["totales"]
    assert (t["evaluados"], t["faltas"]) == (2, 1)
    assert estados(db, "2026-10-15", "2026-10-16") is None              # ya no aparece en los cortes siguientes
    assert colaborador_modelo.contar(db) == 1                            # pero su historial sigue ahí
    assert colaborador_modelo.obtener(db, "1")["estado_laboral"] == "INACTIVO"
    assert db.execute("SELECT COUNT(*) FROM registros_asistencia WHERE id_colaborador = '1'").fetchone()[0] == 4


def test_salida_con_fecha_futura_sigue_activo_hasta_ese_dia(db):
    salir(db, "2099-01-31")
    c = colaborador_modelo.obtener(db, "1")
    assert (c["estado_laboral"], c["fecha_salida"]) == ("ACTIVO", "2099-01-31")


def test_reactivar_no_cuenta_los_dias_que_estuvo_fuera(db):
    persona(db, "2", "Luis Paz")
    for f in ("2026-10-13", "2026-10-14", "2026-10-15"):
        marcar(db, f, NORMAL, "2")
    salir(db, "2026-10-13")
    with pytest.raises(ValueError, match="posterior"):
        salidas_servicio.reactivar(db, RRHH, None, "1", "2026-10-13")
    salidas_servicio.reactivar(db, RRHH, None, "1", "2026-10-15")
    assert estados(db, "2026-10-13", "2026-10-15") == {"2026-10-13": "falta", "2026-10-14": "fuera", "2026-10-15": "falta"}
    with pytest.raises(ValueError, match="último regreso"):
        salir(db, "2026-10-14")
    assert colaborador_modelo.obtener(db, "1")["estado_laboral"] == "ACTIVO"


def test_salida_valida_marcaciones_motivo_y_periodo_cerrado(db):
    marcar(db, "2026-10-13", NORMAL)
    with pytest.raises(ValueError, match="marcaciones hasta"):
        salir(db, "2026-10-12")
    with pytest.raises(ValueError, match="motivo"):
        salidas_servicio.registrar(db, RRHH, None, "1", {"fecha_salida": "2026-10-13", "motivo": "x"})
    with pytest.raises(PermissionError):
        salir(db, "2026-10-13", alcance=99)
    cierre_servicio.cerrar(db, date(2026, 9, 21), date(2026, 10, 20), RRHH, "prueba")
    with pytest.raises(ValueError, match="cerrado"):
        salir(db, "2026-10-13")
    assert salir(db, "2026-10-20")[1] == "2026-10-20"
    with pytest.raises(ValueError, match="ya tiene una salida"):
        salir(db, "2026-10-25")


def test_despues_de_la_salida_no_hay_turnos_solicitudes_ni_correcciones(db):
    salir(db, "2026-10-14")
    with pytest.raises(ValueError, match="ya no trabaja"):
        turnos_servicio.asignar(db, RRHH, None, turno(db, "Sábado"), ["1"], "2026-10-17", "")
    with pytest.raises(ValueError, match="ya no trabajaba"):
        solicitudes_servicio.registrar(db, RRHH, None, {"id_colaborador": "1", "tipo": "PERMISO", "motivo": "x", "desde": "2026-10-15"}, True)
    with pytest.raises(ValueError, match="ya no trabajaba"):
        corregir(db, RRHH, None, {"accion": "AGREGAR", "motivo": "x", "id_colaborador": "1", "fecha": "2026-10-15", "hora": "08:00", "tipo": "Entrada"})


def test_avisa_si_marca_despues_de_salir(db):
    salir(db, "2026-10-14")
    marcar(db, "2026-10-16", NORMAL)
    assert [a["id_colaborador"] for a in alertas_servicio.calcular(db)["alertas"] if a["tipo"] == "salida"] == ["1"]


def test_pantalla_de_salida_y_permiso(cliente, app):
    with app.app_context():
        persona(get_db())
    ingresar(cliente)
    r = cliente.post("/personal/1/salida", data={"fecha_salida": "2026-10-14", "motivo": "Renuncia"}, follow_redirects=True).get_data(as_text=True)
    assert "Salida de Ana Ruiz registrada" in r and "Reactivar" in r
    assert "Ana Ruiz" not in cliente.get("/personal/").get_data(as_text=True)
    assert "Ana Ruiz" in cliente.get("/personal/?estado=inactivos").get_data(as_text=True)
    assert "Ana Ruiz" in cliente.get("/personal/?estado=todos").get_data(as_text=True)
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM rol_permiso WHERE codigo = 'gestionar_salidas'")
        db.commit()
    assert cliente.post("/personal/1/reactivar", data={"fecha_regreso": "2026-10-20"}).status_code in (302, 403)
    with app.app_context():
        assert get_db().execute("SELECT fecha_regreso FROM salidas_colaborador").fetchone()[0] is None


def test_revisar_desde_la_ficha_y_el_parte_y_filtrar_por_revision(cliente, app):
    with app.app_context():
        base = get_db()
        persona(base)
        persona(base, "2", "Luis Paz")
        marcar(base, "2026-10-13", NORMAL, "2")
        for codigo in ("1", "2"):
            solicitudes_servicio.registrar(base, RRHH, None, {"id_colaborador": codigo, "tipo": "PERMISO", "motivo": "Médico",
                                                              "desde": "2026-10-13", "aprobada": "1"}, True)
        ids = {f["id_colaborador"]: f["id_novedad"] for f in base.execute("SELECT * FROM novedades")}
    ingresar(cliente)
    ver = lambda url: cliente.get(url).get_data(as_text=True)
    assert "Marcar como revisada" in ver("/informes/parte-diario?fecha=2026-10-13")
    assert "Marcar como revisada" in ver("/personal/1?periodo=2026-09-21")
    r = cliente.post("/novedades/revisar", data={"id": ids["1"], "volver": "ficha", "id_colaborador": "1", "periodo": "2026-09-21"})
    assert r.location.startswith("/personal/1")
    assert "Marcar como revisada" not in ver("/personal/1?periodo=2026-09-21")
    assert "<td>Ana Ruiz</td>" in ver("/novedades/?revision=REVISADA") and "<td>Luis Paz</td>" not in ver("/novedades/?revision=REVISADA")
    r = cliente.post("/novedades/revisar", data={"id": ids["2"], "volver": "parte", "fecha": "2026-10-13"})
    assert "/informes/parte-diario" in r.location
    assert "Marcar como revisada" not in ver("/informes/parte-diario?fecha=2026-10-13")
