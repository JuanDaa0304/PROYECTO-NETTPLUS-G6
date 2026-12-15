"""RF-04-6 Exportar reportes a Excel (SCRUM-23, Sprint 3).

Genera un .xlsx con los mismos filtros que el usuario tiene en pantalla y deja el evento de
auditoría EXPORTACION (RF-05-6). El Jefe de área solo exporta su departamento (RF-02-3).
"""
from datetime import datetime
from io import BytesIO

from flask import current_app, flash, redirect, request, send_file, session, url_for
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.repositories import auditoria_repo

AZUL, VERDE = "233A84", "73B542"
FUENTE = "Arial"


def libro(titulo, subtitulo, encabezados, filas):
    """Arma el libro: título, filtros aplicados, encabezado con los colores de NettPlus y la tabla."""
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31]
    ws["A1"] = titulo
    ws["A1"].font = Font(name=FUENTE, size=14, bold=True, color=AZUL)
    ws["A2"] = subtitulo
    ws["A2"].font = Font(name=FUENTE, size=10, color="555555")
    ws["A3"] = f"Generado el {datetime.now():%d/%m/%Y %H:%M} por {session.get('nombre', '—')} · Sistema de asistencia NettPlus"
    ws["A3"].font = Font(name=FUENTE, size=9, italic=True, color="777777")

    fila_enc = 5
    for j, texto in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila_enc, column=j, value=texto)
        celda.font = Font(name=FUENTE, bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=AZUL)
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, fila in enumerate(filas, start=fila_enc + 1):
        for j, valor in enumerate(fila, start=1):
            ws.cell(row=i, column=j, value=valor).font = Font(name=FUENTE, size=10)

    for j, texto in enumerate(encabezados, start=1):
        largo = max([len(str(texto))] + [len(str(f[j - 1])) for f in filas if f[j - 1] is not None])
        ws.column_dimensions[get_column_letter(j)].width = min(max(largo + 2, 10), 45)
    ws.freeze_panes = ws.cell(row=fila_enc + 1, column=1)
    if filas:
        ws.auto_filter.ref = f"A{fila_enc}:{get_column_letter(len(encabezados))}{fila_enc + len(filas)}"
    ws.cell(row=fila_enc + len(filas) + 2, column=1, value=f"Total de filas: {len(filas)}").font = Font(name=FUENTE, bold=True, color=VERDE)
    return wb


def enviar(db, wb, nombre_archivo, detalle):
    """Registra la exportación en la auditoría y devuelve el archivo para descargar."""
    auditoria_repo.registrar(db, session.get("id_usuario"), "EXPORTACION", f"{nombre_archivo}: {detalle}")
    db.commit()
    salida = BytesIO()
    wb.save(salida)
    salida.seek(0)
    return send_file(salida, as_attachment=True, download_name=nombre_archivo,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def texto_filtros(**filtros):
    partes = [f"{k}: {v}" for k, v in filtros.items() if v]
    return "Filtros: " + (" · ".join(partes) if partes else "ninguno")


def enviar_formato(db, wb, nombre_archivo, detalle, formato=None):
    if formato != 'pdf':
        return enviar(db, wb, nombre_archivo, detalle)
    from app.services.pdf_service import generar_pdf
    try:
        salida = generar_pdf(wb)
    except Exception:
        current_app.logger.exception('Error al generar PDF')
        flash('No se pudo generar el PDF. El reporte y sus datos se conservaron.', 'error')
        destino = {'informes.exportar_parte': 'informes.parte_diario', 'nomina.exportar': 'nomina.resumen', 'personal.exportar': 'personal.lista'}[request.endpoint]
        filtros = request.args.to_dict(); filtros.pop('formato', None)
        return redirect(url_for(destino, **filtros))
    nombre = nombre_archivo.rsplit('.', 1)[0] + '.pdf'
    auditoria_repo.registrar(db, session.get('id_usuario'), 'EXPORTACION_PDF', f'{nombre}: {detalle}')
    db.commit()
    return send_file(salida, as_attachment=True, download_name=nombre, mimetype='application/pdf')
