"""Formatadores usados nos cartões e nas tabelas do dashboard."""

import math

import pandas as pd

from src.ui import MISSING_LABEL, format_eur_m, format_number, market_note, player_facts, stint_option, styled_table, weekly_wage


def test_format_number_uses_portuguese_separators_and_real_minus() -> None:
    assert format_number(1438.5) == "1.438,5"
    assert format_number(-14.2) == "−14,2"
    assert format_number(0.484, 2) == "0,48"


def test_missing_values_never_show_as_nan() -> None:
    assert format_number(math.nan) == MISSING_LABEL
    assert format_number(None) == MISSING_LABEL
    assert format_eur_m(math.nan) == MISSING_LABEL


def test_format_eur_m_adds_currency_and_unit() -> None:
    assert format_eur_m(20.0) == "€20,0 mi"


def test_player_facts_summarizes_club_age_and_minutes() -> None:
    player = {"Squad": "Brentford", "Age": 26.0, "minutes": 1438.0}
    assert player_facts(player) == "Brentford · 26 anos · 1.438 min"


def test_styled_table_formats_display_and_keeps_numeric_data() -> None:
    table = pd.DataFrame({"Jogador": ["A", "B"], "Nota": [68.34, math.nan], "Minutos": [1438.0, 900.0]})
    styled = styled_table(table, {"Minutos": 0})
    html = styled.to_html()
    assert "68,3" in html
    assert "1.438" in html
    assert MISSING_LABEL in html
    assert styled.data["Nota"].iloc[0] == 68.34


def test_stint_option_adds_the_club_only_once() -> None:
    assert stint_option({"stint": "Djed Spence", "Player": "Djed Spence", "Squad": "Tottenham"}) == "Djed Spence (Tottenham)"
    assert stint_option({"stint": "Danilo (Juventus)", "Player": "Danilo", "Squad": "Juventus"}) == "Danilo (Juventus)"


def test_market_note_says_when_there_is_no_link() -> None:
    assert market_note({"tm_id": float("nan"), "season": "2024-2025"}) == "Sem dado no Transfermarkt."


def test_market_note_warns_that_old_seasons_show_the_current_value() -> None:
    player = {"tm_id": 1, "value_updated": "2025-06-17", "tm_club": "Inter", "season": "2022-2023"}
    note = market_note(player)
    assert "17/06/2025" in note and "clube atual: Inter" in note
    assert "não o da época" in note
    assert "não o da época" not in market_note({**player, "season": "2024-2025"})


def test_weekly_wage_only_shows_in_the_current_season() -> None:
    player = {"wages_euros_weekly": 57993.0, "season": "2024-2025"}
    assert weekly_wage(player) == "€58 mil (est.)"
    assert weekly_wage({**player, "season": "2023-2024"}) is None
    assert weekly_wage({**player, "wages_euros_weekly": float("nan")}) is None
