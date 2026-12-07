# Mapa da cachaça no Brasil

Mapa temático que coloca lado a lado **onde se produz aguardente de cana** (Censo
Agropecuário 2017, IBGE) e **onde a cachaça está registrada** (Anuário da Cachaça 2026,
MAPA), com destaque para Minas Gerais.

![Mapa da cachaça no Brasil](mapa/mapa.png)

O trabalho completo (texto + mapa) está em [`mapa/trabalho.pdf`](mapa/trabalho.pdf).

A pergunta do mapa: a cachaça registrada no Ministério da Agricultura representa a
produção do país? O Censo encontrou 11.028 propriedades rurais produzindo aguardente em
1.481 municípios; o Anuário conta 1.538 estabelecimentos registrados em 844 municípios.

## Fontes

| Dado | Fonte | Uso |
|---|---|---|
| Estabelecimentos e cachaças registradas | *Anuário da Cachaça 2026 – ano de referência 2025*, MAPA/SDA (dados do Sipeagro) | Cor dos estados (Tabela 2) e destaques (Tabelas 1, 3 e 4) |
| Produtores rurais de aguardente | IBGE, Censo Agropecuário 2017, tabela SIDRA 6961 (aguardente de cana; nº de estabelecimentos e produção em mil litros) | Pontos dos municípios |
| População estimada 2024 | IBGE, tabela SIDRA 6579 (mesma base usada pelo Anuário: Portaria IBGE nº 1.041/2024) | Recalcular contagens |
| Limites das UFs | IBGE, API de malhas v3 (qualidade intermediária) | Polígonos |
| Localização dos municípios | IBGE, API de malhas v3, malha municipal (qualidade mínima) | Centroide de cada município |
| Códigos dos municípios | IBGE, API de localidades | Ligar nome → código |

## Estrutura

```
dados/brutos/     PDF do Anuário, texto extraído e respostas das APIs do IBGE
dados/tratados/   camadas prontas: estados, produtores_censo, destaques_anuario (.geojson e .csv)
scripts/          preparar_dados.py (tratamento), estilo_qgis.py (simbologia) e
                  montar_layout.py (projeto do QGIS, layouts e PDF de entrega)
pagina1.txt       texto da página 1 (fontes, procedimentos e interpretação)
mapa/             trabalho.pdf (entrega), mapa-cachaca.qgz (projeto do QGIS) e mapa.png
```

## Procedimentos de extração e preparação

Tudo é feito pelo script `scripts/preparar_dados.py`. As respostas originais de cada
fonte ficam guardadas em `dados/brutos/`, e as camadas prontas em `dados/tratados/`.

### Anuário da Cachaça (MAPA)

1. **Extração do PDF.** O Anuário só é publicado em PDF. O texto foi extraído com
   `pdftotext -raw` (o modo `-layout` desalinha nomes e números da Tabela 1).
2. **Leitura das tabelas.** O script lê, com expressões regulares:
   - Tabela 1: municípios com 10 ou mais estabelecimentos;
   - Tabela 2: densidade cachaceira (habitantes por estabelecimento) das 27 UFs;
   - Tabela 3: os 22 municípios com maior densidade cachaceira;
   - Tabela 4: os 18 municípios com mais cachaças registradas.
3. **Recálculo das contagens por UF.** O número de estabelecimentos por UF só aparece em
   gráfico. Ele foi recalculado como `população 2024 ÷ densidade`. A soma bate com o
   Anuário: 1.538 no Brasil e 564 em Minas Gerais.
4. **Municípios sem contagem direta.** Para os da Tabela 3, `estabelecimentos =
   população ÷ densidade`. Para os que só estão na Tabela 4, `estabelecimentos =
   cachaças registradas ÷ média por estabelecimento`. A coluna `origem_estab` diz qual
   regra foi usada.

### Censo Agropecuário 2017 (IBGE)

5. **Consulta à API do SIDRA.** Os dados não foram copiados de planilha: foram baixados
   da API de agregados do IBGE (`servicodados.ibge.gov.br/api/v3/agregados/6961`),
   que devolve a tabela 6961 do SIDRA em JSON. A consulta pede, para todos os municípios e
   para todas as UFs:
   - o produto "aguardente de cana";
   - duas variáveis: número de estabelecimentos que produziram e quantidade produzida
     (mil litros);
   - o total de todos os tipos de produtor e de todos os tamanhos de propriedade, para não
     contar o mesmo estabelecimento duas vezes.
6. **Limpeza.** O SIDRA usa `X` para valores omitidos por sigilo (poucos produtores no
   município) e `-` para zero. Esses códigos viraram campo vazio, e a coluna `sigilo` marca
   os municípios em que o número de produtores foi omitido. Foram mantidos os
   1.481 municípios com pelo menos um produtor; a soma dá 11.028, igual ao total nacional
   do Censo.

### Base cartográfica e junção

7. **Malhas do IBGE.** Os limites das UFs e dos municípios vieram da API de malhas do IBGE
   (`servicodados.ibge.gov.br/api/v3/malhas`), em GeoJSON.
8. **Junção.** As UFs foram ligadas à malha pelo código da UF. Os municípios do Censo já
   vêm com o código IBGE; os do Anuário foram ligados pelo nome (sem acentos) + UF. Cada
   município recebeu como ponto o centroide do seu maior polígono.

## Atributos e domínios

**estados.geojson** (27 feições, polígonos)

| Atributo | Domínio |
|---|---|
| `uf`, `nome`, `regiao` | texto |
| `populacao_2024` | inteiro |
| `hab_por_estab` | inteiro, de 37.806 (MG) a 4.281.209 (AM); vazio em AP e RR |
| `estabelecimentos` | inteiro, de 0 a 564 |
| `estab_por_100mil_hab` | decimal, de 0 a 2,65 |
| `classe_densidade` | 1 Muito alta (≤ 60 mil hab./estab.) · 2 Alta (60–160 mil) · 3 Média (160–400 mil) · 4 Baixa (> 400 mil) · 5 Sem estabelecimento |
| `censo_produtores_2017` | inteiro, de 0 a 5.512 (MG): produtores rurais do Censo somados por UF |
| `censo_producao_mil_l` | inteiro, mil litros; vazio onde o IBGE omite por sigilo |

**produtores_censo.geojson** (1.481 feições, pontos)

| Atributo | Domínio |
|---|---|
| `municipio`, `uf`, `cod_ibge` | texto |
| `produtores` | inteiro, de 1 a 400 (Barra/BA) |
| `producao_mil_l` | inteiro, mil litros produzidos em 2017; vazio quando omitido por sigilo |
| `sigilo` | verdadeiro quando o IBGE omitiu o nº de produtores |

**destaques_anuario.geojson** (38 feições, pontos)

| Atributo | Domínio |
|---|---|
| `municipio`, `uf`, `cod_ibge` | texto |
| `estabelecimentos` | inteiro, de 1 a 27 |
| `hab_por_estab` | inteiro |
| `ranking_densidade` | 1–22 (Tabela 3) ou vazio |
| `cachacas_registradas`, `ranking_cachacas` | Tabela 4 ou vazio |
| `tabelas` | em quais tabelas do Anuário o município aparece (T1, T3, T4) |
| `origem_estab` | regra usada para obter `estabelecimentos` |

## Limitações

- **As fontes têm anos e definições diferentes.** O Censo é de 2017 e conta propriedades
  rurais que produziram aguardente de cana, com ou sem registro; o Anuário é de 2025 e
  conta estabelecimentos registrados como produtores de cachaça. Por isso as duas camadas
  ficam lado a lado e não se divide uma pela outra: o mapa mostra contraste e tendência,
  não uma taxa de formalização. Entre 2018 e 2025 os registros cresceram 61,7%.
- O Censo cobre só propriedades rurais: destilarias urbanas e industriais ficam de fora,
  o que explica São Paulo aparecer baixo nessa camada.
- O Anuário só conta estabelecimentos **registrados** no MAPA; alambiques sem registro
  aparecem apenas na camada do Censo.
- O Anuário não publica a lista completa de municípios (são 844 com ao menos um
  estabelecimento). A camada de destaques tem só os 38 que aparecem nas tabelas; por isso os
  pontos do mapa principal vêm do Censo, que cobre todos os municípios.
- Os pontos ficam no centroide do município, não na sede urbana.
- Coqueiral/MG dá 12 estabelecimentos pela Tabela 4 (89 ÷ 7,4), mas não aparece na
  Tabela 1 (10 ou mais). Provavelmente a média da Tabela 4 considera só os estabelecimentos
  com produto registrado. Esse valor deve ser tratado como estimativa.

## Como reproduzir

```powershell
python scripts/preparar_dados.py
& "C:\Program Files\QGIS 3.44.15\bin\python-qgis-ltr.bat" scripts/montar_layout.py
```

O primeiro comando baixa e trata os dados; o segundo monta o projeto do QGIS e gera
`mapa/trabalho.pdf`. Para só carregar as camadas num QGIS aberto: Complementos > Terminal
Python > Mostrar editor > abrir `scripts/estilo_qgis.py` > Executar.
