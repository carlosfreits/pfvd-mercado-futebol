"""Testes da leitura do Transfermarkt e da ligação com o FBref."""

import math
from pathlib import Path

import pandas as pd
import pytest

from src.transfermarkt import (
    FORMAT_EN,
    FORMAT_PT,
    TRANSFERMARKT_SUBDIR,
    parse_value,
    player_table,
    read_transfermarkt,
    tm_players,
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
