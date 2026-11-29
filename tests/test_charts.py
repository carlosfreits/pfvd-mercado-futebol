"""Testes de fumaça dos gráficos com dados sintéticos, sem depender da base real."""

import numpy as np
import pandas as pd
import pytest

from src.charts import (
    AGE_JITTER,
    ARTICLE_THEME,
    FADED_OPACITY,
    MISSING_CELL,
    NIGHT_THEME,
    ChartTheme,
    RadarRole,
    _cell_ink,
    _contrast,
    _diverging_rgb,
    _league_segments,
    _market_headline,
    _rgb,
    diagnosis_chart,
    diagnosis_history_chart,
    evolution_chart,
    market_chart,
    other_leagues_chart,
)
from src.rating import (
    HIGHLIGHT_SCORE,
    MIN_MINUTES,
    POSITION_WEIGHTS,
    add_scores,
    diagnose_club,
    diagnosis_history,
    league_highlights,
    season_history,
    shortlist,
    squad_floor,
)
from src.scope import SEASONS, Scope

CASE = Scope("Premier_League", "2024-2025")
CLUB = "Caso"
POSITIONS = {"CB": "DF (CB)", "FB": "DF (FB)"}


def _synthetic(seasons: tuple[str, ...] = ("2023-2024", "2024-2025"), leagues: tuple[str, ...] = ("Premier_League",)) -> pd.DataFrame:
    """Quatro clubes com quatro jogadores por posição em cada liga-temporada, com métricas aleatórias."""
    rng = np.random.default_rng(1)
    metrics = sorted({metric for position in POSITIONS for metric in POSITION_WEIGHTS[position]})
    rows = []
    for league in leagues:
        for season in seasons:
            for club in (CLUB, "A", "B", "C"):
                for position, detail in POSITIONS.items():
                    for number in range(4):
                        name = f"{club}-{position}-{number}"
                        rows.append(
                            {
                                "league": league,
                                "season": season,
                                "player_id": f"{league}-{name}",
                                "Player": name,
                                "stint": name,
                                "Squad": club,
                                "Pos": "DF",
                                "position": detail,
                                "Age": float(20 + number * 4),
                                "Born": 2000.0 - number * 4,
                                "minutes": float(MIN_MINUTES + 500 * number),
                                **{metric: float(rng.uniform(0, 50)) for metric in metrics},
                            }
                        )
    return add_scores(pd.DataFrame(rows))


@pytest.fixture(scope="module")
def players() -> pd.DataFrame:
    return _synthetic()


def test_diagnosis_subtitle_names_the_chosen_scope(players: pd.DataFrame) -> None:
    figure = diagnosis_chart(players, CASE, diagnose_club(players, CASE, CLUB), CLUB, theme=NIGHT_THEME)
    assert "Premier League 2024-25" in figure.layout.meta["subtitle"]
    other = Scope("Premier_League", "2023-2024")
    figure = diagnosis_chart(players, other, diagnose_club(players, other, CLUB), CLUB, theme=NIGHT_THEME)
    assert "Premier League 2023-24" in figure.layout.meta["subtitle"]


def test_diagnosis_history_marks_gaps_and_writes_every_number() -> None:
    players = _synthetic(seasons=("2023-2024", "2024-2025"))
    history = diagnosis_history(players, "Premier_League", CLUB)
    figure = diagnosis_history_chart(history, CASE, CLUB, theme=NIGHT_THEME)
    texts = [annotation.text for annotation in figure.layout.annotations]
    assert len(texts) == len(POSITION_WEIGHTS) * len(SEASONS)
    assert texts.count(MISSING_CELL) == len(POSITION_WEIGHTS) * len(SEASONS) - 2 * len(POSITIONS)
    heatmap = figure.data[0]
    assert heatmap.zmid == 0 and heatmap.zmin == -heatmap.zmax


@pytest.mark.parametrize("value", [-40.0, -5.0, 0.0, 5.0, 40.0])
def test_cell_numbers_keep_readable_contrast(value: float) -> None:
    for theme in (NIGHT_THEME, ARTICLE_THEME):
        ink = _cell_ink(value, theme)
        assert _contrast(_rgb(ink), _diverging_rgb(value, theme)) >= 4.5


def test_market_chart_plots_score_by_age_with_the_squad_floor(players: pd.DataFrame) -> None:
    picks = shortlist(players, CASE, CLUB, "FB").picks
    figure = market_chart(players, CASE, picks, CLUB, "FB", age_range=(20.0, 28.0), theme=NIGHT_THEME)
    floor = squad_floor(players, CASE, CLUB, "FB")
    assert any(shape.y0 == shape.y1 == floor for shape in figure.layout.shapes)
    assert figure.layout.xaxis.title.text == "Idade (anos)"
    assert not any("esperado" in (trace.name or "").lower() for trace in figure.data)
    plotted = next(trace for trace in figure.data if trace.name == "Indicados pelas regras")
    assert len(plotted.x) == len(picks)
    assert all(abs(x - age) <= AGE_JITTER for x, age in zip(plotted.x, picks["Age"]))


def test_market_chart_with_budget_separates_value_situations(players: pd.DataFrame) -> None:
    values = np.where(players.index % 3 == 0, np.nan, np.where(players.index % 3 == 1, 5.0, 80.0))
    priced = players.assign(value_eur_m=values)
    result = shortlist(priced, CASE, CLUB, "FB", budget_eur_m=20.0)
    figure = market_chart(priced, CASE, result.picks, CLUB, "FB", None, NIGHT_THEME, 20.0, result.unpriced)
    names = {trace.name: trace for trace in figure.data}
    assert names["Acima do orçamento"].marker.opacity == FADED_OPACITY
    assert names["Sem valor no Transfermarkt"].marker.symbol == "circle-open"
    if not result.unpriced.empty:
        assert names["Atende às regras, sem valor conhecido"].marker.symbol == "circle-open"
    assert "até €20 mi" in figure.layout.meta["headline"] or figure.layout.meta["headline"].startswith("Nenhuma")


def test_market_headline_lists_every_rule() -> None:
    assert _market_headline(2, "FB", ["nota acima do elenco", "18 a 30 anos", "até €25 mi"]) == (
        "2 opções para lateral: nota acima do elenco, 18 a 30 anos e até €25 mi"
    )
    assert _market_headline(1, "CB", ["nota acima do elenco"]) == "1 opção para zagueiro: nota acima do elenco"


def test_other_leagues_chart_draws_one_panel_per_league_with_the_same_score_axis() -> None:
    leagues = ["La_Liga", "Bundesliga"]
    players = _synthetic(seasons=("2024-2025",), leagues=tuple(leagues))
    highlights = league_highlights(players, "2024-2025", "FB", leagues)
    figure = other_leagues_chart(players, "2024-2025", "FB", leagues, highlights, theme=NIGHT_THEME)
    titles = [annotation.text for annotation in figure.layout.annotations]
    assert titles[:2] == ["La Liga", "Bundesliga"]
    assert figure.layout.yaxis.range == figure.layout.yaxis2.range == (0, 105)
    assert all(shape.y0 == HIGHLIGHT_SCORE for shape in figure.layout.shapes if shape.type == "line")
    legend_names = [trace.name for trace in figure.data if trace.showlegend]
    assert len(legend_names) == len(set(legend_names))


def test_evolution_breaks_the_line_on_league_change_and_missing_season() -> None:
    history = pd.DataFrame(
        {
            "league": ["Premier_League", "Premier_League", "La_Liga", "La_Liga"],
            "season": ["2020-2021", "2021-2022", "2022-2023", "2024-2025"],
            "clubs": ["A", "A", "B", "B"],
            "minutes": [1000.0] * 4,
            "score": [40.0, 55.0, 60.0, 70.0],
        }
    )
    assert [len(segment) for segment in _league_segments(history)] == [2, 1, 1]
    figure = evolution_chart(history, "Jogador", "FB", RadarRole.PICK, theme=NIGHT_THEME)
    assert len(figure.data) == 3
    assert [annotation.text for annotation in figure.layout.annotations] == ["Premier League", "La Liga", "La Liga"]
    assert figure.layout.meta["headline"] == "Jogador: acima da média como lateral em 3 de 4 temporadas avaliadas"


@pytest.mark.parametrize("theme", [ARTICLE_THEME, NIGHT_THEME])
def test_every_new_chart_renders_in_both_themes(players: pd.DataFrame, theme: ChartTheme) -> None:
    history = diagnosis_history(players, "Premier_League", CLUB)
    result = shortlist(players, CASE, CLUB, "FB", age_range=(18.0, 30.0))
    player_id = players.loc[players["stint"] == result.picks["stint"].iloc[0], "player_id"].iloc[0]
    highlights = league_highlights(players, CASE.season, "FB", ["Premier_League"])
    figures = [
        diagnosis_chart(players, CASE, diagnose_club(players, CASE, CLUB), CLUB, theme=theme),
        diagnosis_history_chart(history, CASE, CLUB, theme=theme),
        market_chart(players, CASE, result.picks, CLUB, "FB", (18.0, 30.0), theme=theme),
        other_leagues_chart(players, CASE.season, "FB", ["Premier_League"], highlights, theme=theme),
        evolution_chart(season_history(players, player_id, "FB"), "Jogador", "FB", RadarRole.PICK, theme=theme),
    ]
    for figure in figures:
        assert figure.layout.paper_bgcolor == theme.surface
        assert figure.layout.meta["headline"]
        figure.to_json()
