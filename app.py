"""Dashboard: uma decisão de contratação em três telas e o perfil dos jogadores em radar.

Uso: `uv run streamlit run app.py`
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.charts import (
    NIGHT_THEME,
    RadarRole,
    comparison_chart,
    diagnosis_chart,
    diagnosis_history_chart,
    evolution_chart,
    market_chart,
    other_leagues_chart,
    radar_chart,
)
from src.prepare import CASE_CLUB, CASE_LEAGUE, CASE_SEASON, Dataset, load_processed
from src.rating import (
    MIN_MINUTES,
    POSITION_LABELS,
    Shortlist,
    diagnose_club,
    diagnosis_history,
    incumbent,
    league_highlights,
    lowest_player_metrics,
    percentile_profile,
    rank_player_metrics,
    season_history,
    shortlist,
)
from src.scope import CURRENT_SEASON, LEAGUES, SEASONS, Scope, in_scope, previous_season, scope_label, season_label
from src.transfermarkt import with_market_values
from src.ui import (
    HERO_HTML,
    format_number,
    legend_html,
    metric_bars,
    metric_row,
    player_card,
    player_card_grid,
    stint_option,
    styled_table,
)

EMBLEM_PATH = Path(__file__).parent / "assets" / "emblema.svg"
BUDGET_MIN = 5
BUDGET_MAX = 100
BUDGET_STEP = 5
CASE_BUDGET_EUR_M = 25
AGE_STEP = 1
CHART_TOP_MARGIN = 28
CHART_RIGHT_MARGIN = 32
CLUB_SYMBOL = ":blue[◆]"
PICK_SYMBOL = ":orange[●]"
FOCUS_SYMBOL = ":green[■]"
NO_COMPARISON = "Só a mediana da posição"
HIGHLIGHT_COUNT = 3
PICK_CARDS = 6
TABLE_COLUMNS = {
    "stint": "Jogador",
    "Squad": "Clube",
    "league": "Liga",
    "season": "Temporada",
    "Age": "Idade",
    "minutes": "Minutos",
    "score": "Nota",
    "value_eur_m": "Valor (€ mi)",
}
TABLE_DIGITS = {"Idade": 0, "Minutos": 0, "Jogadores": 0}
PERCENTILE_DIGITS = 0
VALUE_NOTE = (
    "O valor de mercado é uma estimativa do Transfermarkt, e não o preço de uma transferência, "
    "que depende de contrato, clube vendedor e negociação."
)
SUSTAINED_HELP = (
    "Descarta temporadas atípicas: o jogador precisa ter tido nota acima de 50 na mesma posição na temporada "
    "anterior, em qualquer das cinco ligas. Quem veio de fora delas ou jogou menos de 720 minutos fica de fora."
)
BUDGET_HELP = (
    "Usa o valor de mercado do Transfermarkt, atualizado em 2025. Quem não tem valor conhecido não é descartado: "
    "aparece à parte, como círculo vazado."
)


@dataclass(frozen=True)
class Scenario:
    """O que o usuário escolheu na barra lateral."""

    scope: Scope
    club: str
    position: str
    age_range: tuple[float, float] | None
    require_sustained: bool
    budget_eur_m: float | None


@st.cache_data
def load_data() -> Dataset:
    data = load_processed()
    return data._replace(players=with_market_values(data.players, data.tm_players, data.tm_links))


def player_table(players: pd.DataFrame) -> pd.DataFrame:
    """Passagens com liga, temporada e valor por extenso, para as tabelas de "Ver como tabela"."""
    table = players.assign(league=players["league"].map(LEAGUES), season=players["season"].map(season_label))
    return table[list(TABLE_COLUMNS)].rename(columns=TABLE_COLUMNS)


def show_chart(figure: go.Figure, key: str) -> None:
    """Mostra o título fora do Plotly, que não quebra linha em telas estreitas.

    A quebra no meio da frase só serve à figura exportada; no Markdown vira espaço.
    """
    with st.container(border=True):
        st.subheader(figure.layout.meta["headline"])
        st.markdown(figure.layout.meta["subtitle"].replace(" <br>", " ").replace("<br>", "  \n"))
        figure.update_layout(title=None, margin={"t": CHART_TOP_MARGIN, "r": CHART_RIGHT_MARGIN})
        st.plotly_chart(figure, width="stretch", theme=None, key=key)


def show_diagnosis(players: pd.DataFrame, diagnosis: pd.DataFrame, scenario: Scenario) -> None:
    worst = diagnosis.iloc[0]
    metric_row(
        {
            "Posição mais fraca": worst["label"],
            f"Nota do {scenario.club}": format_number(worst["club_score"]),
            "Mediana da liga": format_number(worst["league_median"]),
        }
    )
    show_chart(diagnosis_chart(players, scenario.scope, diagnosis, scenario.club, theme=NIGHT_THEME), "diagnosis")
    st.caption(
        f"A nota do clube em cada posição é a média ponderada por minutos. Na posição mais fraca "
        f"({worst['label']}), ela usa {worst['club_players']} jogador(es)."
    )
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        table = diagnosis.rename(
            columns={
                "label": "Posição",
                "club_score": "Clube",
                "league_median": "Mediana da liga",
                "gap": "Diferença",
                "club_players": "Jogadores",
            }
        ).drop(columns="position_group")
        st.dataframe(styled_table(table, TABLE_DIGITS), hide_index=True, width="stretch")

    league, _ = scenario.scope
    history = diagnosis_history(players, league, scenario.club)
    show_chart(diagnosis_history_chart(history, scenario.scope, scenario.club, theme=NIGHT_THEME), "history")
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        gaps = history.pivot(index="label", columns="season", values="gap").reindex(list(POSITION_LABELS.values()))
        gaps = gaps.rename(columns=season_label).rename_axis(index="Posição", columns=None)
        st.dataframe(styled_table(gaps), width="stretch")


def show_other_leagues(players: pd.DataFrame, scenario: Scenario) -> None:
    """Destaques da posição nas outras quatro ligas, com o corte de nota 70 que vale em todas."""
    league, season = scenario.scope
    others = [code for code in LEAGUES if code != league]
    highlights = league_highlights(
        players, season, scenario.position, others, scenario.age_range, scenario.budget_eur_m
    )
    figure = other_leagues_chart(
        players, season, scenario.position, others, highlights, scenario.age_range, NIGHT_THEME, scenario.budget_eur_m
    )
    show_chart(figure, "other_leagues")
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        st.dataframe(styled_table(player_table(highlights), TABLE_DIGITS), hide_index=True, width="stretch")


def show_unpriced(players: pd.DataFrame, unpriced: pd.DataFrame, scenario: Scenario) -> None:
    """Diz quantos jogadores da posição o filtro de orçamento não consegue julgar, e quem passaria nas regras."""
    scoped = in_scope(players, scenario.scope)
    group = scoped[scoped["position_group"] == scenario.position]
    missing = int(group["value_eur_m"].isna().sum())
    text = (
        f"{missing} de {len(group)} jogadores da posição nesta liga não têm valor conhecido no Transfermarkt, "
        "e o orçamento não consegue julgá-los."
    )
    if not unpriced.empty:
        names = ", ".join(unpriced["stint"])
        text += f" Passam nas demais regras, mas ficam fora dos indicados (círculo vazado no gráfico): {names}."
    st.caption(text)


def show_market(players: pd.DataFrame, result: Shortlist, scenario: Scenario) -> None:
    picks = result.picks
    budget = "sem limite" if scenario.budget_eur_m is None else f"€{scenario.budget_eur_m:.0f} mi"
    metrics = {"Indicados": len(picks), "Orçamento": budget, "Liga": scope_label(*scenario.scope)}
    if scenario.budget_eur_m is not None:
        metrics["Sem valor conhecido"] = len(result.unpriced)
    metric_row(metrics)
    figure = market_chart(
        players,
        scenario.scope,
        picks,
        scenario.club,
        scenario.position,
        scenario.age_range,
        NIGHT_THEME,
        scenario.budget_eur_m,
        result.unpriced,
    )
    show_chart(figure, "market")
    st.caption(
        "Indicado é quem tem nota acima da média do elenco na posição e atende aos filtros de idade, "
        "sustentação e orçamento escolhidos."
    )
    if scenario.budget_eur_m is not None:
        show_unpriced(players, result.unpriced, scenario)
    if picks.empty:
        st.info("Nenhum jogador atende às regras. Amplie a faixa de idade, o orçamento ou escolha outra posição.")
    else:
        st.subheader("Indicados pelas regras")
        st.caption(VALUE_NOTE)
        player_card_grid(picks.head(PICK_CARDS), PICK_SYMBOL, "Indicado")
        if len(picks) > PICK_CARDS:
            st.caption(f"Os {PICK_CARDS} de maior nota. Os demais estão na tabela abaixo.")
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        table = player_table(picks.sort_values("score", ascending=False))
        st.dataframe(styled_table(table, TABLE_DIGITS), hide_index=True, width="stretch")
    show_other_leagues(players, scenario)


def show_decision(players: pd.DataFrame, picks: pd.DataFrame, scenario: Scenario) -> None:
    if picks.empty:
        st.info("Nenhum jogador atende às regras. Amplie a faixa de idade, o orçamento ou escolha outra posição.")
        return
    group = in_scope(players, scenario.scope)
    group = group[group["position_group"] == scenario.position].set_index("stint", drop=False)
    describe = lambda stint: stint_option(group.loc[stint])
    candidate = st.selectbox("Candidato", picks["stint"].tolist(), format_func=describe)
    current = incumbent(players, scenario.scope, scenario.club, scenario.position)
    profile = percentile_profile(players, scenario.scope, scenario.position, [candidate, current])

    candidate_column, incumbent_column = st.columns(2)
    with candidate_column:
        player_card(group.loc[candidate].to_dict(), PICK_SYMBOL, "Candidato")
    with incumbent_column:
        player_card(group.loc[current].to_dict(), CLUB_SYMBOL, f"Titular do {scenario.club}: mais minutos na posição")

    show_chart(comparison_chart(profile, candidate, current, theme=NIGHT_THEME), "decision")
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        summary = player_table(group.loc[[candidate, current]])
        st.dataframe(styled_table(summary, TABLE_DIGITS), hide_index=True, width="stretch")
        percentiles = profile.pivot(index="label", columns="stint", values="percentile").rename_axis(
            "Métrica (percentil)"
        )
        digits = {column: PERCENTILE_DIGITS for column in percentiles.columns}
        st.dataframe(styled_table(percentiles, digits), width="stretch")


def _player_role(player: pd.Series, picks: pd.DataFrame, club: str) -> RadarRole:
    if player["Squad"] == club:
        return RadarRole.CLUB
    return RadarRole.PICK if player["stint"] in set(picks["stint"]) else RadarRole.OTHER


def _card_identity(role: RadarRole, club: str) -> tuple[str, str]:
    identities = {
        RadarRole.CLUB: (CLUB_SYMBOL, f"Jogador do {club}"),
        RadarRole.PICK: (PICK_SYMBOL, "Indicado pelas regras"),
        RadarRole.OTHER: (FOCUS_SYMBOL, "Outro jogador da posição"),
    }
    return identities[role]


def show_players(players: pd.DataFrame, picks: pd.DataFrame, scenario: Scenario) -> None:
    club, position = scenario.club, scenario.position
    scoped = in_scope(players, scenario.scope)
    group = (
        scoped[scoped["position_group"] == position]
        .sort_values("score", ascending=False)
        .set_index("stint", drop=False)
    )
    stints = group["stint"].tolist()
    default = picks["stint"].iloc[0] if not picks.empty else stints[0]
    current = incumbent(players, scenario.scope, club, position)
    describe = lambda stint: stint if stint == NO_COMPARISON else stint_option(group.loc[stint])

    player_column, comparison_column = st.columns(2)
    stint = player_column.selectbox("Jogador", stints, index=stints.index(default), format_func=describe)
    options = [NO_COMPARISON, *(other for other in stints if other != stint)]
    comparison_index = options.index(current) if current in options else 0
    chosen = comparison_column.selectbox("Comparar com", options, index=comparison_index, format_func=describe)
    comparison = None if chosen == NO_COMPARISON else chosen

    selected = [stint] if comparison is None else [stint, comparison]
    profile = percentile_profile(players, scenario.scope, position, selected)
    role = _player_role(group.loc[stint], picks, club)
    comparison_role = _player_role(group.loc[comparison], picks, club) if comparison else RadarRole.CLUB

    show_chart(radar_chart(profile, stint, position, role, theme=NIGHT_THEME), "radar")
    st.caption(
        "O número em cada eixo é o percentil do jogador. Leia eixo por eixo: a forma do radar muda com a "
        "ordem dos eixos. Eventos raros, como cartões vermelhos, aparecem em contagem no subtítulo."
    )
    if comparison is not None:
        show_chart(comparison_chart(profile, stint, comparison, NIGHT_THEME, role, comparison_role), "players")

    card_column, strengths_column = st.columns(2)
    symbol, label = _card_identity(role, club)
    with card_column:
        player_card(group.loc[stint].to_dict(), symbol, label)
    with strengths_column:
        with st.container(border=True):
            metric_bars("Pontos fortes", rank_player_metrics(profile, stint, position).head(HIGHLIGHT_COUNT))
            metric_bars("Menores percentis", lowest_player_metrics(profile, stint).head(HIGHLIGHT_COUNT))

    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        table = profile.pivot(index="label", columns="stint", values="percentile").rename_axis("Métrica (percentil)")
        digits = {column: PERCENTILE_DIGITS for column in table.columns}
        st.dataframe(styled_table(table, digits), width="stretch")

    history = season_history(players, group.loc[stint, "player_id"], position)
    show_chart(evolution_chart(history, stint, position, role, theme=NIGHT_THEME), "evolution")
    with st.expander("Ver como tabela", icon=":material/table_chart:"):
        table = history.assign(season=history["season"].map(season_label), league=history["league"].map(LEAGUES))
        table = table.rename(
            columns={"season": "Temporada", "league": "Liga", "clubs": "Clube", "minutes": "Minutos", "score": "Nota"}
        )
        st.dataframe(styled_table(table, TABLE_DIGITS), hide_index=True, width="stretch")


def show_limits() -> None:
    """Limitações do método, com os parâmetros vindos do código para o texto não envelhecer."""
    first, last = season_label(SEASONS[0]), season_label(SEASONS[-1])
    with st.expander("Limitações e fontes", icon=":material/info:"):
        st.markdown(
            f"""
- **Nota:** mede produção estatística por 90 minutos, comparada com a mesma posição na mesma liga e temporada, e não contexto tático. Notas de ligas diferentes não estão na mesma escala.
- **Amostra:** só entra quem jogou {MIN_MINUTES} minutos ou mais na posição na temporada.
- **Valor de mercado:** é uma estimativa do Transfermarkt, e não o preço da transferência. É uma foto de 2025, por isso o orçamento só vale em {season_label(CURRENT_SEASON)}; em temporadas anteriores, o valor mostrado é o atual.
- **Ligação com o Transfermarkt:** feita por nome, ano de nascimento e liga, aceitando só correspondências seguras. Quem não foi ligado aparece como "sem valor" e não é descartado pelo orçamento.
- **Salário:** estimativa publicada pelo FBref, mostrada só em {season_label(CURRENT_SEASON)}.
- **Indicação:** é um ponto de partida para o scouting, e não uma recomendação final.
- **Fontes:** FBref ({first} a {last}, cinco grandes ligas) e Transfermarkt.
"""
        )


def value_coverage(players: pd.DataFrame, scope: Scope) -> float:
    """Fração das passagens avaliadas da liga-temporada com valor de mercado conhecido."""
    scoped = in_scope(players, scope).drop_duplicates("stint")
    return float(scoped["value_eur_m"].notna().mean()) if len(scoped) else 0.0


def show_header(players: pd.DataFrame, scenario: Scenario) -> None:
    st.html(HERO_HTML)
    coverage = format_number(value_coverage(players, scenario.scope) * 100, 0)
    st.markdown(
        f":green-badge[:material/sports_soccer: {scope_label(*scenario.scope)}] "
        f":gray-badge[:material/timer: {MIN_MINUTES} minutos ou mais] "
        f":gray-badge[:material/euro: valor conhecido para {coverage}% dos jogadores]"
    )


def _age_filter(players: pd.DataFrame) -> tuple[float, float] | None:
    """Faixa de idade; a faixa inteira equivale a não filtrar, e o título não a menciona."""
    youngest, oldest = int(players["Age"].min()), int(players["Age"].max())
    low, high = st.slider("Faixa de idade", youngest, oldest, (youngest, oldest), AGE_STEP)
    return None if (low, high) == (youngest, oldest) else (float(low), float(high))


def show_scenario(players: pd.DataFrame) -> tuple[Scenario, pd.DataFrame]:
    """Desenha os filtros na barra lateral e devolve o cenário escolhido e o diagnóstico do clube."""
    with st.sidebar:
        st.subheader("Cenário", anchor=False)
        leagues = list(LEAGUES)
        league = st.selectbox("Liga", leagues, index=leagues.index(CASE_LEAGUE), format_func=LEAGUES.get)
        seasons = list(reversed(SEASONS))
        season = st.selectbox("Temporada", seasons, index=seasons.index(CASE_SEASON), format_func=season_label)
        scope = Scope(league, season)
        clubs = sorted(in_scope(players, scope)["Squad"].unique())
        club = st.selectbox("Clube", clubs, index=clubs.index(CASE_CLUB) if CASE_CLUB in clubs else 0)
        diagnosis = diagnose_club(players, scope, club)
        position = st.selectbox(
            "Posição (começa pela mais fraca)",
            diagnosis["position_group"].tolist(),
            format_func=lambda code: POSITION_LABELS[code],
        )
        age_range = _age_filter(in_scope(players, scope))
        first_season = previous_season(season) is None
        require_sustained = st.checkbox(
            "Exigir nota acima da média também na temporada anterior",
            disabled=first_season,
            help=SUSTAINED_HELP,
        )
        if first_season:
            st.caption(f"{season_label(season)} é a primeira temporada analisada: não há anterior para comparar.")
        priced = season == CURRENT_SEASON
        use_budget = st.toggle("Limitar ao orçamento", disabled=not priced, help=BUDGET_HELP)
        if not priced:
            st.caption(
                f"O orçamento só vale em {season_label(CURRENT_SEASON)}: o valor do Transfermarkt é de 2025, "
                "e não da época desta temporada."
            )
        budget = None
        if use_budget and priced:
            budget = float(st.slider("Orçamento (€ milhões)", BUDGET_MIN, BUDGET_MAX, CASE_BUDGET_EUR_M, BUDGET_STEP))
        st.divider()
        st.markdown("**Como ler**")
        st.html(legend_html(NIGHT_THEME))
        st.divider()
        st.caption("Produto de visualização da disciplina GDCOC0096 (UFPB).")
    return Scenario(scope, club, position, age_range, require_sustained, budget), diagnosis


def main() -> None:
    st.set_page_config(page_title="Onde reforçar", page_icon=":material/sports_soccer:", layout="wide")
    st.logo(str(EMBLEM_PATH), size="large")
    players = load_data().players

    scenario, diagnosis = show_scenario(players)
    result = shortlist(
        players,
        scenario.scope,
        scenario.club,
        scenario.position,
        age_range=scenario.age_range,
        budget_eur_m=scenario.budget_eur_m,
        require_sustained=scenario.require_sustained,
    )
    show_header(players, scenario)

    first, second, third, fourth = st.tabs(
        [
            ":material/stadium: 1. Diagnóstico",
            ":material/query_stats: 2. Mercado",
            ":material/compare_arrows: 3. Decisão",
            ":material/person_search: 4. Jogadores",
        ]
    )
    with first:
        show_diagnosis(players, diagnosis, scenario)
    with second:
        show_market(players, result, scenario)
    with third:
        show_decision(players, result.picks, scenario)
    with fourth:
        show_players(players, result.picks, scenario)
    show_limits()


if __name__ == "__main__":
    main()
