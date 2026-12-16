"""SERVICIO · Reportes en PDF (Sprint 4 · SCRUM-40, RF-04-7).

Arma un PDF con los mismos datos que la exportación a Excel:
- Encabezado: logo de Nettplus, título del reporte, filtros aplicados y «Generado el … por …».
- Tabla con el encabezado repetido en cada página y filas en franjas para leer mejor.
- Pie de página: «Sistema de asistencia NettPlus» y «Página X de Y».

La hoja es A4 horizontal. El ancho de cada columna se reparte según el largo de su contenido,
y el tamaño de letra baja un poco si el reporte tiene muchas columnas.
"""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

AZUL_NETTPLUS = colors.HexColor("#233A84")
VERDE_NETTPLUS = colors.HexColor("#73B542")
GRIS_TEXTO = colors.HexColor("#555555")
GRIS_FRANJA = colors.HexColor("#F1F5F9")
GRIS_BORDE = colors.HexColor("#CBD5E1")

RUTA_LOGO = Path(__file__).resolve().parents[1] / "recursos" / "imagenes" / "logo_nettplus_positivo.png"
MARGEN = 12 * mm
LARGO_MAXIMO_PARA_ANCHO = 40  # una celda muy larga no se lleva todo el ancho de la tabla


def generar_pdf(titulo, subtitulo, generado, encabezados, filas):
    """Devuelve un BytesIO con el PDF listo para enviar.

    - `titulo`: nombre del reporte («Parte diario»).
    - `subtitulo`: filtros aplicados y resumen.
    - `generado`: texto «Generado el … por …».
    - `encabezados`: nombres de las columnas.
    - `filas`: lista de tuplas con los valores de cada fila (mismo orden que los encabezados).
    """
    salida = BytesIO()
    documento = SimpleDocTemplate(salida, pagesize=landscape(A4), title=titulo, author="Sistema de asistencia NettPlus",
                                  leftMargin=MARGEN, rightMargin=MARGEN, topMargin=MARGEN, bottomMargin=MARGEN + 4 * mm)
    estilos = _estilos(len(encabezados))

    contenido = _encabezado_del_reporte(titulo, subtitulo, generado, estilos)
    if filas:
        contenido.append(_tabla(encabezados, filas, documento.width, estilos))
    else:
        contenido.append(Paragraph("No hay registros para los filtros seleccionados.", estilos["normal"]))
    contenido += [Spacer(1, 3 * mm), Paragraph(f"Total de filas: {len(filas)}", estilos["total"])]

    documento.build(contenido, canvasmaker=_LienzoConNumeroDePaginas)
    salida.seek(0)
    return salida


def _estilos(cantidad_columnas):
    tamano = 8 if cantidad_columnas <= 10 else 7
    celda = ParagraphStyle("celda", fontName="Helvetica", fontSize=tamano, leading=tamano + 2)
    return {
        "titulo": ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=AZUL_NETTPLUS),
        "normal": ParagraphStyle("normal", fontName="Helvetica", fontSize=9, leading=12, textColor=GRIS_TEXTO),
        "generado": ParagraphStyle("generado", fontName="Helvetica-Oblique", fontSize=8, leading=10, textColor=GRIS_TEXTO),
        "total": ParagraphStyle("total", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=VERDE_NETTPLUS),
        "celda": celda,
        "encabezado": ParagraphStyle("encabezado", parent=celda, fontName="Helvetica-Bold", textColor=colors.white),
    }


def _texto(valor, estilo):
    """Convierte un valor a un párrafo (así el texto largo se parte en varias líneas dentro de la celda)."""
    return Paragraph(escape("" if valor is None else str(valor)), estilo)


def _encabezado_del_reporte(titulo, subtitulo, generado, estilos):
    partes = []
    if RUTA_LOGO.exists():
        logo = Image(str(RUTA_LOGO))
        logo._restrictSize(45 * mm, 14 * mm)
        logo.hAlign = "LEFT"
        partes += [logo, Spacer(1, 3 * mm)]
    partes += [Paragraph(escape(titulo), estilos["titulo"]), Spacer(1, 1 * mm),
               Paragraph(escape(subtitulo), estilos["normal"]), Paragraph(escape(generado), estilos["generado"]),
               Spacer(1, 4 * mm)]
    return partes


def _palabra_mas_larga(texto):
    return max((len(palabra) for palabra in str(texto).split()), default=0)


def _anchos_de_columna(encabezados, filas, ancho_disponible):
    """Reparte el ancho entre las columnas según su contenido.

    Cada columna necesita, como mínimo, que su palabra más larga quepa sin partirse (en el encabezado
    o en los datos). Las celdas con texto largo pueden ocupar varias líneas, por eso su ancho tiene tope.
    """
    largos = []
    for numero, encabezado in enumerate(encabezados):
        valores = [f[numero] for f in filas if f[numero] is not None]
        palabra = max([_palabra_mas_larga(encabezado)] + [_palabra_mas_larga(v) for v in valores])
        texto = max([len(str(v)) for v in valores], default=0)
        largos.append(min(max(palabra, texto, 4), LARGO_MAXIMO_PARA_ANCHO) + 1)
    total = sum(largos)
    return [ancho_disponible * largo / total for largo in largos]


def _tabla(encabezados, filas, ancho_disponible, estilos):
    datos = [[_texto(e, estilos["encabezado"]) for e in encabezados]]
    datos += [[_texto(v, estilos["celda"]) for v in fila] for fila in filas]
    tabla = LongTable(datos, colWidths=_anchos_de_columna(encabezados, filas, ancho_disponible), repeatRows=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AZUL_NETTPLUS),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS_FRANJA]),
        ("GRID", (0, 0), (-1, -1), 0.25, GRIS_BORDE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return tabla


class _LienzoConNumeroDePaginas(canvas.Canvas):
    """Lienzo que espera al final para escribir «Página X de Y» (el total se conoce recién al terminar)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._pie_de_pagina(total)
            super().showPage()
        super().save()

    def _pie_de_pagina(self, total):
        ancho, _ = self._pagesize
        self.setFont("Helvetica", 7.5)
        self.setFillColor(GRIS_TEXTO)
        self.drawString(MARGEN, 7 * mm, "Sistema de asistencia NettPlus")
        self.drawRightString(ancho - MARGEN, 7 * mm, f"Página {self._pageNumber} de {total}")
