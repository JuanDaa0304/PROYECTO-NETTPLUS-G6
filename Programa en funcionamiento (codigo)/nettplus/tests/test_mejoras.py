"""Pruebas de las mejoras del 03/12/2026: permisos en la base de datos, cuentas y roles, parámetros,
estadísticas por colaborador, alertas, vista previa de la carga, indicadores, nómina y búsqueda."""
import os
import re

from conftest import EJEMPLOS, ingresar


def subir(cliente, nombre, tipo="MARCACIONES"):
    with open(os.path.join(EJEMPLOS, nombre), "rb") as f:
        r = cliente.post("/cargas/nueva", data={"archivo": (f, nombre), "tipo": tipo},
                         content_type="multipart/form-data")
        return cliente.post(r.headers["Location"] + "/confirmar", follow_redirects=True) if "/vista-previa/" in r.headers.get("Location", "") else cliente.get(r.headers["Location"], follow_redirects=True)


def con_datos(cliente):
    ingresar(cliente)
    subir(cliente, "marcaciones_demo_hoja_unica.xlsx")
    subir(cliente, "horarios_demo.xlsx", "HORARIOS")
    subir(cliente, "solicitudes_demo.xlsx", "SOLICITUDES")


def db_de(app):
    from app.db import get_db
    return get_db()


# ---------------------------------------------------------------------------
# Roles y permisos ya no están quemados en el código
# ---------------------------------------------------------------------------

def test_no_hay_roles_quemados_en_el_codigo():
    """Ninguna plantilla ni ruta compara el número de rol: todo pasa por permisos."""
    raiz = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
    patron = re.compile(r"id_rol\s*(==|!=|in\s*\()|roles=\(|ASISTENTE|CONTABILIDAD\b|DESARROLLO\b")
    hallazgos = []
    for carpeta, _, archivos in os.walk(raiz):
        for nombre in archivos:
            if nombre.endswith((".py", ".html")) and nombre != "db.py":
                with open(os.path.join(carpeta, nombre), encoding="utf-8") as f:
                    for n, linea in enumerate(f, 1):
                        if patron.search(linea):
                            hallazgos.append(f"{nombre}:{n}: {linea.strip()}")
    assert hallazgos == []


def test_permiso_quitado_desde_la_base_se_aplica_al_instante(cliente, app):
    html = ingresar(cliente).get_data(as_text=True)
    assert "Carga de archivos" in html
    with app.app_context():
        db = db_de(app)
        db.execute("DELETE FROM rol_permiso WHERE id_rol = 1 AND codigo = 'importar'")
        db.commit()
    html = cliente.get("/").get_data(as_text=True)
    assert "Carga de archivos" not in html
    assert "no tiene permiso" in cliente.get("/cargas/nueva", follow_redirects=True).get_data(as_text=True)


def test_administrador_inicial_debe_cambiar_la_clave(cliente):
    html = ingresar(cliente, "administrador", "Nettplus2026").get_data(as_text=True)
    assert "contraseña temporal" in html  # lo manda a su perfil
    assert cliente.get("/cuentas/").status_code == 302  # no puede seguir sin cambiarla
    html = cliente.post("/perfil/clave", data={"actual": "Nettplus2026", "nueva": "NuevaClave1", "repetir": "NuevaClave1"},
                        follow_redirects=True).get_data(as_text=True)
    assert "se cambió correctamente" in html
    assert "Cuentas y roles" in cliente.get("/cuentas/").get_data(as_text=True)


def entrar_como_admin(cliente):
    ingresar(cliente, "administrador", "Nettplus2026")
    cliente.post("/perfil/clave", data={"actual": "Nettplus2026", "nueva": "NuevaClave1", "repetir": "NuevaClave1"})


def test_crear_cuenta_y_asignar_departamento_al_jefe(cliente, app):
    con_datos(cliente)
    cliente.get("/logout")
    entrar_como_admin(cliente)
    # un jefe sin departamento no se puede guardar
    html = cliente.post("/cuentas/nuevo", data={"nombre": "Ana Ruiz", "nombre_usuario": "aruiz", "id_rol": 2, "activa": 1},
                        follow_redirects=True).get_data(as_text=True)
    assert "asígnale uno" in html
    html = cliente.post("/cuentas/nuevo", data={"nombre": "Ana Ruiz", "nombre_usuario": "aruiz", "id_rol": 2,
                                                "id_departamento": 5, "clave": "Prueba123", "activa": 1},
                        follow_redirects=True).get_data(as_text=True)
    assert "Cuenta creada" in html
    cliente.get("/logout")
    ingresar(cliente, "aruiz", "Prueba123")
    cliente.post("/perfil/clave", data={"actual": "Prueba123", "nueva": "Prueba456", "repetir": "Prueba456"})
    personal = cliente.get("/personal/").get_data(as_text=True)
    assert "Valeria Leon" in personal and "Lucia Armijos" not in personal


def test_editar_permisos_de_un_rol_desde_la_pantalla(cliente, app):
    entrar_como_admin(cliente)
    with app.app_context():
        actuales = [r[0] for r in db_de(app).execute("SELECT codigo FROM rol_permiso WHERE id_rol = 3")]
    html = cliente.post("/cuentas/roles/3", data={"nombre": "Contabilidad", "descripcion": "Nómina", "color": "#4FC3F7",
                                                  "permisos": actuales + ["ver_indicadores"]},
                        follow_redirects=True).get_data(as_text=True)
    assert "Se guardó el rol" in html
    cliente.get("/logout")
    assert "Indicadores" in ingresar(cliente, "contabilidad", "conta123").get_data(as_text=True)


def test_el_administrador_no_pierde_la_administracion(cliente, app):
    entrar_como_admin(cliente)
    cliente.post("/cuentas/roles/5", data={"nombre": "Administrador del sistema", "permisos": []})
    with app.app_context():
        codigos = {r[0] for r in db_de(app).execute("SELECT codigo FROM rol_permiso WHERE id_rol = 5")}
    assert {"administrar_usuarios", "administrar_roles", "administrar_parametros"} <= codigos


def test_cuenta_desactivada_no_puede_ingresar(cliente, app):
    with app.app_context():
        db = db_de(app)
        db.execute("UPDATE usuarios SET estado_cuenta = 'INACTIVA' WHERE nombre_usuario = 'jefe'")
        db.commit()
    assert "desactivada" in ingresar(cliente, "jefe", "jefe123").get_data(as_text=True)


# ---------------------------------------------------------------------------
# Parámetros y feriados
# ---------------------------------------------------------------------------

def test_tolerancia_configurable_cambia_el_atraso(cliente, app):
    con_datos(cliente)
    with app.app_context():
        from app.services import asistencia_service
        assert asistencia_service.minutos_atraso("08:07") == 7
        db = db_de(app)
        db.execute("UPDATE parametros SET valor = '10' WHERE clave = 'tolerancia_minutos'")
        db.commit()
    with app.app_context():
        from app.services import asistencia_service
        assert asistencia_service.minutos_atraso("08:07") == 0
        assert asistencia_service.minutos_atraso("08:11") == 11


def test_feriado_no_cuenta_como_falta(cliente, app):
    con_datos(cliente)
    with app.app_context():
        from app.services import estadisticas_service as est
        db = db_de(app)
        antes = est.totales(est.evaluar(db, "2026-11-02", "2026-11-03"))
        assert antes["evaluados"] == 0  # 2 y 3 de noviembre ya son feriados iniciales
        db.execute("DELETE FROM feriados WHERE fecha IN ('2026-11-02', '2026-11-03')")
        db.commit()
    with app.app_context():
        from app.services import estadisticas_service as est
        assert est.totales(est.evaluar(db_de(app), "2026-11-02", "2026-11-03"))["evaluados"] > 0


def test_pantalla_de_parametros_valida_y_guarda(cliente):
    entrar_como_admin(cliente)
    html = cliente.post("/parametros/", data={"hora_entrada_defecto": "25:00", "tolerancia_minutos": "5", "dia_inicio_corte": "21",
                                              "dias_laborables": ["1", "2", "3", "4", "5"], "minutos_inactividad": "15",
                                              "alerta_faltas": "2", "alerta_atrasos": "3", "alerta_incompletas": "2",
                                              "alerta_horas_extras": "20", "alerta_dias_pendiente": "5"},
                        follow_redirects=True).get_data(as_text=True)
    assert "debe ser una hora" in html
    html = cliente.post("/parametros/", data={"hora_entrada_defecto": "08:30", "tolerancia_minutos": "5", "dia_inicio_corte": "21",
                                              "dias_laborables": ["1", "2", "3", "4", "5"], "minutos_inactividad": "15",
                                              "alerta_faltas": "2", "alerta_atrasos": "3", "alerta_incompletas": "2",
                                              "alerta_horas_extras": "20", "alerta_dias_pendiente": "5"},
                        follow_redirects=True).get_data(as_text=True)
    assert "Se guardaron 1 cambio" in html and 'value="08:30"' in html


# ---------------------------------------------------------------------------
# Estadísticas, ficha, indicadores, nómina y alertas
# ---------------------------------------------------------------------------

def test_estadisticas_por_colaborador(cliente, app):
    con_datos(cliente)
    with app.app_context():
        from app.services import estadisticas_service as est
        ev = est.evaluar(db_de(app), "2026-10-21", "2026-11-20")
        assert ev["colaboradores"]
        for c in ev["colaboradores"]:
            t = c["totales"]
            assert t["evaluados"] == t["a_tiempo"] + t["atrasos"] + t["faltas"] + t["justificados"] + t["incompletos"]
        # las vacaciones aprobadas del 21/10 dejan el día justificado
        justificados = [c for c in ev["colaboradores"] if c["dias"]["2026-10-21"]["estado"] == "justificado"]
        assert justificados


def test_ficha_del_colaborador(cliente):
    con_datos(cliente)
    html = cliente.get("/personal/12?periodo=2026-10-21").get_data(as_text=True)
    assert "Calendario del corte" in html and "Puntualidad" in html and "Notas internas" in html
    html = cliente.post("/personal/12/notas", data={"texto": "Presentó certificado médico"}, follow_redirects=True).get_data(as_text=True)
    assert "Presentó certificado médico" in html


def test_lista_de_personal_con_estadisticas(cliente):
    con_datos(cliente)
    html = cliente.get("/personal/?orden=atrasos").get_data(as_text=True)
    assert "Puntualidad" in html and "medidor" in html and "Ver ficha" in html


def test_jefe_no_ve_la_ficha_de_otro_departamento(cliente):
    con_datos(cliente)
    cliente.get("/logout")
    ingresar(cliente, "jefe", "jefe123")
    assert cliente.get("/personal/31").status_code == 404


def test_indicadores_y_mapa_de_calor(cliente):
    con_datos(cliente)
    html = cliente.get("/indicadores/?periodo=2026-10-21").get_data(as_text=True)
    assert "Mapa de calor" in html and "Más puntuales" in html
    datos = cliente.get("/indicadores/mapa-calor?periodo=2026-10-21").get_json()
    assert datos["filas"] and len(datos["filas"][0]["celdas"]) == len(datos["fechas"])


def test_resumen_de_nomina_y_exportacion(cliente):
    con_datos(cliente)
    cliente.get("/logout")
    ingresar(cliente, "contabilidad", "conta123")
    assert "listos para nómina" in cliente.get("/nomina/?periodo=2026-10-21").get_data(as_text=True)
    r = cliente.get("/nomina/exportar?periodo=2026-10-21")
    assert r.status_code == 200 and r.mimetype.endswith("sheet")


def test_alertas_y_marcar_vistas(cliente):
    con_datos(cliente)
    datos = cliente.get("/alertas/recientes").get_json()
    assert datos["nuevas"] > 0
    cliente.post("/alertas/vistas")
    assert cliente.get("/alertas/recientes").get_json()["nuevas"] == 0
    assert "Alertas" in cliente.get("/alertas/").get_data(as_text=True)


# ---------------------------------------------------------------------------
# Carga con vista previa, búsqueda y pantallas por rol
# ---------------------------------------------------------------------------

def test_carga_con_vista_previa(cliente, app):
    ingresar(cliente)
    with open(os.path.join(EJEMPLOS, "marcaciones_demo_hoja_unica.xlsx"), "rb") as f:
        r = cliente.post("/cargas/nueva", data={"archivo": (f, "marcaciones_demo_hoja_unica.xlsx"), "tipo": "MARCACIONES",
                                                "accion": "previsualizar"}, content_type="multipart/form-data")
    assert r.status_code == 302 and "/vista-previa/" in r.headers["Location"]
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Formato reconocido" in html and "Primeras filas" in html
    with app.app_context():
        assert db_de(app).execute("SELECT COUNT(*) FROM registros_asistencia").fetchone()[0] == 0  # aún no se guarda
    html = cliente.post(r.headers["Location"] + "/confirmar", follow_redirects=True).get_data(as_text=True)
    assert "Con observaciones" in html


def test_busqueda_rapida_respeta_el_alcance(cliente):
    con_datos(cliente)
    assert any(r["texto"] == "Valeria Leon" for r in cliente.get("/buscar/?q=Valeria").get_json()["resultados"])
    cliente.get("/logout")
    ingresar(cliente, "jefe", "jefe123")
    assert not any(r["texto"] == "Valeria Leon" for r in cliente.get("/buscar/?q=Valeria").get_json()["resultados"])


def test_todas_las_pantallas_del_menu_abren_para_cada_rol(cliente):
    con_datos(cliente)
    cliente.get("/logout")
    for usuario, clave in (("admin", "admin123"), ("jefe", "jefe123"), ("contabilidad", "conta123"), ("desarrollo", "desarrollo123")):
        html = ingresar(cliente, usuario, clave).get_data(as_text=True)
        enlaces = set(re.findall(r'<a href="(/[^"]*)" class="[^"]*" (?:aria-current="page" )?data-titulo', html))
        assert enlaces
        for url in enlaces:
            assert cliente.get(url).status_code == 200, (usuario, url)
        for extra in ("/perfil/", "/ayuda/", "/no-existe"):
            assert cliente.get(extra).status_code in (200, 404)
        cliente.get("/logout")
