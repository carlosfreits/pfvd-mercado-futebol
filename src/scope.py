"""Ligas e temporadas analisadas, e o recorte de uma liga numa temporada.

A nota, o diagnóstico e as indicações valem dentro de uma liga-temporada, porque as
ligas não estão na mesma escala. Este módulo não depende dos outros do projeto.
"""

from __future__ import annotations

from typing import NamedTuple

import pandas as pd

# Pasta de cada liga nos dados brutos e o nome mostrado ao usuário. O Brasileirão
# fica de fora: a temporada 2025 está pela metade e o calendário é outro.
LEAGUES = {
    "Premier_League": "Premier League",
    "La_Liga": "La Liga",
    "Bundesliga": "Bundesliga",
    "Serie_A_TIM": "Serie A",
    "Ligue_1": "Ligue 1",
}
SEASONS = ("2020-2021", "2021-2022", "2022-2023", "2023-2024", "2024-2025")
# Única temporada em que o valor do Transfermarkt (atualizado entre maio e outubro
# de 2025) é da mesma época do desempenho. Só nela o orçamento pode ser usado.
CURRENT_SEASON = SEASONS[-1]
SCOPE_COLUMNS = ["league", "season"]


class Scope(NamedTuple):
    """Uma liga numa temporada, como `Scope("Premier_League", "2024-2025")`."""

    league: str
    season: str


def in_scope(players: pd.DataFrame, scope: Scope) -> pd.DataFrame:
    """Recorta a base para uma liga-temporada, onde a nota tem a mesma escala."""
    return players[(players["league"] == scope.league) & (players["season"] == scope.season)]


def previous_season(season: str) -> str | None:
    """Temporada anterior dentro do período analisado; `None` para a primeira."""
    index = SEASONS.index(season)
    return SEASONS[index - 1] if index > 0 else None


def season_label(season: str) -> str:
    """Encurta `2024-2025` para `2024-25`, como nas publicações esportivas."""
    start, end = season.split("-")
    return f"{start}-{end[-2:]}"


def scope_label(league: str, season: str) -> str:
    """Nome da liga e da temporada para títulos e textos, como `Premier League 2024-25`."""
    return f"{LEAGUES[league]} {season_label(season)}"
