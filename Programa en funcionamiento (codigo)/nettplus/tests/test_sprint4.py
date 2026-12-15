"""Pruebas de aceptación del Sprint 4 (base temporal de pytest)."""
from pathlib import Path
import pytest
from werkzeug.datastructures import FileStorage
from conftest import EJEMPLOS, ingresar
from app.db import get_db
from app.services import importacion_service as imp, horario_service as hor, novedad_service as nov
from app.services.correccion_service import corregir
from app.repositories import asistencia_repo


def cargar(db, nombre, servicio=imp):
    usuario = db.execute('SELECT id_usuario FROM usuarios WHERE nombre_usuario=?', ('admin',)).fetchone()[0]
    with open(Path(EJEMPLOS)/nombre,'rb') as f:
        return servicio.procesar_archivo(db,FileStorage(stream=f,filename=nombre),usuario)


@pytest.mark.parametrize('nombre', ['marcaciones_demo_hoja_unica.xlsx','marcaciones_demo_por_colaborador.xlsx','Marcaciones_prueba_NetPlus.xlsx','Reporte de Marcaciones_ejemplo_NetPlus.xlsx','Marcaciones_prueba_NetPlus.csv'])
def test_formatos_marcaciones(app,nombre):
    with app.app_context():
        db=get_db()
        assert imp.analizar(str(Path(EJEMPLOS)/nombre))['ok']
        assert cargar(db,nombre)['ok']
        cantidad=asistencia_repo.contar(db)
        assert not cargar(db,nombre)['ok']
        assert asistencia_repo.contar(db)==cantidad


def test_horarios_solicitudes(app):
    with app.app_context():
        db=get_db()
        assert cargar(db,'marcaciones_demo_hoja_unica.xlsx')['ok']
        assert cargar(db,'horarios_demo.xlsx',hor)['ok']
        assert cargar(db,'solicitudes_demo.xlsx',nov)['ok']
        assert cargar(db,'solicitudes_demo_actualizacion.xlsx',nov)['ok']


def test_pdf_tres_reportes(cliente,app):
    with app.app_context(): cargar(get_db(),'marcaciones_demo_hoja_unica.xlsx')
    ingresar(cliente)
    for url in ['/informes/parte-diario/exportar','/personal/exportar']:
        r=cliente.get(url+'?formato=pdf')
        assert r.status_code==200 and r.mimetype=='application/pdf' and r.data.startswith(b'%PDF')
    cliente.get('/logout'); ingresar(cliente,'contabilidad','conta123')
    r=cliente.get('/nomina/exportar?formato=pdf')
    assert r.status_code==200 and r.data.startswith(b'%PDF')
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM eventos_auditoria WHERE accion='EXPORTACION_PDF'").fetchone()[0]==3


def test_correcciones_conservan_original(app):
    with app.app_context():
        db=get_db(); cargar(db,'marcaciones_demo_hoja_unica.xlsx')
        u=db.execute('SELECT id_usuario FROM usuarios WHERE nombre_usuario=?',('admin',)).fetchone()[0]
        r=db.execute('SELECT * FROM registros_asistencia LIMIT 1').fetchone(); rid=r['id_registro']
        with pytest.raises(PermissionError): corregir(db,u,-1,{'accion':'ANULAR','id_registro':str(rid),'motivo':'Prueba'})
        with pytest.raises(ValueError): corregir(db,u,None,{'accion':'ANULAR','id_registro':str(rid),'motivo':''})
        corregir(db,u,None,{'accion':'MODIFICAR','id_registro':str(rid),'fecha':r['fecha'],'hora':'00:01','tipo':'Entrada','motivo':'Prueba'})
        assert db.execute('SELECT hora_marcacion FROM registros_asistencia WHERE id_registro=?',(rid,)).fetchone()[0]==r['hora_marcacion']
        assert db.execute('SELECT hora_marcacion FROM marcaciones_vigentes WHERE id_registro=?',(rid,)).fetchone()[0]=='00:01'
        corregir(db,u,None,{'accion':'ANULAR','id_registro':str(rid),'motivo':'Prueba'})
        assert not db.execute('SELECT 1 FROM marcaciones_vigentes WHERE id_registro=?',(rid,)).fetchone()
        corregir(db,u,None,{'accion':'AGREGAR','id_colaborador':r['id_colaborador'],'fecha':'2026-12-01','hora':'00:02','tipo':'Salida','motivo':'Prueba'})
        assert db.execute('SELECT 1 FROM marcaciones_vigentes WHERE id_registro<0').fetchone()
        assert db.execute('SELECT COUNT(*) FROM correcciones_marcacion').fetchone()[0]==3


def test_correccion_exige_permiso_y_csrf(cliente,app):
    ingresar(cliente,'jefe','jefe123')
    assert cliente.post('/marcaciones/corregir',data={'accion':'AGREGAR'}).status_code==302
    cliente.get('/logout'); ingresar(cliente)
    assert cliente.post('/marcaciones/corregir',data={'accion':'AGREGAR'}).status_code==400
