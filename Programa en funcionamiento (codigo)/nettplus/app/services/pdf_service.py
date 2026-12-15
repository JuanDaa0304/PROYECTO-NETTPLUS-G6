"""PDF paginado a partir de la misma tabla que se exporta a Excel."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, Image


def generar_pdf(wb):
    ws = wb.active
    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=landscape(A3), leftMargin=28, rightMargin=28, topMargin=30, bottomMargin=32)
    estilos = getSampleStyleSheet()
    celda = ParagraphStyle('Celda', fontName='Helvetica', fontSize=8, leading=10)
    cab = ParagraphStyle('Cabecera', parent=celda, fontName='Helvetica-Bold', textColor=colors.white)
    def par(v, estilo=celda):
        return Paragraph(escape(str(v if v is not None else '')), estilo)
    logo = Path(__file__).resolve().parents[1] / 'static/img/logo_nettplus_positivo.png'
    imagen = Image(str(logo)); imagen._restrictSize(150, 48); imagen.hAlign='LEFT'
    historia = [imagen, par(ws['A1'].value, estilos['Title']), par(ws['A2'].value, estilos['Normal']), par(ws['A3'].value, estilos['Normal']), Spacer(1,12)]
    filas = list(ws.values)
    encabezado = filas[4]
    datos = [list(f) for f in filas[5:] if any(v is not None for v in f) and not str(f[0]).startswith('Total de filas:')]
    tabla = [[par(v,cab) for v in encabezado]] + [[par(v) for v in f] for f in datos]
    if not datos:
        historia.append(par('No hay registros para los filtros seleccionados.'))
    t = LongTable(tabla, colWidths=[doc.width/len(encabezado)]*len(encabezado), repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#233A84')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F5F9')]),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),0.25,colors.HexColor('#CBD5E1'))]))
    historia.extend([t,Spacer(1,8),par(f'Total de filas: {len(datos)}')])
    def pie(canvas, doc):
        canvas.setFont('Helvetica',8); canvas.drawRightString(doc.pagesize[0]-28,16,f'Página {doc.page}')
    doc.build(historia,onFirstPage=pie,onLaterPages=pie)
    salida.seek(0)
    return salida
