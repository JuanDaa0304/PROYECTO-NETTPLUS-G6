"""SERVICIO · Exportar a Excel (RF-04-6). Lo usan todos los botones «Exportar a Excel».

Sprint 4 · SCRUM-40 (RF-04-7): `enviar_reporte` entrega el mismo reporte en Excel o en PDF según
el parámetro `?formato=pdf` de la URL. Los datos salen de la misma consulta que ve el usuario, así
el PDF respeta los filtros y el alcance; la descarga en PDF deja el evento EXPORTACION_PDF.
"""
from datetime import datetime
from io import BytesIO

from flask import current_app, flash, redirect, request, send_file, session, url_for
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.modelos import auditoria_modelo

AZUL, VERDE = "233A84", "73B542"
FUENTE = "Arial"


def texto_generado():
    """«Generado el 15/12/2026 11:30 por Ana Pérez · Sistema de asistencia NettPlus»."""
    return f"Generado el {datetime.now():%d/%m/%Y %H:%M} por {session.get('nombre', '—')} · Sistema de asistencia NettPlus"


def libro(titulo, subtitulo, encabezados, filas):
    """Arma el Excel: título, filtros, encabezado con colores de NettPlus y la tabla."""
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31]
    ws["A1"] = titulo
    ws["A1"].font = Font(name=FUENTE, size=14, bold=True, color=AZUL)
    ws["A2"] = subtitulo
    ws["A2"].font = Font(name=FUENTE, size=10, color="555555")
    ws["A3"] = texto_generado()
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
    """Anota la exportación en la trazabilidad y entrega el archivo para descargar."""
    auditoria_modelo.registrar(db, session.get("id_usuario"), "EXPORTACION", f"{nombre_archivo}: {detalle}")
    db.commit()
    salida = BytesIO()
    wb.save(salida)
    salida.seek(0)
    return send_file(salida, as_attachment=True, download_name=nombre_archivo,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def texto_filtros(**filtros):
    """Texto con los filtros usados, para el subtítulo del Excel."""
    partes = [f"{k}: {v}" for k, v in filtros.items() if v]
    return "Filtros: " + (" · ".join(partes) if partes else "ninguno")

FORMATO_PDF = "pdf"


def formato_pedido():
    """«pdf» si la URL trae ?formato=pdf; cualquier otro valor se trata como Excel."""
    return FORMATO_PDF if (request.args.get("formato") or "").lower() == FORMATO_PDF else "xlsx"


def enviar_reporte(db, titulo, subtitulo, encabezados, filas, nombre_base, detalle, pantalla_de_origen):
    """Sprint 4 · SCRUM-40: entrega el reporte en el formato pedido en la URL (Excel por defecto).

    - `nombre_base`: nombre del archivo sin extensión («parte_diario_2026-12-01»).
    - `detalle`: texto que queda en la trazabilidad junto al nombre del archivo.
    - `pantalla_de_origen`: endpoint al que se vuelve si el PDF no se puede generar
      (por ejemplo «informes.parte_diario»), con los mismos filtros.
    """
    if formato_pedido() != FORMATO_PDF:
        return enviar(db, libro(titulo, subtitulo, encabezados, filas), f"{nombre_base}.xlsx", detalle)

    from app.servicios import pdf_servicio
    try:
        pdf = pdf_servicio.generar_pdf(titulo, subtitulo, texto_generado(), encabezados, filas)
    except Exception:
        current_app.logger.exception("No se pudo generar el PDF de %s", titulo)
        flash("No se pudo generar el PDF. Intenta de nuevo o descarga el reporte en Excel.", "error")
        filtros = {clave: valor for clave, valor in request.args.items() if clave != "formato"}
        return redirect(url_for(pantalla_de_origen, **filtros))

    nombre_archivo = f"{nombre_base}.pdf"
    auditoria_modelo.registrar(db, session.get("id_usuario"), "EXPORTACION_PDF", f"{nombre_archivo}: {detalle}")
    db.commit()
    return send_file(pdf, as_attachment=True, download_name=nombre_archivo, mimetype="application/pdf")
