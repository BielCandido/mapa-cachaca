"""Monta o projeto do QGIS com os layouts e exporta o PDF de entrega.

Executado com o Python do QGIS:
  "C:\\Program Files\\QGIS 3.44.15\\bin\\python-qgis-ltr.bat" scripts\\montar_layout.py

Gera:
  mapa/trabalho.pdf       arquivo de entrega: página 1 (texto) + página 2 (mapa)
  mapa/mapa-cachaca.qgz   projeto do QGIS
  mapa/mapa.png           imagem do mapa, usada no README
"""
import sys
from pathlib import Path

from qgis.core import QgsApplication

PASTA = Path(__file__).resolve().parent.parent
SAIDA = PASTA / "mapa"

app = QgsApplication([], False)
app.initQgis()

from qgis.core import Qgis
from qgis.core import (
    QgsCoordinateTransform, QgsFeatureRequest, QgsFillSymbol, QgsLayoutExporter,
    QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemMapOverview,
    QgsLayoutItemPage, QgsLayoutItemPicture, QgsLayoutItemScaleBar, QgsLayoutPoint,
    QgsLayoutSize, QgsLegendStyle, QgsPrintLayout, QgsProject, QgsRectangle,
    QgsScaleBarSettings, QgsTextFormat, QgsUnitTypes,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

# carrega as camadas com a simbologia definida em estilo_qgis.py
estilo = PASTA / "scripts" / "estilo_qgis.py"
ns = {"__file__": str(estilo), "__name__": "estilo"}
exec(compile(estilo.read_text(encoding="utf-8"), str(estilo), "exec"), ns)
projeto = QgsProject.instance()
estados, produtores, destaques = ns["estados"], ns["produtores"], ns["destaques"]

MM = QgsUnitTypes.LayoutMillimeters
CAFE = QColor("#3d2b1f")
CINZA = QColor("#5a4a3a")


def caixa(item, x, y, w, h):
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))


def texto(layout, conteudo, x, y, w, h, tamanho, negrito=False, cor=CAFE, alinhar=Qt.AlignLeft):
    rot = QgsLayoutItemLabel(layout)
    rot.setText(conteudo)
    fmt = QgsTextFormat()
    fonte = QFont("Arial")
    fonte.setBold(negrito)
    fmt.setFont(fonte)
    fmt.setSize(tamanho)
    fmt.setColor(cor)
    rot.setTextFormat(fmt)
    rot.setHAlign(alinhar)
    layout.addLayoutItem(rot)
    caixa(rot, x, y, w, h)
    return rot


layout = QgsPrintLayout(projeto)
layout.initializeDefaults()
layout.setName("Mapa")
layout.pageCollection().page(0).setPageSize("A4", QgsLayoutItemPage.Landscape)  # 297 x 210 mm

# ------------------------------------------------------------- título
texto(layout, "A cachaça no Brasil: onde se produz e onde se registra",
      10, 7, 277, 10, 17, negrito=True)
texto(layout, "Produtores rurais de aguardente de cana por município (IBGE, 2017) e "
              "estabelecimentos registrados no Ministério da Agricultura por estado (MAPA, 2025)",
      10, 16.5, 277, 6, 8.5, cor=CINZA)

# ------------------------------------------------------------- mapa principal
principal = QgsLayoutItemMap(layout)
principal.setFrameEnabled(False)
principal.setBackgroundEnabled(False)
layout.addLayoutItem(principal)
caixa(principal, 8, 24, 182, 172)
ext = QgsRectangle(ns["EXTENSAO_BRASIL"])
ext.grow(80_000)
principal.zoomToExtent(ext)

# ------------------------------------------------------------- quadro de Minas Gerais
mg = next(estados.getFeatures(QgsFeatureRequest().setFilterExpression("\"uf\" = 'MG'")))
para_projeto = QgsCoordinateTransform(estados.crs(), projeto.crs(), projeto)
ext_mg = para_projeto.transformBoundingBox(mg.geometry().boundingBox())
ext_mg.grow(40_000)

quadro = QgsLayoutItemMap(layout)
quadro.setFrameEnabled(True)
quadro.setFrameStrokeColor(CINZA)
quadro.setBackgroundColor(QColor("#fbf8f2"))
layout.addLayoutItem(quadro)
caixa(quadro, 197, 120, 90, 70)
quadro.zoomToExtent(ext_mg)
quadro.setLayers([produtores, estados])
quadro.setKeepLayerSet(True)
titulo_mg = texto(layout, "Destaque: Minas Gerais", 197, 114.5, 90, 5, 8, negrito=True)

visao = QgsLayoutItemMapOverview("Minas Gerais", principal)
visao.setLinkedMap(quadro)
visao.setFrameSymbol(QgsFillSymbol.createSimple(
    {"color": "0,0,0,0", "outline_color": "#3d2b1f", "outline_width": "0.4", "outline_style": "dash"}))
principal.overviews().addOverview(visao)

# ------------------------------------------------------------- legenda
legenda = QgsLayoutItemLegend(layout)
legenda.setLinkedMap(principal)
legenda.setAutoUpdateModel(False)
raiz = legenda.model().rootGroup()
for no in list(raiz.findLayers()):
    if no.layerId() == destaques.id():
        raiz.removeChildNode(no)
raiz.findLayer(produtores.id()).setCustomProperty(
    "legend/title-label", "Produtores rurais de aguardente\n(IBGE, Censo Agropecuário 2017)")
raiz.findLayer(estados.id()).setCustomProperty(
    "legend/title-label", "Estabelecimentos registrados (MAPA, 2025)\n"
                          "habitantes por estabelecimento: quanto\nmenor, mais concentrado")
legenda.setTitle("")
for estilo_leg, tam, negr in ((QgsLegendStyle.Subgroup, 8.5, True), (QgsLegendStyle.SymbolLabel, 7.5, False)):
    fmt = QgsTextFormat()
    f = QFont("Arial")
    f.setBold(negr)
    fmt.setFont(f)
    fmt.setSize(tam)
    fmt.setColor(CAFE)
    legenda.rstyle(estilo_leg).setTextFormat(fmt)
legenda.setSymbolWidth(6)
legenda.setSymbolHeight(4)
legenda.setBackgroundEnabled(False)
layout.addLayoutItem(legenda)
legenda.attemptMove(QgsLayoutPoint(197, 26, MM))
legenda.adjustBoxSize()

# nota e quadro de Minas Gerais abaixo da legenda
layout.refresh()
legenda.refresh()
legenda.adjustBoxSize()
altura = legenda.sizeWithUnits().height()
if altura < 40:  # legenda ainda não medida
    altura = 88
y = 26 + altura + 1
texto(layout, "Número em cada estado: estabelecimentos registrados (2025).",
      197, y, 90, 5, 6.5, cor=CINZA)
titulo_mg.attemptMove(QgsLayoutPoint(197, y + 7, MM))
caixa(quadro, 197, y + 12.5, 90, 192 - (y + 12.5))
quadro.zoomToExtent(ext_mg)

# ------------------------------------------------------------- escala e norte
escala = QgsLayoutItemScaleBar(layout)
escala.setStyle("Single Box")
escala.setLinkedMap(principal)
escala.applyDefaultSize(QgsUnitTypes.DistanceKilometers)
escala.setUnitLabel("km")
escala.setNumberOfSegments(2)
escala.setNumberOfSegmentsLeft(0)
escala.setUnitsPerSegment(250)
escala.setSegmentSizeMode(QgsScaleBarSettings.SegmentSizeFixed)
fmt_esc = QgsTextFormat()
fmt_esc.setFont(QFont("Arial"))
fmt_esc.setSize(7)
fmt_esc.setColor(CAFE)
escala.setTextFormat(fmt_esc)
layout.addLayoutItem(escala)
escala.attemptMove(QgsLayoutPoint(14, 182, MM))
escala.update()

norte = QgsLayoutItemPicture(layout)
norte.setPicturePath(str(Path(QgsApplication.pkgDataPath()) / "svg" / "arrows" / "NorthArrow_02.svg"))
norte.setLinkedMap(principal)
norte.setNorthMode(QgsLayoutItemPicture.GridNorth)
layout.addLayoutItem(norte)
caixa(norte, 172, 28, 12, 15)

# ------------------------------------------------------------- rodapé
texto(layout,
      "Fontes: IBGE, Censo Agropecuário 2017 (SIDRA, tabela 6961); MAPA, Anuário da Cachaça 2026 "
      "(ano de referência 2025); IBGE, malhas territoriais e estimativa de população 2024. "
      "Projeção: SIRGAS 2000 / Brazil Polyconic.\n"
      "As fontes têm anos e definições diferentes (o Censo conta propriedades rurais que produziram "
      "aguardente, com ou sem registro; o Anuário conta estabelecimentos registrados): o mapa mostra "
      "contraste e tendência, não valores comparáveis um a um.",
      10, 197, 277, 10, 6.5, cor=CINZA)

projeto.layoutManager().addLayout(layout)

# ------------------------------------------------------------- página 1 (texto)
# texto lido de pagina1.txt ("===" divide as duas colunas)
import html as _html
import re as _re


def para_html(linhas):
    partes, lista = [], []

    def fecha_lista():
        if lista:
            partes.append("<ul style='margin:0 0 5px 0; padding-left:14px'>" +
                          "".join(f"<li style='margin-bottom:2px'>{i}</li>" for i in lista) + "</ul>")
            lista.clear()

    paragrafo = []

    def fecha_paragrafo():
        if paragrafo:
            partes.append(f"<p style='margin:0 0 8px 0'>{' '.join(paragrafo)}</p>")
            paragrafo.clear()

    for bruta in linhas:
        linha = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _html.escape(bruta.strip(), quote=False))
        if not linha:
            fecha_paragrafo(); fecha_lista()
        elif linha.startswith("### "):
            fecha_paragrafo(); fecha_lista()
            partes.append(f"<p style='margin:10px 0 5px 0; font-size:12.5pt; font-weight:bold; "
                          f"color:#8c4a0b'>{linha[4:]}</p>")
        elif linha.startswith("- "):
            fecha_paragrafo(); lista.append(linha[2:])
        else:
            fecha_lista(); paragrafo.append(linha)
    fecha_paragrafo(); fecha_lista()
    return ("<div style='font-family:Arial, Helvetica, sans-serif; font-size:10pt; line-height:1.4; color:#3d2b1f; "
            "text-align:justify'>" + "".join(partes) + "</div>")


bruto = (PASTA / "pagina1.txt").read_text(encoding="utf-8").splitlines()
titulo = next(l[2:] for l in bruto if l.startswith("# "))
subtitulo = next((l[3:] for l in bruto if l.startswith("## ")), "")
corpo = [l for l in bruto if not l.startswith(("# ", "## "))]
corte = corpo.index("===") if "===" in corpo else len(corpo)
colunas = [corpo[:corte], corpo[corte + 1:]]

texto_layout = QgsPrintLayout(projeto)
texto_layout.initializeDefaults()
texto_layout.setName("Texto")
texto_layout.pageCollection().page(0).setPageSize("A4", QgsLayoutItemPage.Landscape)
texto(texto_layout, titulo, 10, 7, 277, 10, 17, negrito=True)
texto(texto_layout, subtitulo, 10, 16.5, 277, 6, 8.5, cor=CINZA)
for i, col in enumerate(colunas):
    rot = QgsLayoutItemLabel(texto_layout)
    rot.setMode(QgsLayoutItemLabel.ModeHtml)
    fmt_corpo = QgsTextFormat()
    fmt_corpo.setFont(QFont("Arial"))
    fmt_corpo.setSize(10)
    fmt_corpo.setColor(CAFE)
    rot.setTextFormat(fmt_corpo)
    rot.setText(para_html(col))
    texto_layout.addLayoutItem(rot)
    caixa(rot, 10 + i * 143, 25, 134, 178)
projeto.layoutManager().addLayout(texto_layout)

# ------------------------------------------------------------- saída
SAIDA.mkdir(exist_ok=True)
img = QgsLayoutExporter.ImageExportSettings()
img.dpi = 110
r1 = QgsLayoutExporter(layout).exportToImage(str(SAIDA / "mapa.png"), img)

# PDF de entrega: página 1 (texto) + página 2 (mapa)
from qgis.PyQt.QtCore import QMarginsF
from qgis.PyQt.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

escritor = QPdfWriter(str(SAIDA / "trabalho.pdf"))
escritor.setResolution(300)
escritor.setTitle(titulo)
escritor.setCreator("")
escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Landscape,
                                   QMarginsF(0, 0, 0, 0)))
pintor = QPainter(escritor)
for n, lay in enumerate((texto_layout, layout)):
    if n:
        escritor.newPage()
    QgsLayoutExporter(lay).renderPage(pintor, 0)
pintor.end()

# caminhos relativos
projeto.setFilePathStorage(Qgis.FilePathType.Relative)
ok = projeto.write(str(SAIDA / "mapa-cachaca.qgz"))
print("mapa.png:", r1 == QgsLayoutExporter.Success, "| trabalho.pdf: gerado | projeto:", ok)
app.exitQgis()
sys.exit(0 if ok else 1)
