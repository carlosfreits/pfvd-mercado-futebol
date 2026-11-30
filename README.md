# Onde reforçar: scouting por desempenho nas cinco grandes ligas

Produto de visualização para a disciplina Visualização de Dados (GDCOC0096, UFPB). Ele ajuda um clube das cinco grandes ligas europeias a responder em que posição reforçar e quem observar, a partir do desempenho por 90 minutos.

O caso de estudo é o Brentford na Premier League 2024-25.

## Como executar

Requer [uv](https://docs.astral.sh/uv/).

**Os dados e as métricas ficam em uma [pasta do Google Drive](https://drive.google.com/drive/folders/1XLrhqb36JVIoV7jH9huuAS4NhRbaabQG), e não neste repositório.** Os termos de uso das fontes e a autorização para redistribuir a base ainda não foram verificados, então use esses arquivos só para acompanhar o projeto.

Baixe as pastas e coloque cada uma em `data/`, sem editar os arquivos:

| Pasta | Conteúdo |
|---|---|
| `data/FbRef/player_data/<Liga>_<temporada>/` | `jogadores.csv` (jogadores de linha) e `goleiros.csv`, uma pasta por liga e temporada |
| `data/FbRef_squads/<Liga>/` | `<temporada>_teams.csv`, a classificação e os números de cada time |
| `data/Transfermarkt/<Liga>/<temporada>/` | `jogadores.csv`, com o valor de mercado |

As ligas são `Premier_League`, `La_Liga`, `Bundesliga`, `Serie_A_TIM` e `Ligue_1`, e as temporadas vão de `2020-2021` a `2024-2025`. Outras pastas que estiverem ali (como o Brasileirão) são ignoradas.

O pipeline grava em `data/processed/`:

| Arquivo | Conteúdo |
|---|---|
| `players.csv` | Uma linha por passagem (jogador, clube, liga e temporada) e posição, com a nota |
| `teams.csv` | Classificação dos times e minutos possíveis em cada liga-temporada |
| `tm_players.csv` | Transfermarkt com uma linha por jogador |
| `tm_links.csv` | Ligação entre o `player_id` do FBref e o jogador do Transfermarkt, com a confiança |
| `coverage.json` | Cobertura da ligação e concordância da nota com e sem pesos |

Sem as pastas do FBref não é possível gerar a base nem abrir o dashboard. O Transfermarkt é complementar: sem ele, o valor de mercado aparece como "sem valor". Com os dados no lugar:

```bash
uv sync
uv run python -m src.prepare          # gera data/processed/
uv run streamlit run app.py           # abre o dashboard
uv run python -m pytest               # executa os testes
```

Sem os dados, `uv run python -m pytest` executa só os testes que não dependem da base.

Para gerar as figuras do artigo, é preciso ter o Chrome ou o Edge instalado. No Windows com Edge:

```bash
export BROWSER_PATH="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
uv run python -m src.export_figures   # gera article/figures/ e article/facts.json
```

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `src/scope.py` | Ligas, temporadas e o recorte liga-temporada usado em todo o projeto |
| `src/prepare.py` | Leitura do FBref, notas, rótulos das passagens e gravação de `data/processed/` |
| `src/transfermarkt.py` | Leitura dos dois formatos do Transfermarkt e ligação com o FBref |
| `src/rating.py` | Nota de desempenho, diagnóstico do clube e regras de indicação |
| `src/charts.py` | Gráficos usados no dashboard (tema escuro) e no artigo (tema claro) |
| `src/ui.py` | Cartões, legenda, barras de percentil e formatação de números do dashboard |
| `src/export_figures.py` | Exportação das figuras e dos números do artigo |
| `app.py` | Dashboard em Streamlit |
| `.streamlit/config.toml` | Tema visual do dashboard |
| `static/`, `assets/` | Fontes Barlow (licença OFL), desenho do campo e emblema próprio |
| `article/figures/` | Figuras geradas por `src/export_figures.py` |
| `docs/` | Plano da versão PFVD, registro de mudanças e validação da junção com o Transfermarkt |

## Método

1. **Recorte:** cinco grandes ligas europeias, de 2020-21 a 2024-25. Cada passagem de um jogador por um clube numa liga-temporada é avaliada à parte; o jogador é identificado pelo link do FBref, que não muda entre temporadas e ligas.
2. **Nota:** padroniza métricas por 90 minutos dentro da mesma liga, temporada e posição e aplica os pesos do projeto Esportes-2025. A escala tem 50 como média da posição, e 20 pontos equivalem a um desvio-padrão. Só entra quem jogou 720 minutos ou mais na posição.
3. **Diagnóstico:** compara a nota do clube em cada posição (média ponderada por minutos) com a mediana da liga, na temporada escolhida e em todas as temporadas.
4. **Indicação:** jogadores da mesma liga-temporada com nota acima da média do elenco na posição. Filtros opcionais: faixa de idade, nota acima de 50 também na temporada anterior e, só em 2024-25, valor de mercado dentro do orçamento. Em outras ligas, o destaque é nota 70 ou mais na própria liga.
5. **Transfermarkt:** ligado ao FBref por nome parecido, ano de nascimento e liga em comum, aceitando só correspondências sem empate. 100 ligações sorteadas foram conferidas à mão, todas corretas ([validação](docs/validacao-juncao.md)).

## Limitações

- A nota mede produção estatística, e não contexto tático. Notas de ligas diferentes não estão na mesma escala.
- O valor de mercado é uma foto de 2025, e não o preço da transferência. Por isso o orçamento só vale em 2024-25. Nessa temporada, o valor é conhecido para 73% (Bundesliga) a 87% (Premier League) das passagens avaliadas; quem não tem valor aparece à parte, e não é descartado.
- Os pesos mudam pouco a ordem dos jogadores: a correlação de postos entre a nota com e sem pesos fica entre 0,86 (volantes) e 0,99.
- O salário é uma estimativa do FBref e aparece só em 2024-25.

As indicações são um ponto de partida para o scouting, e não recomendações finais.

## Fontes e créditos

- **Dados:** FBref e Transfermarkt, coletados por outro projeto do grupo. Os termos de uso das fontes ainda precisam ser verificados.
- **Pesos e escala da nota:** classe `FootballRating` do projeto Esportes-2025, da Diretoria de Esportes da TAIL.
