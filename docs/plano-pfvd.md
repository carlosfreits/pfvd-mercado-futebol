# Plano de trabalho da PFVD: adaptação aos novos dados

Branch: `pfvd`. Para saber o que muda em relação à versão da ECVD e por quê, veja [mudancas-pfvd.md](mudancas-pfvd.md).

## Decisões já tomadas

| Decisão | Escolha |
|---|---|
| Base principal | FBref (jogadores, goleiros e times) |
| Ligas | Premier League, La Liga, Bundesliga, Serie A e Ligue 1, de 2020-21 a 2024-25 |
| Brasileirão | Fica fora por configuração no código, e os arquivos continuam na pasta. Motivos: a temporada 2025 está pela metade, o calendário é diferente e há muitos homônimos |
| Transfermarkt | Informação complementar no cartão e nas tabelas do jogador e base do filtro opcional de orçamento, só em 2024-25. Não entra em modelos. Se faltar, aparece "sem dado" |
| Orçamento | Filtro opcional de valor máximo, ativo só em 2024-25, a temporada cujo valor é da mesma época (atualizado entre maio e outubro de 2025). Quem não tem valor continua visível, marcado como "sem valor" |
| Salário (FBref) | Segundo custo, mostrado só no cartão do jogador e só em 2024-25 |
| Modelo de preço esperado | Sai do produto |
| Caso de estudo | Brentford, Premier League 2024-25 |
| Dados brutos | Não são editados à mão. Toda limpeza fica no código |
| Título | **"Onde reforçar: scouting por desempenho nas cinco grandes ligas"**, no lugar de "Mercado com orçamento limitado" |
| Regra de sustentação | Opcional: um controle no dashboard, desligado por padrão, que exige nota acima da média também na temporada anterior |
| Mínimo de minutos | Continua em 720 em todas as ligas |

> Legenda: 🔒 precisa dos dados em `data/` · 🧪 tem teste automatizado associado

---

## Etapa 0. Preparação

- [x] Criar a branch `pfvd`
- [x] Registrar o plano e o histórico de mudanças em `docs/`
- [x] Rodar `uv sync` e confirmar que os testes atuais passam sem os dados. Linha de base: 31 passaram e 3 foram ignorados (os que dependem da base).
- [x] Decidir título, regra de sustentação, mínimo de minutos e orçamento

## Etapa 1. Leitura do FBref (`src/prepare.py`)

- [x] Definir em constantes as ligas e temporadas incluídas, e mapear o nome de cada pasta para um rótulo de exibição (ex.: `Serie_A_TIM` → "Serie A")
- [x] Trocar a leitura de `data/raw/fbref_*.csv` pela leitura de `data/FbRef/player_data/<Liga>_<Temporada>/{jogadores,goleiros}.csv`, com as colunas `league` e `season`
- [x] Criar `player_id` a partir de `player_link` (o código de 8 caracteres em `/players/<id>/`) 🧪
- [x] Converter os números com vírgula de milhar (ex.: `"2,508"`) e unir jogadores de linha e goleiros 🧪
- [x] Guardar os minutos possíveis de cada liga-temporada (3.420 ou 3.060)
- [x] Ler `data/FbRef_squads/<Liga>/<Temporada>_teams.csv`, ignorar 2019-20 e gerar `teams.csv` com posição na tabela, pontos, posse, xG e xGA
- [x] Checar que os clubes dos arquivos de jogadores e de times coincidem em cada liga-temporada 🧪
- [x] Gerar `data/processed/players.csv` com uma linha por jogador, liga, temporada, clube e posição

## Etapa 2. Nota e regras (`src/rating.py`)

- [x] Calcular a nota dentro de cada **liga, temporada e posição**. Hoje ela é calculada só por posição. 🧪
- [x] Manter o mínimo de 720 minutos em todas as ligas 🧪
- [x] Usar a posição detalhada (`position`, que vem do perfil atual) só quando ela bate com a `Pos` da temporada. Caso contrário, usar a posição geral. 🧪
- [x] Remover `PriceModel`, `fit_price_model` e `add_expected_price`
- [x] Fazer `squad_floor`, `diagnose_club` e `shortlist` receberem liga e temporada (um `Scope`)
- [x] Nova `shortlist`: nota acima da média do elenco, minutos mínimos e faixa de idade, com dois parâmetros opcionais 🧪
  - [x] `require_sustained` (desligado por padrão): exige nota acima da média também na temporada anterior
  - [x] `budget_eur_m` (desligado por padrão, aceito só em 2024-25): exclui quem tem valor acima do orçamento e devolve à parte quem não tem valor, sem descartar ninguém em silêncio
- [x] Na regra de sustentação, tratar quem não tem temporada anterior (recém-promovidos, vindos de fora das 5 ligas) e quem mudou de liga 🧪
- [x] Usar `player_id` em `percentile_profile`, `rank_player_metrics`, `lowest_player_metrics` e afins. Hoje essas funções usam o nome. 🧪
- [x] Calcular `equal_weight_rank_agreement` por liga-temporada e guardar o resultado no relatório
- [x] Nova função: nota do jogador em cada temporada, para o gráfico de evolução

## Etapa 3. Transfermarkt como informação complementar

- [x] Ler todos os arquivos de `data/Transfermarkt/` das 5 ligas e reconhecer o formato pela presença de `DOB`
- [x] `parse_value` para os dois formatos. Inglês: `€35.00m` e `€500k`. Português: `€7.00` = 7 milhões e `€200` = 200 mil 🧪
- [x] Remover as linhas "Nome não encontrado" e as repetições por `ID`, ficando com a linha que tem posição conhecida 🧪
- [x] Gerar `tm_players.csv` com uma linha por ID: nome, nascimento (data ou idade), valor, data da atualização, clube atual, posição, altura e nacionalidade
- [x] Junção mais rígida que a atual 🧪:
  - [x] Trocar `token_set_ratio`, que dá 100 quando um nome contém o outro ("Marcelo Hermes" × "Marcelo"), por `token_sort_ratio` (≥ 90). Ajuste feito ao ver os dados: um nome de duas ou mais palavras contido no outro ("José Gayà" × "José Luis Gayà") é aceito só com ano exato, e sempre com confiança média
  - [x] Exigir que o jogador apareça na mesma liga nas duas fontes, considerando todas as passagens do FBref, inclusive as com menos de 720 minutos
  - [x] Ano de nascimento igual no formato inglês e ±1 ano no português (que só traz a idade)
  - [x] Nomes de uma palavra só: exigir nome idêntico e ano exato
  - [x] Usar cada registro uma única vez. Em caso de empate no melhor candidato, o jogador fica sem ligação (a liga em comum já é obrigatória)
- [x] Gerar `tm_links.csv` com `player_id`, `tm_id`, grau de semelhança, método e nível de confiança
- [x] 🔒 Conferir à mão uma amostra de cerca de 100 junções e registrar a precisão em `mudancas-pfvd.md` (100 de 100 corretas; ver [validacao-juncao.md](validacao-juncao.md))
- [x] Registrar a cobertura no `coverage.json`: total, por liga-temporada e entre os jogadores com minutos suficientes

## Etapa 4. Gráficos (`src/charts.py`)

Antes de alterar qualquer gráfico, revisar a hierarquia de canais e a paleta. Manter as identidades fixas: clube em azul ◆, indicado em laranja ●, liga em cinza.

- [x] **Diagnóstico:** tirar "Premier League 2024-25" do subtítulo e usar a liga e a temporada escolhidas
- [x] **Novo, Diagnóstico ao longo do tempo:** mapa de calor posição × temporada com a diferença do clube para a mediana, em escala divergente centrada em zero e com o número em cada célula. Células sem dado (ex.: temporada fora da liga) ficam vazias e marcadas.
- [x] **Mercado:** o eixo horizontal passa do valor (escala log) para a **idade**. Manter a linha da média do elenco, sombrear a faixa de idade escolhida e destacar os indicados. O valor do Transfermarkt aparece no hover, quando existir.
- [x] **Mercado com orçamento ligado:** marcador normal para quem está dentro do orçamento, esmaecido para quem está acima e vazado para quem não tem valor, com essa categoria escrita na legenda. A forma repete a informação da cor, para não depender só dela.
- [x] **Mercado com outras ligas:** um painel por liga, com o eixo da nota igual em todos e o aviso de que a nota é relativa a cada liga. Como "acima do elenco" não vale entre ligas, os destaques são quem tem nota 70 ou mais (um desvio-padrão acima da média da posição na própria liga)
- [x] **Novo, Evolução do jogador:** linha da nota por temporada. A linha se interrompe quando o jogador muda de liga ou fica uma temporada sem nota, e cada trecho recebe o nome da liga. Ajuste: o marcador não muda por liga, porque cor e forma já identificam o papel do jogador em todas as telas
- [x] Decisão (*dumbbell*) e radar: só trocar o nome pelo `player_id` e rever os textos (rótulo `stint`; sobrenome curto que preserva o clube de homônimos; subtítulo do radar sem número fixo)
- [x] Remover o traço do preço atual até o esperado, e os textos sobre o modelo de preço (feito junto com a reescrita do gráfico de mercado, que dependia inteiro do modelo)
- [x] Testes de fumaça dos gráficos novos 🧪

## Etapa 5. Dashboard (`app.py`, `src/ui.py`)

- [x] Barra lateral: Liga → Temporada → Clube → Posição → Faixa de idade → "Exigir desempenho também na temporada anterior" (desligado) → "Limitar ao orçamento" (desligado) com o valor máximo. Padrão: Premier League 2024-25 / Brentford.
- [x] Fora de 2024-25, o controle de orçamento fica desativado e explica por quê: o valor é de 2025, não da época
- [x] Com o orçamento ligado, mostrar quantos jogadores da posição não têm valor conhecido
- [x] Trocar o título em `st.set_page_config`, no `HERO_HTML` de `src/ui.py`, no README, no `pyproject.toml` (description) e no artigo e slides
- [x] Os seletores de jogador mostram "Nome (Clube)". Ajuste: a chave continua sendo o rótulo `stint`, porque o `player_id` se repete quando o jogador tem duas passagens na mesma liga-temporada; e a liga não entra no texto porque todas as opções são da liga escolhida
- [x] Cartão do jogador: bloco do Transfermarkt com valor, data e clube atual, ou "Sem dado no Transfermarkt". Em temporadas antigas, avisar que o valor é o atual, e não o da época.
- [x] Cartão do jogador em 2024-25: salário semanal estimado do FBref, quando houver, rotulado como estimativa
- [x] Junto dos indicados, avisar que valor de mercado é uma estimativa, e não o preço da transferência
- [x] Aba 1 com o mapa de calor abaixo do gráfico atual; aba 4 com a evolução do jogador. A aba 2 ganha também os destaques em outras ligas, abaixo dos indicados; cada gráfico novo tem sua tabela
- [x] Atualizar as tabelas de "Ver como tabela": tirar preço esperado e razão de preço, pôr liga, temporada e valor (quando houver)
- [x] Reescrever "Limitações e fontes" e os selos do cabeçalho, sem números fixos no texto
- [x] Testar casos-limite 🔒: posição sem indicados, clube com um jogador na posição, clube recém-promovido, jogador com duas passagens na mesma temporada

## Etapa 6. Figuras e números do artigo (`src/export_figures.py`)

- [x] Manter `CASE_BUDGET_EUR_M` (€25 mi) para o caso do Brentford e retirar `score_value_correlations` e o que depende do modelo de preço
- [x] Incluir no `facts.json` a cobertura do Transfermarkt, a concordância com e sem pesos e as indicações do caso. Ajuste: feito no mesmo commit da subtarefa anterior, porque o script foi reescrito inteiro para a nova API
- [x] 🔒 Gerar de novo as figuras (`fig2_mercado.png` muda de forma) e acrescentar as figuras novas, se entrarem no artigo

## Etapa 7. Documentação

- [x] README: nova estrutura de `data/`, ligas incluídas, novo método (sem preço esperado) e novas limitações
- [x] Manter `mudancas-pfvd.md` atualizado a cada etapa concluída, com os números reais
- [x] Atualizar `checklist-pfvd.md`: marcar como obsoletos os itens ligados ao preço esperado e acrescentar os novos
- [x] Artigo e slides: refazer a figura e o slide do mercado e acrescentar a justificativa dos gráficos novos. Ajuste: só o artigo, porque os slides não estão no repositório; os itens dos slides ficaram no `checklist-pfvd.md`

## Etapa 8. Verificação final

- [x] 🔒 `uv run python -m src.prepare` roda do zero sem avisos inesperados (e gera arquivos idênticos aos anteriores)
- [x] 🔒 `uv run python -m pytest` passa com os dados e sem eles (126 e 98 testes)
- [ ] 🔒 Abrir o dashboard e seguir o roteiro da demonstração: Brentford → diagnóstico → mercado → decisão → jogador. O roteiro roda sem erro no `AppTest` (`tests/test_app.py`); falta a conferência visual no navegador
- [x] Conferir cada número citado no README, no artigo e nos slides com o `coverage.json` e o `facts.json` (slides fora do repositório)
- [ ] Revisar o código e abrir o PR de `pfvd` para `main`
