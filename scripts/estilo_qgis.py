"""Carrega as camadas do mapa da cachaça no QGIS e aplica a simbologia.

Pode ser executado no Terminal Python do QGIS ou chamado por montar_layout.py.
"""
from pathlib import Path

from qgis.core import (
    QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsDataDefinedSizeLegend, QgsFillSymbol,
    QgsMarkerSymbol, QgsPalLayerSettings, QgsProject, QgsProperty, QgsReferencedRectangle,
    QgsRendererCategory, QgsSizeScaleTransformer, QgsTextBufferSettings, QgsTextFormat,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor, QFont

try:
    PASTA = Path(__file__).resolve().parent.parent
except NameError:
    PASTA = Path.home() / "Documents" / "bancos-geograficos" / "mapa-cachaca"
DADOS = PASTA / "dados" / "tratados"

projeto = QgsProject.instance()
# SIRGAS 2000 / Brazil Polyconic: projeção usada pelo IBGE nos mapas do Brasil
projeto.setCrs(QgsCoordinateReferenceSystem("EPSG:5880"))

# ------------------------------------------------------------------ Estados
estados = QgsVectorLayer(str(DADOS / "estados.geojson"), "Estabelecimentos registrados por UF (MAPA, 2025)", "ogr")

CORES = {  # do âmbar escuro (mais cachaça por habitante) ao claro
    "1 - Muito alta (até 60 mil hab.)": "#8c4a0b",
    "2 - Alta (60 a 160 mil hab.)": "#c97a1c",
    "3 - Média (160 a 400 mil hab.)": "#e8b45a",
    "4 - Baixa (mais de 400 mil hab.)": "#f6e2b3",
    "5 - Sem estabelecimento registrado": "#e3e1dc",
}
categorias = []
for valor, cor in CORES.items():
    simb = QgsFillSymbol.createSimple({"color": cor, "outline_color": "#ffffff",
                                       "outline_width": "0.3"})
    rotulo = valor.split(" - ", 1)[1]
    categorias.append(QgsRendererCategory(valor, simb, rotulo))
estados.setRenderer(QgsCategorizedSymbolRenderer("classe_densidade", categorias))

rot_uf = QgsPalLayerSettings()
# sigla e nº de estabelecimentos registrados (Anuário 2025) em cada estado
rot_uf.isExpression = True
rot_uf.fieldName = "\"uf\" || '\\n' || \"estabelecimentos\""
fmt = QgsTextFormat()
fmt.setFont(QFont("Arial"))
fmt.setSize(7)
fmt.setColor(QColor("#5a4a3a"))
buf_uf = QgsTextBufferSettings()
buf_uf.setEnabled(True)
buf_uf.setSize(0.6)
buf_uf.setColor(QColor("#ffffff"))
fmt.setBuffer(buf_uf)
rot_uf.setFormat(fmt)
estados.setLabeling(QgsVectorLayerSimpleLabeling(rot_uf))
estados.setLabelsEnabled(True)
projeto.addMapLayer(estados)

# ------------------------------------------------------------------ Produtores (Censo 2017)
produtores = QgsVectorLayer(str(DADOS / "produtores_censo.geojson"),
                            "Produtores rurais de aguardente (IBGE, 2017)", "ogr")
ponto = QgsMarkerSymbol.createSimple({"name": "circle", "color": "22,82,92,150",
                                      "outline_color": "255,255,255,220", "outline_width": "0.2"})
# círculo proporcional: área proporcional ao nº de produtores (1 -> 0,8 mm; 400 -> 8 mm)
tamanho = QgsProperty.fromField("produtores")
tamanho.setTransformer(QgsSizeScaleTransformer(QgsSizeScaleTransformer.Area, 1, 400, 0.8, 8, 0.8, 0.5))
ponto.setDataDefinedSize(tamanho)
produtores.renderer().setSymbol(ponto)
legenda_tamanho = QgsDataDefinedSizeLegend()
legenda_tamanho.setLegendType(QgsDataDefinedSizeLegend.LegendSeparated)
legenda_tamanho.setClasses([QgsDataDefinedSizeLegend.SizeClass(v, str(v)) for v in (25, 150, 400)])
legenda_tamanho.setTitle("produtores por município")
produtores.renderer().setDataDefinedSizeLegend(legenda_tamanho)

rot_p = QgsPalLayerSettings()
rot_p.isExpression = True
rot_p.fieldName = "\"municipio\" || ' (' || \"produtores\" || ')'"
# rótulo só nos municípios com 150 ou mais produtores
rot_p.dataDefinedProperties().setProperty(
    QgsPalLayerSettings.Show, QgsProperty.fromExpression('"produtores" >= 150'))
fmt_p = QgsTextFormat()
fmt_p.setFont(QFont("Arial"))
fmt_p.setSize(7)
fmt_p.setColor(QColor("#0f3a41"))
buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setSize(0.8)
buf.setColor(QColor("#ffffff"))
fmt_p.setBuffer(buf)
rot_p.setFormat(fmt_p)
produtores.setLabeling(QgsVectorLayerSimpleLabeling(rot_p))
produtores.setLabelsEnabled(True)
projeto.addMapLayer(produtores)

# ------------------------------------------------------------------ Destaques do Anuário (opcional)
# camada de consulta, carregada desligada
destaques = QgsVectorLayer(str(DADOS / "destaques_anuario.geojson"),
                           "Destaques do Anuário (MAPA, 2025)", "ogr")
projeto.addMapLayer(destaques)
projeto.layerTreeRoot().findLayer(destaques.id()).setItemVisibilityChecked(False)

# extensão do Brasil na projeção do projeto
para_projeto = QgsCoordinateTransform(estados.crs(), projeto.crs(), projeto)
EXTENSAO_BRASIL = para_projeto.transformBoundingBox(estados.extent())
# vista inicial do projeto
projeto.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(EXTENSAO_BRASIL, projeto.crs()))
try:  # "iface" só existe na interface do QGIS
    iface.mapCanvas().setExtent(EXTENSAO_BRASIL)
    iface.mapCanvas().refresh()
except NameError:
    pass
print("Camadas carregadas.")
