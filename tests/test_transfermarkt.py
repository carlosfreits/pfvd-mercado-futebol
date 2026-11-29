"""Testes da leitura do Transfermarkt e da ligação com o FBref."""

import math
from pathlib import Path

import pandas as pd
import pytest

from src.transfermarkt import FORMAT_EN, FORMAT_PT, TRANSFERMARKT_SUBDIR, parse_value, read_transfermarkt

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
