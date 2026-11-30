# Mudanças da versão ECVD para a versão PFVD

Este arquivo registra o que mudou em relação à versão entregue na ECVD (branch `main`, commit `838c2b7`) e o motivo de cada mudança. Ele é atualizado a cada etapa do [plano](plano-pfvd.md).

**Status:** 📋 planejada · 🚧 em andamento · ✅ feita

---

## 1. Por que mudar: os dados novos

A base da ECVD tinha só a Premier League 2024-25, e os valores de mercado cobriam 10 dos 20 clubes. A base nova vem de outro projeto do grupo e tem três fontes, coletadas de forma independente.

### FBref

- 6 ligas: Premier League, La Liga, Bundesliga, Serie A e Ligue 1, de 2020-21 a 2024-25, e o Brasileirão, de 2020 a 2025.
- Jogadores de linha e goleiros vêm em arquivos separados, e nenhum goleiro aparece nos dois.
- O `player_link` é um **identificador estável**: o mesmo jogador tem o mesmo link em todas as temporadas e ligas. 974 jogadores mudaram de liga no período.
- Os arquivos de times (`FbRef_squads`) usam exatamente os mesmos nomes de clube dos arquivos de jogadores. Eles trazem posição na tabela, pontos, posse, xG e xGA.
- `position` (posição detalhada), `footed`, `height` e `wages_euros_weekly` vêm do **perfil atual** do jogador e não mudam entre temporadas. Só `Pos`, a posição geral, varia por temporada.
- Há homônimos: em 2024-25, 54 nomes pertencem a mais de um jogador diferente.

### Transfermarkt

- É uma **foto única do mercado, tirada entre maio e outubro de 2025**. Um jogador tem o mesmo valor e o mesmo clube atual em todos os arquivos, inclusive no de 2019-20, onde o clube pode aparecer como "Retired" ou "Without Club". Por isso o valor não serve para medir o preço na época de cada temporada.
- Os arquivos estão em dois formatos:

  | Formato | Nascimento | Exemplo de valor | Leitura |
  |---|---|---|---|
  | Inglês | Data completa (`DOB`) | `€35.00m`, `€500k` | Unidade explícita |
  | Português | Só a idade | `€7.00`, `€200` | Com casas decimais é milhão; inteiro é milhar |

- A regra do formato português foi conferida com 1.396 jogadores que aparecem nos dois formatos: em 90% o valor é idêntico, e em 99% a diferença fica abaixo de 2 vezes.
- Cerca de metade das linhas repete o mesmo `ID`, uma delas com "Posição não encontrada". Há também 235 registros "Nome não encontrado".
- Alguns arquivos estão incompletos. Em 2024-25, por exemplo, a Bundesliga tem 2 clubes e a Ligue 1 tem 6.
- Na análise exploratória, que ainda incluía o Brasileirão, juntar todos os arquivos numa só tabela levou a cobertura dos jogadores com 720 minutos ou mais a 70–91% por liga-temporada nas 5 ligas europeias. Casando cada arquivo só com a sua temporada, a cobertura ficava entre 10% e 60%. Os números finais vão para a seção 4 depois da Etapa 3.

---

## 2. Decisões

| # | Decisão | Motivo |
|---|---|---|
| D1 | O FBref é a base de tudo: nota, diagnóstico, indicação e gráficos | Tem dados completos e um identificador estável |
| D2 | O Brasileirão fica fora, por configuração no código | A temporada 2025 está pela metade (máximo de 1.710 minutos, contra 3.420), o calendário é diferente (ano civil contra agosto a maio) e os homônimos são muitos. O caso de estudo não depende dele. |
| D3 | O Transfermarkt vira informação complementar e só sustenta o filtro opcional de orçamento (D11) | O valor é uma foto de 2025 e a cobertura é parcial. Ele aparece quando existe e não entra em nenhum modelo. |
| D4 | O modelo de preço esperado e a regra "abaixo do esperado" saem | Um modelo ajustado numa amostra parcial e com preço de outra época sugeriria uma certeza que os dados não têm |
| D5 | A nota passa a ser relativa à liga e à temporada | Ligas diferentes não estão na mesma escala. "50 = média" continua com o mesmo sentido de antes. |
| D6 | O jogador passa a ser identificado pelo `player_id` do FBref | O nome deixa de ser único com 5 ligas e 5 temporadas |
| D7 | Os dados brutos não são editados à mão | Reprodutibilidade: toda limpeza fica em `src/prepare.py` |
| D8 | O título muda para "Onde reforçar: scouting por desempenho nas cinco grandes ligas" | O desempenho é a base do produto, e o orçamento vira uma restrição opcional (D11). "Mercado com orçamento limitado" daria ao orçamento um peso que ele não tem mais. |
| D9 | A sustentação na temporada anterior é opcional e fica desligada por padrão | É útil para descartar temporadas atípicas, mas exclui recém-chegados às 5 ligas, então a escolha fica com o usuário |
| D10 | O mínimo continua em 720 minutos em todas as ligas | Mantém a regra da ECVD. Nas ligas de 34 rodadas, isso equivale a 24% dos minutos possíveis, contra 21% nas de 38. |
| D11 | O orçamento volta como filtro opcional, só em 2024-25 | Os valores foram atualizados entre maio e outubro de 2025, logo depois da temporada 2024-25 e na janela de transferências do caso de estudo. Nessa temporada, com a junção final, o valor é conhecido para 73% (Bundesliga) a 87% (Premier League) das passagens com 720 minutos ou mais. Nas temporadas anteriores, o filtro compararia desempenho antigo com preço de 2025, por isso fica desativado. Quem não tem valor aparece marcado, e não é excluído em silêncio. |
| D13 | Em outras ligas, o destaque é nota 70 ou mais na própria liga, e não "acima do elenco" | A nota é relativa a cada liga, então comparar com o elenco de outra liga não tem sentido. Um desvio-padrão acima da média da posição é um corte que significa o mesmo em todas. |
| D12 | O salário estimado do FBref aparece no cartão, só em 2024-25 | Para um clube com pouco dinheiro, o custo real é a transferência mais o salário. O salário também vem do perfil atual e cobre de 62% a 79% dos jogadores por liga em 2024-25, então fica só como informação. |

---

## 3. Mudanças no projeto

### Dados e preparação (`src/prepare.py`)

| Status | Antes (ECVD) | Depois (PFVD) |
|---|---|---|
| ✅ | Três arquivos fixos em `data/raw/` | Pastas `data/FbRef/`, `data/FbRef_squads/` e `data/Transfermarkt/`, com liga e temporada |
| ✅ | Só a Premier League 2024-25 | 5 ligas × 5 temporadas |
| ✅ | O jogador é identificado pelo nome | `player_id` extraído de `player_link` |
| ✅ | Não usa os dados de times | `teams.csv` com tabela, posse, xG e xGA |
| ✅ | Sem verificação entre arquivos | O pipeline para com erro se um clube dos jogadores não estiver na classificação da mesma liga-temporada |
| ✅ | Sem rótulo único para o jogador | Coluna `stint`: o nome, com o clube (e, se preciso, o ano de nascimento) quando o nome se repete na liga-temporada |
| ✅ | `build_dataset` devolve jogadores e relatório | Devolve `Dataset(players, teams, tm_players, tm_links, report)`, e `main` grava uma tabela por arquivo e o `coverage.json` |
| ✅ | Sem os valores, o pipeline não roda | Sem a pasta do Transfermarkt, o pipeline avisa e segue, com todos os jogadores "sem valor" |
| ✅ | `parse_value` só aceita `€…m` / `€…k` | Lê os dois formatos do Transfermarkt |
| ✅ | Junção por `token_set_ratio ≥ 85` e mesmo ano de nascimento | `token_sort_ratio ≥ 90`; liga em comum (com todas as passagens do FBref); ano exato no formato inglês ou ±1 no português; nomes de uma palavra só exigem nome idêntico e ano exato; nome de duas ou mais palavras contido no outro só com ano exato (confiança média); empate no melhor candidato deixa o jogador sem ligação |
| ✅ | O valor fica na mesma tabela dos jogadores | Tabelas separadas: `tm_players.csv` e `tm_links.csv` |
| ✅ | Cobertura medida por clube; "mercado" só com clubes de 60% ou mais | Cobertura do Transfermarkt só informativa. O mercado inclui todos os clubes. |

### Nota e regras (`src/rating.py`)

| Status | Antes | Depois |
|---|---|---|
| ✅ | Nota padronizada por posição | Nota padronizada por liga, temporada e posição |
| ✅ | Usa a posição detalhada sempre que ela existe | Só quando bate com a `Pos` da temporada, porque o detalhe vem do perfil atual |
| — | Mínimo fixo de 720 minutos | Sem mudança (D10) |
| ✅ | `PriceModel`, `fit_price_model`, `add_expected_price` | Removidos |
| ✅ | Indicação: nota acima do elenco, cabe no orçamento e preço abaixo do esperado além do erro típico | Indicação: nota acima do elenco, minutos mínimos e faixa de idade. Opções: sustentação na temporada anterior (D9) e orçamento em 2024-25 (D11) |
| ✅ | Funções de perfil e percentil recebem nomes | Recebem o `Scope` e o rótulo `stint` da passagem, ligado ao `player_id` |
| ✅ | Não existe | Nota por temporada, para a evolução do jogador (`season_history`) |

### Gráficos (`src/charts.py`)

| Status | Gráfico | Antes | Depois | Justificativa |
|---|---|---|---|---|
| ✅ | Diagnóstico | Pontos por posição com a mediana; subtítulo fixo na Premier League 2024-25 | Mesmo gráfico, com liga e temporada escolhidas | Posição numa escala comum é o canal mais preciso (Cleveland e McGill) |
| ✅ | Diagnóstico no tempo | Não existe | Mapa de calor posição × temporada, escala divergente centrada em zero e valor escrito na célula | Mostra se a fraqueza é crônica ou pontual. A cor é menos precisa, e o número compensa. |
| ✅ | Mercado | Nota × valor (log), com orçamento e traço até o preço esperado | Nota × idade, com média do elenco, faixa de idade e indicados destacados. O valor aparece no hover. Com o orçamento ligado, o marcador indica a situação: dentro (normal), acima (esmaecido) ou sem valor (vazado). | São duas variáveis numéricas, e a idade existe para todos e pesa no custo e na revenda. A forma repete a cor, para que quem não tem valor fique visível sem depender só da cor. |
| ✅ | Mercado em outras ligas | Não existe | Um painel por liga, com o eixo da nota igual em todos; destaques com nota 70 ou mais na própria liga | A nota é relativa à liga, e painéis separados evitam sugerir uma comparação direta |
| ✅ | Evolução do jogador | Não existe | Linha da nota por temporada, interrompida quando o jogador muda de liga ou fica uma temporada sem nota, com o nome da liga em cada trecho | Série temporal pede linha. A interrupção mostra a troca de referência. |
| ✅ | Decisão (*dumbbell*) e radar | Por nome | Por `player_id`, com a mesma forma | Já estavam justificados na ECVD |

### Dashboard (`app.py`, `src/ui.py`)

| Status | Antes | Depois |
|---|---|---|
| ✅ | Título "Mercado com orçamento limitado" | "Onde reforçar: scouting por desempenho nas cinco grandes ligas" (D8) |
| ✅ | Orçamento sempre disponível | Orçamento e sustentação desativados, com explicação, quando não se aplicam; com o orçamento ligado, conta quem não tem valor conhecido |
| ✅ | Seletores com o nome | Seletores com "Nome (Clube)"; a chave é o rótulo da passagem, único na liga-temporada |
| ✅ | Filtros: clube, posição e orçamento (obrigatório) | Filtros: liga, temporada, clube, posição, faixa de idade, sustentação opcional e orçamento opcional (só em 2024-25) |
| ✅ | Só clubes com cobertura de valor | Todos os clubes da liga-temporada |
| ✅ | Cartão com valor e preço esperado | Cartão com bloco do Transfermarkt (valor, data e clube atual) ou "Sem dado no Transfermarkt", e o salário estimado em 2024-25 |
| ✅ | 4 abas | 4 abas; a 1 ganha o mapa de calor, a 2 os destaques em outras ligas e a 4 a evolução |
| ✅ | Limitações com números do modelo de preço | Limitações revistas, sem modelo de preço |

### Artigo, figuras e documentação

| Status | Item | Mudança |
|---|---|---|
| ✅ | `src/export_figures.py` | Mantém o orçamento do caso (€25 mi), tira as correlações nota × valor e acrescenta as novas métricas de cobertura |
| ✅ | `fig2_mercado.png` | Passa a ser nota × idade; entram `fig4_historico`, `fig5_outras_ligas` e `fig6_evolucao` |
| ✅ | README | Estrutura de dados, método e limitações |
| ✅ | `checklist-pfvd.md` | Itens do preço esperado marcados como obsoletos |

---

## 4. Resultados e números

Valores gerados pelo código (`coverage.json` e `article/facts.json`), e não estimados:

- Taxa de junção FBref ↔ Transfermarkt: 4.095 ligações (3.167 de confiança alta e 928 de média) entre 4.976 jogadores do Transfermarkt. Entre as passagens com 720 minutos ou mais, 79% têm ligação e 76% têm valor; por liga-temporada, a ligação vai de 67% a 90%. Em 2024-25, o valor é conhecido em 73% (Bundesliga), 75% (La Liga e Ligue 1), 82% (Serie A) e 87% (Premier League) das passagens. Detalhe em `coverage.json` → `transfermarkt`.
- Precisão da junção na amostra conferida à mão: **100 de 100 ligações corretas** (60 de confiança alta e 40 de média). A taxa de erro provavelmente fica abaixo de 3%. Método e amostra completa em [validacao-juncao.md](validacao-juncao.md).
- Concordância (correlação de postos) entre a nota com pesos e sem pesos, nas 25 ligas-temporadas: mediana de 0,93 a 0,99 conforme a posição; o menor valor é 0,86, em volantes. O ordenamento quase não depende dos pesos escolhidos.
- Diagnóstico no tempo do Brentford (Premier League): a lateral ficou abaixo da mediana em 3 das 4 temporadas do clube na liga (−9,9 em 2021-22, −5,3 em 2022-23, +6,8 em 2023-24 e −14,2 em 2024-25). A fraqueza é crônica, e não pontual.
- Indicações do caso Brentford (lateral, Premier League 2024-25, até €25 mi). Na ECVD, só Djed Spence e Neco Williams cumpriam as três regras, porque a terceira exigia preço abaixo do esperado pelo modelo. Sem o modelo de preço (D4), 26 laterais têm nota acima da média do elenco (36,7) e valor de até €25 mi, e outros 4 cumprem as regras de desempenho mas não têm valor conhecido (Antonee Robinson, Kostas Tsimikas, Valentino Livramento e Emerson Palmieri). Spence (68,3) e Williams (65,3) continuam entre os indicados, agora em 5º e 6º. O de maior nota é Aaron Wan-Bissaka (89,8, €24 mi), acima da média como lateral nas 5 temporadas avaliadas e melhor que o titular Kristoffer Ajer nas 6 métricas do gráfico de decisão. Sem orçamento, são 45 indicados.
- Destaques em outras ligas (nota 70 ou mais na própria liga, até €25 mi ou sem valor conhecido): 29 laterais.

---

## 5. Limitações conhecidas da nova versão

- O valor do Transfermarkt é o de 2025, e não o da época de cada temporada. Por isso o orçamento só vale para 2024-25.
- Valor de mercado é uma estimativa, e não o preço real da transferência. O salário do FBref também é uma estimativa.
- A posição detalhada vem do perfil atual e pode não refletir a função do jogador em temporadas antigas. O pipeline descarta o detalhe quando ele contradiz a posição geral da temporada; isso acontece, ao menos em parte, em cerca de 4% das passagens com 720 minutos ou mais.
- A nota de ligas diferentes não é diretamente comparável.
- Há jogadores sem correspondência no Transfermarkt, e o cartão mostra isso explicitamente.
