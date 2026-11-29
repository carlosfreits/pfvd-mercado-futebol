"""Gráficos de jogador (radar e comparação), mercado e ordenação dos pontos fortes, com a base real."""

import pandas as pd
import pytest

from src.charts import MEDIAN_PERCENTILE, NIGHT_THEME, RadarRole, comparison_chart, market_chart, radar_chart, short_name
from src.prepare import CASE_CLUB, CASE_LEAGUE, CASE_SEASON, load_processed
from src.rating import (
    POSITION_WEIGHTS,
    RARE_EVENT_METRICS,
    lowest_player_metrics,
    percentile_profile,
    rank_player_metrics,
    shortlist,
    squad_floor,
)
from src.scope import Scope, in_scope

SPENCE = "Djed Spence"
AJER = "Kristoffer Ajer"
CASE = Scope(CASE_LEAGUE, CASE_SEASON)


@pytest.fixture(scope="module")
def players() -> pd.DataFrame:
    return load_processed().players


def test_rank_excludes_negative_metrics(players: pd.DataFrame) -> None:
    profile = percentile_profile(players, CASE, "FB", [AJER])
    ranked = rank_player_metrics(profile, AJER, "FB")
    assert "cards_red" not in ranked["metric"].tolist()
    assert ranked["percentile"].is_monotonic_decreasing


def test_lowest_metrics_leave_rare_events_out(players: pd.DataFrame) -> None:
    profile = percentile_profile(players, CASE, "FB", [SPENCE])
    lowest = lowest_player_metrics(profile, SPENCE)
    assert not set(lowest["metric"]) & RARE_EVENT_METRICS
    assert lowest["percentile"].is_monotonic_increasing


def test_radar_plots_the_same_percentiles_as_the_profile(players: pd.DataFrame) -> None:
    profile = percentile_profile(players, CASE, "FB", [SPENCE])
    figure = radar_chart(profile, SPENCE, "FB", RadarRole.PICK, theme=NIGHT_THEME)
    median, focus = figure.data

    assert set(median.r) == {MEDIAN_PERCENTILE}
    assert focus.name == SPENCE
    assert focus.r[0] == focus.r[-1]
    assert focus.fill is None
    expected = profile[profile["stint"] == SPENCE].set_index("label")["percentile"]
    for theta, value, row in zip(focus.theta, focus.r, focus.customdata):
        assert expected[row[1]] == value
        assert str(int(value)) in theta


def test_rare_events_show_as_counts_instead_of_percentiles(players: pd.DataFrame) -> None:
    profile = percentile_profile(players, CASE, "FB", [SPENCE, AJER])
    radar = radar_chart(profile, SPENCE, "FB", RadarRole.PICK, theme=NIGHT_THEME)
    dots = comparison_chart(profile, SPENCE, AJER, theme=NIGHT_THEME)
    assert not any("Cartões" in theta for theta in radar.data[1].theta)
    assert "Cartões vermelhos" not in list(dots.data[1].y)
    assert "cartões vermelhos na temporada: Spence" in dots.layout.meta["subtitle"]


def test_comparison_keeps_the_fixed_visual_encoding(players: pd.DataFrame) -> None:
    profile = percentile_profile(players, CASE, "FB", [SPENCE, AJER])
    figure = comparison_chart(profile, SPENCE, AJER, theme=NIGHT_THEME)
    _, candidate, incumbent = figure.data
    assert (candidate.name, incumbent.name) == (SPENCE, AJER)
    assert (candidate.marker.color, candidate.marker.symbol) == (NIGHT_THEME.pick, "circle")
    assert (incumbent.marker.color, incumbent.marker.symbol) == (NIGHT_THEME.club, "diamond")


@pytest.mark.parametrize("role", list(RadarRole))
def test_two_players_of_the_same_group_get_different_color_and_shape(players: pd.DataFrame, role: RadarRole) -> None:
    profile = percentile_profile(players, CASE, "FB", [SPENCE, AJER])
    figure = comparison_chart(profile, SPENCE, AJER, NIGHT_THEME, role, role)
    _, first, second = figure.data
    assert first.marker.color != second.marker.color
    assert first.marker.symbol != second.marker.symbol


def test_market_chart_marks_every_pick_above_the_squad_average(players: pd.DataFrame) -> None:
    picks = shortlist(players, CASE, CASE_CLUB, "FB", age_range=(18.0, 30.0)).picks
    figure = market_chart(players, CASE, picks, CASE_CLUB, "FB", (18.0, 30.0), theme=NIGHT_THEME)
    floor = squad_floor(players, CASE, CASE_CLUB, "FB")
    assert any(shape.y0 == shape.y1 == floor for shape in figure.layout.shapes)
    assert (picks["score"] > floor).all()
    assert SPENCE in set(picks["stint"])


def test_short_name_keeps_the_club_of_homonyms() -> None:
    assert short_name(SPENCE) == "Spence"
    assert short_name("Danilo (Juventus)") == "Danilo (Juventus)"


def test_radar_renders_for_every_player_of_every_position(players: pd.DataFrame) -> None:
    scoped = in_scope(players, CASE)
    for position in POSITION_WEIGHTS:
        for stint in scoped.loc[scoped["position_group"] == position, "stint"].unique():
            profile = percentile_profile(players, CASE, position, [stint])
            figure = radar_chart(profile, stint, position, RadarRole.OTHER, theme=NIGHT_THEME)
            assert figure.layout.meta["headline"].startswith(stint)
