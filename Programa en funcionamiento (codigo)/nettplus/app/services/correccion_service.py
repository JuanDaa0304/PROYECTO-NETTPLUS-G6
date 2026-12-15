"""Correcciones append-only: conserva la marcación original y cada versión."""
import json
from app.repositories import auditoria_repo, colaborador_repo
from app.services.importacion_service import fecha_valida, hora_valida


def corregir(db, usuario, alcance, datos):
    accion = datos.get('accion')
    motivo = datos.get('motivo','').strip()
    if accion not in ('AGREGAR','MODIFICAR','ANULAR') or not motivo or len(motivo)>500:
        raise ValueError('Selecciona una acción y escribe un motivo de hasta 500 caracteres.')
    db.execute('BEGIN IMMEDIATE')
    try:
        anterior = None
        objetivo = None
        if accion != 'AGREGAR':
            objetivo = int(datos.get('id_registro',''))
            anterior = db.execute('SELECT * FROM marcaciones_vigentes WHERE id_registro=?',(objetivo,)).fetchone()
            if anterior is None:
                raise ValueError('La marcación ya no está vigente.')
        codigo = anterior['id_colaborador'] if anterior else datos.get('id_colaborador','').strip()
        c = colaborador_repo.obtener(db,codigo)
        if c is None or (alcance is not None and c['id_departamento'] != alcance):
            raise PermissionError('Colaborador fuera del alcance autorizado.')
        if accion == 'ANULAR':
            fecha,hora,tipo = anterior['fecha'],anterior['hora_marcacion'],anterior['tipo_marcacion']
        else:
            fecha = fecha_valida(datos.get('fecha','')); hora = hora_valida(datos.get('hora','')); tipo = datos.get('tipo')
            if not fecha or not hora or tipo not in ('Entrada','Salida'):
                raise ValueError('Fecha, hora o tipo no válido.')
            if db.execute('SELECT 1 FROM marcaciones_vigentes WHERE id_colaborador=? AND fecha=? AND hora_marcacion=? AND id_registro!=?',(codigo,fecha,hora,objetivo or 0)).fetchone():
                raise ValueError('Ya existe una marcación vigente a esa hora.')
        cur = db.execute('INSERT INTO correcciones_marcacion(id_registro,id_colaborador,accion,fecha,hora_marcacion,tipo_marcacion,anterior,motivo,id_usuario,objetivo) VALUES (?,?,?,?,?,?,?,?,?,?)', (objetivo if objetivo and objetivo>0 else None,codigo,accion,fecha,hora,tipo,json.dumps(dict(anterior),ensure_ascii=False) if anterior else None,motivo,usuario,objetivo))
        antes = f"{anterior['fecha']} {anterior['hora_marcacion']} {anterior['tipo_marcacion']}" if anterior else 'Sin registro previo'
        despues = 'Anulada' if accion == 'ANULAR' else f'{fecha} {hora} {tipo}'
        auditoria_repo.registrar(db, usuario, 'CORRECCION_MARCACION',
                                 f'{accion} · {codigo} · Antes: {antes} · Después: {despues} · Corrección #{cur.lastrowid} · {motivo}')
        db.commit()
    except Exception:
        db.rollback(); raise
