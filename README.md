# 🦟 Dengue em Rondônia

Casos semanais de dengue (e chikungunya) nos 52 municípios de Rondônia, com incidência por 100 mil, nível de alerta do InfoDengue, tendência, mapa e uma previsão de 1 a 4 semanas cujo erro é medido contra métodos simples. Atualizado toda semana por GitHub Actions, sem servidor.

[![CI](https://github.com/gabcrrstt/dengue-ro/actions/workflows/ci.yml/badge.svg)](https://github.com/gabcrrstt/dengue-ro/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.x-F7931E?logo=scikitlearn&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-2dd4bf)

**🔗 Demo: https://gabcrrstt.github.io/dengue-ro/**

<p>
  <img src="docs/screenshot-desktop.png" alt="Painel no desktop: mapa por nível de alerta e lista de municípios" width="62%">
  <img src="docs/screenshot-mobile.png" alt="Painel no celular" width="25%">
</p>

> **Informação, não orientação médica.** Projeto de portfólio sobre dados públicos; não serve para diagnóstico nem para decidir tratamento. Em caso de sintomas, procure uma unidade de saúde. Fontes oficiais: [Ministério da Saúde · dengue](https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/d/dengue), [chikungunya](https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/c/chikungunya), [painel de arboviroses](https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/a/aedes-aegypti/monitoramento-das-arboviroses) e [Agevisa-RO](https://www.rondonia.ro.gov.br/agevisa/).

## 📌 Sobre

O InfoDengue (Fiocruz e FGV) publica uma API com casos estimados e nível de alerta por município e semana epidemiológica, mas ela devolve uma cidade por vez e em JSON cru. Este projeto junta as 52 cidades de Rondônia numa página leve que abre bem no celular e acrescenta uma previsão de curto prazo, sempre mostrando o quanto ela erra.

## ✨ Funcionalidades

- Por município: casos da semana atual, incidência por 100 mil, nível de alerta (verde a vermelho), tendência (3 semanas contra as 3 anteriores) e série das últimas 52 semanas.
- Mapa do estado colorido pelo nível de alerta, com busca e ordenação da lista.
- Dengue e chikungunya (a previsão cobre só a dengue).
- Previsão de 1 a 4 semanas com faixa de 10% a 90%, e tabela de erro do modelo contra duas referências.
- Falha de fonte: a série anterior é mantida e o município aparece marcado como desatualizado; sem nenhum dado, nada é publicado.

## 🧪 Como a previsão é avaliada

Modelo: `HistGradientBoostingRegressor` (scikit-learn), um só modelo para todas as cidades com o horizonte `h` como atributo. Atributos, todos conhecidos na semana de origem: incidência (log) com 0 a 5 semanas de atraso, médias de 8 e 12 semanas, a incidência da mesma época do ano anterior, temperatura e umidade já observadas, nível de alerta, Rt, época do ano e população. O alvo é a incidência em `t+h`.

Teste em temporadas não vistas: para 2023, 2024 e 2025, treina só com alvos anteriores a 1º de janeiro do ano e prevê o ano inteiro. Referências: **persistência** (repete a última semana) e **sazonal ingênua** (repete a mesma semana do ano anterior). Erro absoluto médio por município e semana, 2023 a 2025, medido na rodada de 24/12/2026 (8.164 previsões por horizonte):

| Horizonte | Modelo | Persistência | Sazonal ingênua |
|---|---|---|---|
| +1 semana | 17,6 | **15,9** | 37,9 |
| +2 semanas | **19,5** | 19,9 | 37,9 |
| +3 semanas | **21,2** | 23,3 | 37,9 |
| +4 semanas | **22,2** | 26,3 | 37,9 |

(casos por 100 mil por semana; menor é melhor; o painel mostra também o erro em casos e por temporada). Leitura honesta: em +1 semana a persistência ganha; o modelo só passa a valer a pena a partir de +2 semanas, e o ganho em +4 é de cerca de 16% sobre a persistência. Limites: os dados de teste são as séries já revisadas pelo InfoDengue, então em tempo real o erro tende a ser maior; a semana mais recente é uma estimativa (nowcast) e pode diferir bastante do que será notificado; os hiperparâmetros não foram otimizados.

Os números acima mudam levemente a cada atualização semanal; os valores vigentes estão no painel.

## 🏗 Arquitetura

```mermaid
flowchart LR
  A[IBGE: municípios e malha] --> B[dengue_ro.build]
  C[InfoDengue alertcity] --> B
  B -->|data/series_*.json| D[(cache e fallback)]
  B --> E[métricas e tendência]
  B --> F[atributos + gradient boosting]
  E --> G[docs/data/dengue.json]
  F --> G
  G --> H[GitHub Pages]
```

Um workflow agendado (segunda, 08h de Porto Velho) roda o build, faz commit dos dados e publica `docs/`.

## 🛠 Tecnologias

Python 3.12 (`requests`, `numpy`, `scikit-learn`), HTML/CSS/JS sem framework (SVG feito à mão), pytest, ruff, GitHub Actions e Pages.

## 🤝 Respeito às fontes

User-Agent identificado com o link do repositório, 1,5 s entre chamadas, novas tentativas só em 429/5xx com espera crescente, uma chamada por cidade e doença (história completa) por semana, cerca de 105 chamadas em ~4 minutos. Cache e fallback em `data/series_*.json`.

## ▶ Como rodar

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m dengue_ro.build          # baixa, calcula e grava docs/data/
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

## 🧪 Testes

```bash
.venv/bin/pytest -q    # 19 testes
.venv/bin/ruff check . && .venv/bin/ruff format --check src tests
```

Cobrem o parsing da API e do IBGE (com fixtures salvas), incidência, nível, tendência, alinhamento da grade semanal, alvo e referências, ausência de vazamento do futuro nos atributos, avaliação e previsão em séries sintéticas, e o cliente HTTP (retry).

## 📂 Estrutura

```
src/dengue_ro/   http, ibge, infodengue, metrics, features, forecast, build
tests/           testes e fixtures
data/            séries compactas (cache e fallback)
docs/            site estático e docs/data/*.json
.github/         ci.yml, update.yml (semanal), pages.yml
```

## 🗺 Próximos passos

- Guardar as versões antigas das estimativas para avaliar o modelo com os dados como eram na época (hoje o teste usa dados revisados).
- Previsão também para chikungunya.
- Otimizar hiperparâmetros com validação cruzada temporal.

## 📚 Fontes e licenças

- [InfoDengue](https://info.dengue.mat.br/) (Fiocruz e FGV), API `alertcity`. A documentação da API não declara licença dos dados; eles são usados com atribuição.
- [IBGE](https://servicodados.ibge.gov.br/api/docs/), municípios e malha municipal (dados abertos).
- Código sob licença MIT.

<details>
<summary>🇬🇧 English summary</summary>

Weekly dengue (and chikungunya) cases for the 52 municipalities of Rondônia, Brazil, from the InfoDengue API: incidence per 100k, alert level, trend, a state map and a 1–4 week forecast (one gradient-boosting model, scikit-learn). The forecast is evaluated on held-out years (2023–2025) against persistence and seasonal-naive baselines and all errors are shown on the page; it beats persistence from +2 weeks ahead but not at +1. Static site on GitHub Pages, refreshed weekly by GitHub Actions, polite API usage (User-Agent, delays, retries, cache). Not medical advice.
</details>

## 👩‍💻 Autora

**Gabrielly Cristine** · [portfólio](https://gabcrrstt.github.io/) · [GitHub](https://github.com/gabcrrstt)
