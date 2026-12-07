"""Prepara as camadas do mapa da cachaça a partir de duas fontes oficiais:
  - Anuário da Cachaça 2026, ano de referência 2025 (MAPA): estabelecimentos registrados;
  - Censo Agropecuário 2017 (IBGE, SIDRA 6961): propriedades rurais que produziram
    aguardente de cana, com ou sem registro.

Entradas:
  dados/brutos/anuario-raw.txt  texto do PDF, gerado com:
      pdftotext -raw -enc UTF-8 dados/brutos/anuario-da-cachaca-2026.pdf dados/brutos/anuario-raw.txt

Saídas (em dados/tratados):
  estados.geojson             polígonos das UFs: registros (Anuário 2025) e produtores (Censo 2017)
  produtores_censo.geojson    pontos dos municípios com produção de aguardente (Censo 2017)
  destaques_anuario.geojson   pontos dos municípios citados nas tabelas do Anuário (2025)
  *.csv                       as mesmas tabelas, sem geometria

Uso: python scripts/preparar_dados.py   (a partir da pasta do trabalho)
"""
import csv
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados" / "brutos"
TRATADOS = RAIZ / "dados" / "tratados"
IBGE = "https://servicodados.ibge.gov.br/api"

UFS = {
    "Acre": "AC", "Alagoas": "AL", "Amapá": "AP", "Amazonas": "AM", "Bahia": "BA",
    "Ceará": "CE", "Distrito Federal": "DF", "Espírito Santo": "ES", "Goiás": "GO",
    "Maranhão": "MA", "Mato Grosso": "MT", "Mato Groso": "MT", "Mato Grosso do Sul": "MS",
    "Minas Gerais": "MG", "Pará": "PA", "Paraíba": "PB", "Paraná": "PR",
    "Pernambuco": "PE", "Piauí": "PI", "Rio de Janeiro": "RJ",
    "Rio Grande do Norte": "RN", "Rio Grande do Sul": "RS", "Rondônia": "RO",
    "Roraima": "RR", "Santa Catarina": "SC", "São Paulo": "SP", "Sergipe": "SE",
    "Tocantins": "TO",
}


def baixar(url, cache):
    """Baixa um JSON do IBGE, guardando uma cópia em dados/brutos."""
    arq = BRUTOS / cache
    if not arq.exists():
        arq.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            arq.write_bytes(r.read())
    return json.loads(arq.read_text(encoding="utf-8"))


def numero(txt):
    return int(txt.replace(".", ""))


def decimal(txt):
    return None if txt.strip() == "-" else float(txt.replace(",", "."))


def chave(nome):
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def trecho(texto, inicio, fim):
    i = texto.index(inicio)
    return texto[i:texto.index(fim, i)]


# ---------------------------------------------------------------- Anuário
texto = (BRUTOS / "anuario-raw.txt").read_text(encoding="utf-8")

# Tabela 2: densidade cachaceira por UF (habitantes por estabelecimento)
densidade_uf = {}
for nome, valor in re.findall(r"^\d+ ([A-ZÁ-Ú][^\d\n]+?) ([\d.]+|-)$",
                              trecho(texto, "Tabela 2:", "• O estado em que"), re.M):
    densidade_uf[UFS[nome.strip()]] = None if valor == "-" else numero(valor)
assert len(densidade_uf) == 27, densidade_uf

cidades = {}  # (municipio, uf) -> atributos


def cidade(nome, uf):
    return cidades.setdefault((nome.strip(), uf), {"municipio": nome.strip(), "uf": uf})


# Tabela 1: municípios com 10 ou mais estabelecimentos
for nome, uf, total, _ in re.findall(r"^(.+?) / ([A-Z]{2}) (\d+) ([\d,]+|-)$",
                                     trecho(texto, "Tabela 1:", "• Em 844"), re.M):
    cidade(nome, uf)["estabelecimentos"] = int(total)

# Tabela 3: densidade cachaceira por município
for pos, nome, uf, dens in re.findall(r"^(\d+) (.+?) / ([A-Z]{2}) ([\d.]+)$",
                                      trecho(texto, "Tabela 3:", "• A tabela demonstra"), re.M):
    c = cidade(nome, uf)
    c["hab_por_estab"] = numero(dens)
    c["ranking_densidade"] = int(pos)

# Tabela 4: municípios com mais cachaças registradas (há um nome quebrado em 3 linhas)
t4 = trecho(texto, "Tabela 4:", "• Salinas/MG segue")
t4 = t4.replace("Cruz do Espírito\nSanto/PB\n", "Cruz do Espírito Santo/PB ")
for pos, nome, uf, total, media, _ in re.findall(
        r"^(\d+)\s+(.+?)/([A-Z]{2}) (\d+) ([\d,]+) ([\d,]+|-)$", t4, re.M):
    c = cidade(nome, uf)
    c["cachacas_registradas"] = int(total)
    c["cachacas_por_estab"] = decimal(media)
    c["ranking_cachacas"] = int(pos)

# ---------------------------------------------------------------- IBGE
# População estimada 2024 (tabela SIDRA 6579), a mesma base usada pelo Anuário
# (Portaria IBGE nº 1.041/2024).
def populacao(nivel):
    dados = baixar(f"{IBGE}/v3/agregados/6579/periodos/2024/variaveis/9324?localidades={nivel}[all]",
                   f"ibge_populacao_2024_{nivel}.json")
    return {s["localidade"]["id"]: int(s["serie"]["2024"])
            for s in dados[0]["resultados"][0]["series"] if s["serie"]["2024"].isdigit()}


pop_uf = populacao("N3")
pop_mun = populacao("N6")

ufs_ibge = baixar(f"{IBGE}/v1/localidades/estados", "ibge_ufs.json")
uf_info = {u["sigla"]: u for u in ufs_ibge}

municipios = baixar(f"{IBGE}/v1/localidades/municipios", "ibge_municipios.json")
cod_mun = {}
for m in municipios:
    if m.get("microrregiao"):
        uf = m["microrregiao"]["mesorregiao"]["UF"]["sigla"]
    else:
        uf = m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]
    cod_mun[(chave(m["nome"]), uf)] = str(m["id"])

malha_uf = baixar(f"{IBGE}/v3/malhas/paises/BR?intrarregiao=UF&formato=application/vnd.geo+json"
                  "&qualidade=intermediaria", "ibge_malha_uf.geojson")
malha_mun = baixar(f"{IBGE}/v3/malhas/paises/BR?intrarregiao=municipio&formato=application/vnd.geo+json"
                   "&qualidade=minima", "ibge_malha_municipios.geojson")
nome_mun = {}
for m in municipios:
    sigla = (m["microrregiao"]["mesorregiao"]["UF"]["sigla"] if m.get("microrregiao")
             else m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"])
    nome_mun[str(m["id"])] = (m["nome"], sigla)


def centroide(geom):
    """Centroide do maior polígono do município (fórmula da área com sinal)."""
    partes = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    anel = max((p[0] for p in partes), key=len)
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(anel, anel[1:]):
        c = x1 * y2 - x2 * y1
        a += c
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
    return [round(cx / (3 * a), 5), round(cy / (3 * a), 5)]


pos_mun = {f["properties"]["codarea"]: centroide(f["geometry"]) for f in malha_mun["features"]}

# Censo Agropecuário 2017, tabela 6961: aguardente de cana (111701), tipologia Total (46302),
# grupos de área Total (110085). Variáveis: 10098 nº de estabelecimentos, 10094 produção (mil L).
# "X" = valor omitido pelo IBGE para não identificar o informante (poucos produtores).
CENSO = (f"{IBGE}/v3/agregados/6961/periodos/2017/variaveis/10098|10094?localidades={{}}[all]"
         "&classificacao=12528[111701]|829[46302]|220[110085]")


def censo(nivel):
    dados = baixar(CENSO.format(nivel), f"ibge_censoagro2017_aguardente_{nivel}.json")
    out = {}
    for var in dados:
        for s in var["resultados"][0]["series"]:
            out.setdefault(s["localidade"]["id"], {})[var["id"]] = s["serie"]["2017"]
    return out


def valor_censo(txt):
    return int(txt) if txt.isdigit() else None   # "-" = zero, "X" = sigilo


censo_uf = censo("N3")
censo_mun = censo("N6")

# ---------------------------------------------------------------- Estados
# Classes de densidade cachaceira (habitantes por estabelecimento; menor = mais cachaça)
CLASSES = [
    (60_000, "1 - Muito alta (até 60 mil hab.)"),
    (160_000, "2 - Alta (60 a 160 mil hab.)"),
    (400_000, "3 - Média (160 a 400 mil hab.)"),
    (float("inf"), "4 - Baixa (mais de 400 mil hab.)"),
]


def classe(dens):
    if dens is None:
        return "5 - Sem estabelecimento registrado"
    return next(nome for limite, nome in CLASSES if dens <= limite)


estados = []
for f in malha_uf["features"]:
    cod = f["properties"]["codarea"]
    sigla = next(s for s, u in uf_info.items() if str(u["id"]) == cod)
    dens = densidade_uf[sigla]
    pop = pop_uf[cod]
    estab = round(pop / dens) if dens else 0
    props = {
        "cod_ibge": cod,
        "uf": sigla,
        "nome": uf_info[sigla]["nome"],
        "regiao": uf_info[sigla]["regiao"]["nome"],
        "populacao_2024": pop,
        "hab_por_estab": dens,
        "estab_por_100mil_hab": round(estab / pop * 100_000, 2),
        "estabelecimentos": estab,
        "classe_densidade": classe(dens),
        "censo_produtores_2017": valor_censo(censo_uf[cod]["10098"]) or 0,
        "censo_producao_mil_l": valor_censo(censo_uf[cod]["10094"]),
    }
    f["properties"] = props
    estados.append(props)

total = sum(e["estabelecimentos"] for e in estados)
mg = next(e for e in estados if e["uf"] == "MG")
print(f"Estabelecimentos recalculados: Brasil {total} (Anuário: 1.538), MG {mg['estabelecimentos']} (Anuário: 564)")

# ---------------------------------------------------------------- Produtores (Censo)
produtores = []
for cod, v in censo_mun.items():
    n = v["10098"]
    if n in ("-", "0", "..."):
        continue
    nome, sigla = nome_mun[cod]
    produtores.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": pos_mun[cod]},
                       "properties": {
                           "cod_ibge": cod, "municipio": nome, "uf": sigla,
                           "produtores": valor_censo(n),
                           "sigilo": n == "X",
                           "producao_mil_l": valor_censo(v["10094"]),
                       }})
soma = sum(p["properties"]["produtores"] or 0 for p in produtores)
sig = sum(p["properties"]["sigilo"] for p in produtores)
print(f"Censo 2017: {len(produtores)} municípios com produção ({sig} com sigilo), "
      f"{soma} produtores nos municípios com valor publicado")

# ---------------------------------------------------------------- Cidades
pontos = []
for c in cidades.values():
    cod = cod_mun[(chave(c["municipio"]), c["uf"])]
    c["cod_ibge"] = cod
    c["populacao_2024"] = pop_mun[cod]
    c["tabelas"] = ",".join(t for t, k in (("T1", "estabelecimentos"), ("T3", "ranking_densidade"),
                                            ("T4", "ranking_cachacas")) if k in c)
    c["origem_estab"] = ("informado (T1)" if "estabelecimentos" in c else
                         "população ÷ densidade (T3)" if "hab_por_estab" in c else
                         "cachaças ÷ média (T4)")
    if "estabelecimentos" not in c and "hab_por_estab" in c:
        # Tabela 3 só traz a densidade: estabelecimentos = população / densidade
        c["estabelecimentos"] = round(c["populacao_2024"] / c["hab_por_estab"])
    if "hab_por_estab" not in c and c.get("estabelecimentos"):
        c["hab_por_estab"] = round(c["populacao_2024"] / c["estabelecimentos"])
    if "estabelecimentos" not in c and c.get("cachacas_por_estab"):
        # Tabela 4 só traz cachaças e média por estabelecimento
        c["estabelecimentos"] = round(c["cachacas_registradas"] / c["cachacas_por_estab"])
        c["hab_por_estab"] = round(c["populacao_2024"] / c["estabelecimentos"])
    pontos.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": pos_mun[cod]},
                   "properties": c})

# ---------------------------------------------------------------- Saída
TRATADOS.mkdir(parents=True, exist_ok=True)
(TRATADOS / "estados.geojson").write_text(json.dumps(malha_uf, ensure_ascii=False), encoding="utf-8")
for nome, feats in (("destaques_anuario", pontos), ("produtores_censo", produtores)):
    (TRATADOS / f"{nome}.geojson").write_text(json.dumps(
        {"type": "FeatureCollection", "features": feats}, ensure_ascii=False), encoding="utf-8")

CAMPOS_CID = ["cod_ibge", "municipio", "uf", "populacao_2024", "estabelecimentos", "hab_por_estab",
              "ranking_densidade", "cachacas_registradas", "cachacas_por_estab", "ranking_cachacas", "tabelas", "origem_estab"]
for nome, linhas, campos in (("estados", sorted(estados, key=lambda e: e["hab_por_estab"] or 1e12),
                              list(estados[0])),
                             ("destaques_anuario", sorted((p["properties"] for p in pontos),
                                                key=lambda c: -c["estabelecimentos"]), CAMPOS_CID),
                             ("produtores_censo", sorted((p["properties"] for p in produtores),
                                                key=lambda c: -(c["produtores"] or 0)),
                              list(produtores[0]["properties"]))):
    with open(TRATADOS / f"{nome}.csv", "w", newline="", encoding="utf-8-sig") as arq:
        w = csv.DictWriter(arq, campos, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)

print(f"{len(estados)} estados, {len(produtores)} municípios do Censo e {len(pontos)} destaques "
      f"do Anuário gravados em {TRATADOS}")
