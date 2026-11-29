"""Testes de fumaça dos gráficos com dados sintéticos, sem depender da base real."""

import numpy as np
import pandas as pd
import pytest

from src.charts import NIGHT_THEME, diagnosis_chart
from src.rating import MIN_MINUTES, POSITION_WEIGHTS, add_scores, diagnose_club
from src.scope import Scope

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
