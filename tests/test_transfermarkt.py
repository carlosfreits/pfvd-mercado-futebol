"""Testes da leitura do Transfermarkt e da ligação com o FBref."""

import math
from pathlib import Path

import pandas as pd
import pytest

from src.transfermarkt import (
    CONFIDENCE_HIGH,
    CONFIDENCE_MEDIUM,
    FORMAT_EN,
    FORMAT_PT,
    TRANSFERMARKT_SUBDIR,
    link_players,
    market_coverage,
    normalize_name,
    parse_value,
    player_table,
    read_transfermarkt,
    tm_players,
    with_market_values,
)

COLUMNS = ["", "Name", "ID", "Value", "Value last updated", "DOB", "Age", "Height (m)", "Nationality", "Position", "Team"]


def _write(root: Path, league: str, season: str, rows: list[list[object]]) -> None:
    folder = root / TRANSFERMARKT_SUBDIR / league / season
    folder.mkdir(parents=True)
    pd.DataFrame(rows, columns=COLUMNS).to_csv(folder / "jogadores.csv", index=False)


def test_read_transfermarkt_marks_scope_and_format(tmp_path: Path) -> None:
    _write(tmp_path, "Premier_League", "2021-2022", [
        [0, "Jogador A", 1, "€35.00m", "May 30, 2025", "Jun 22, 1996", 29, 1.89, "Spain", "Centre-Back", "Arsenal"],
    ])
    _write(tmp_path, "La_Liga", "2023-2024", [
        [0, "Jogador B", 2, "€7.00", None, None, 30, 1.82, "Espanha", "Zagueiro", "Athletic Club"],
    ])
    raw = read_transfermarkt(tmp_path, leagues=["Premier_League", "La_Liga"])
    assert raw.set_index("ID")["source_format"].to_dict() == {1: FORMAT_EN, 2: FORMAT_PT}
    assert raw.set_index("ID")[["league", "season"]].loc[2].tolist() == ["La_Liga", "2023-2024"]
    assert "Unnamed: 0" not in raw.columns


@pytest.mark.parametrize(
    ("raw", "source_format", "expected"),
    [
        ("€35.00m", FORMAT_EN, 35.0),
        ("€500k", FORMAT_EN, 0.5),
        ("€50k", FORMAT_EN, 0.05),
        ("€7.00", FORMAT_PT, 7.0),
        ("€140.00", FORMAT_PT, 140.0),
        ("€200", FORMAT_PT, 0.2),
        ("€10", FORMAT_PT, 0.01),
    ],
)
def test_parse_value_converts_both_formats_to_millions(raw: str, source_format: str, expected: float) -> None:
    assert parse_value(raw, source_format) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("raw", "source_format"),
    [("€300", FORMAT_EN), ("€1.50", FORMAT_EN), ("€35.00m", FORMAT_PT), ("", FORMAT_PT), (None, FORMAT_EN), (math.nan, FORMAT_PT)],
)
def test_parse_value_rejects_values_outside_the_format(raw: object, source_format: str) -> None:
    assert math.isnan(parse_value(raw, source_format))


def _raw(rows: list[dict[str, object]]) -> pd.DataFrame:
    base = {"Value last updated": None, "DOB": None, "Age": 25, "Height (m)": 1.8, "Nationality": "X",
            "Position": "Centre-Back", "Team": "Clube", "league": "Premier_League", "season": "2024-2025"}
    return pd.DataFrame([{**base, **row} for row in rows])


def test_player_table_keeps_one_informative_row_per_id() -> None:
    raw = _raw([
        {"ID": 1, "Name": "Casemiro", "Value": "€10.00m", "Value last updated": "May 30, 2025", "DOB": "Feb 23, 1992",
         "Position": "Posição não encontrada", "source_format": FORMAT_EN},
        {"ID": 1, "Name": "Casemiro", "Value": "€10.00m", "Value last updated": "May 30, 2025", "DOB": "Feb 23, 1992",
         "Position": "Defensive Midfield", "source_format": FORMAT_EN, "league": "La_Liga", "season": "2021-2022"},
        {"ID": 1, "Name": "Casemiro", "Value": "€10.00", "Position": "Volante", "source_format": FORMAT_PT},
        {"ID": 2, "Name": "Nome não encontrado", "Value": None, "source_format": FORMAT_PT},
        {"ID": 3, "Name": "Sem Posição", "Value": "€200", "Position": "Posição não encontrada", "source_format": FORMAT_PT},
    ])
    table = player_table(raw).set_index("ID")
    assert list(table.index) == [1, 3]
    assert table.loc[1, "Position"] == "Defensive Midfield"
    assert table.loc[1, "value_eur_m"] == 10.0
    assert table.loc[1, "leagues"] == "La_Liga;Premier_League"
    assert pd.isna(table.loc[3, "Position"])
    assert table.loc[3, "value_eur_m"] == pytest.approx(0.2)


def test_tm_players_marks_exact_and_approximate_birth_years() -> None:
    raw = _raw([
        {"ID": 1, "Name": "Inglês", "Value": "€1.00m", "DOB": "Jun 22, 1996", "Age": 29, "source_format": FORMAT_EN,
         "Value last updated": "May 30, 2025"},
        {"ID": 2, "Name": "Português", "Value": "€1.00", "Age": 30, "source_format": FORMAT_PT},
    ])
    table = tm_players(raw).set_index("tm_id")
    assert table.loc[1, ["birth_year", "birth_year_exact"]].tolist() == [1996, True]
    assert table.loc[2, ["birth_year", "birth_year_exact"]].tolist() == [1995, False]
    assert str(table.loc[1, "value_updated"]) == "2025-05-30"
    assert pd.isna(table.loc[2, "value_updated"])


def test_normalize_name_removes_accents_and_punctuation() -> None:
    assert normalize_name("Fábio  O'Shea-Muñoz") == "fabio o shea munoz"


def _fbref(rows: list[tuple[str, str, float, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["player_id", "Player", "Born", "league"])


def _market(rows: list[tuple[int, str, float, bool, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["tm_id", "tm_name", "birth_year", "birth_year_exact", "leagues"])


def _linked(fbref: pd.DataFrame, market: pd.DataFrame) -> dict[str, int]:
    return link_players(fbref, market).set_index("player_id")["tm_id"].to_dict()


def test_link_requires_the_same_exact_birth_year() -> None:
    fbref = _fbref([("a", "João Silva", 2000, "La_Liga")])
    assert _linked(fbref, _market([(1, "Joao Silva", 1999, True, "La_Liga")])) == {}
    assert _linked(fbref, _market([(1, "Joao Silva", 2000, True, "La_Liga")])) == {"a": 1}


def test_link_accepts_one_year_of_difference_when_only_the_age_is_known() -> None:
    fbref = _fbref([("a", "João Silva", 2000, "La_Liga")])
    assert _linked(fbref, _market([(1, "Joao Silva", 1999, False, "La_Liga")])) == {"a": 1}
    assert _linked(fbref, _market([(1, "Joao Silva", 1998, False, "La_Liga")])) == {}


def test_link_requires_a_league_in_common() -> None:
    fbref = _fbref([("a", "João Silva", 2000, "La_Liga"), ("a", "João Silva", 2000, "Ligue_1")])
    assert _linked(fbref, _market([(1, "Joao Silva", 2000, True, "Ligue_1;Serie_A_TIM")])) == {"a": 1}
    assert _linked(fbref, _market([(1, "Joao Silva", 2000, True, "Bundesliga")])) == {}


def test_single_word_names_need_the_same_name_and_exact_year() -> None:
    fbref = _fbref([("a", "Marcelo Hermes", 1995, "Serie_A_TIM"), ("b", "Rodri", 1996, "La_Liga")])
    market = _market([(1, "Marcelo", 1995, True, "Serie_A_TIM"), (2, "Rodri", 1996, False, "La_Liga")])
    assert _linked(fbref, market) == {}
    assert _linked(fbref, _market([(2, "Rodri", 1996, True, "La_Liga")])) == {"b": 2}


def test_multi_word_name_inside_another_needs_exact_year_and_gets_medium_confidence() -> None:
    fbref = _fbref([("a", "José Luis Gayà", 1995, "La_Liga")])
    links = link_players(fbref, _market([(1, "José Gayà", 1995, True, "La_Liga")]))
    assert links[["tm_id", "confidence"]].values.tolist() == [[1, CONFIDENCE_MEDIUM]]
    assert _linked(fbref, _market([(1, "José Gayà", 1995, False, "La_Liga")])) == {}


def test_a_tie_for_the_best_candidate_leaves_the_player_unlinked() -> None:
    fbref = _fbref([("a", "Vitinha Silva", 2000, "Serie_A_TIM")])
    market = _market([(1, "Vitinha Silva", 2000, True, "Serie_A_TIM"), (2, "Vitinha Silva", 2000, True, "Serie_A_TIM")])
    assert _linked(fbref, market) == {}


def test_each_transfermarkt_player_goes_to_a_single_fbref_player() -> None:
    fbref = _fbref([("a", "Nico Williams", 2002, "La_Liga"), ("b", "Nico Willians", 2002, "La_Liga")])
    links = link_players(fbref, _market([(1, "Nico Williams", 2002, True, "La_Liga")]))
    assert links[["player_id", "tm_id", "confidence"]].values.tolist() == [["a", 1, CONFIDENCE_HIGH]]


def test_with_market_values_adds_value_only_to_linked_players() -> None:
    players = pd.DataFrame({"player_id": ["a", "a", "b"], "season": ["2023-2024", "2024-2025", "2024-2025"]})
    market = pd.DataFrame(
        {"tm_id": [1], "tm_name": ["A"], "value_eur_m": [12.0], "value_updated": ["2025-05-30"], "tm_club": ["X"],
         "tm_position": ["Centre-Back"]}
    )
    links = pd.DataFrame({"player_id": ["a"], "tm_id": [1], "confidence": [CONFIDENCE_HIGH]})
    joined = with_market_values(players, market, links)
    assert joined["value_eur_m"].tolist()[:2] == [12.0, 12.0]
    assert pd.isna(joined["value_eur_m"].iloc[2])
    assert len(joined) == len(players)


def test_market_coverage_counts_linked_and_valued_stints() -> None:
    players = pd.DataFrame(
        {"league": ["La_Liga"] * 3, "season": ["2024-2025"] * 3, "player_id": ["a", "b", "c"], "Squad": ["X"] * 3}
    )
    market = pd.DataFrame({"tm_id": [1, 2], "value_eur_m": [5.0, math.nan]})
    links = pd.DataFrame({"player_id": ["a", "b"], "tm_id": [1, 2], "confidence": [CONFIDENCE_HIGH, CONFIDENCE_MEDIUM]})
    coverage = market_coverage(players, market, links)
    assert coverage["by_scope"]["La_Liga/2024-2025"] == {"linked": 0.667, "valued": 0.333}
    assert coverage["links_by_confidence"] == {CONFIDENCE_HIGH: 1, CONFIDENCE_MEDIUM: 1}


def test_without_transfermarkt_files_everyone_is_left_without_value(tmp_path: Path) -> None:
    market = tm_players(read_transfermarkt(tmp_path))
    fbref = _fbref([("a", "João Silva", 2000, "La_Liga")]).assign(season="2024-2025", Squad="X")
    links = link_players(fbref, market)
    joined = with_market_values(fbref, market, links)
    assert market.empty and links.empty
    assert joined["value_eur_m"].isna().all() and len(joined) == len(fbref)
    assert market_coverage(fbref, market, links)["rated_stints_with_value"] == 0.0
