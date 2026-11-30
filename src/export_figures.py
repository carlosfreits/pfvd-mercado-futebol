"""Gera as figuras do artigo e os números citados no texto.

Uso: `uv run python -m src.export_figures`
"""

from __future__ import annotations

import json
import logging

import pandas as pd

from src.charts import (
    FIGURE_WIDTH,
    RadarRole,
    comparison_chart,
    diagnosis_chart,
    diagnosis_history_chart,
    evolution_chart,
    market_chart,
    other_leagues_chart,
)
from src.prepare import CASE_CLUB, CASE_LEAGUE, CASE_SEASON, ROOT, load_processed
from src.rating import (
    diagnose_club,
    diagnosis_history,
    incumbent,
    league_highlights,
    percentile_profile,
    season_history,
    shortlist,
)
from src.scope import LEAGUES, Scope, in_scope
from src.transfermarkt import with_market_values

logger = logging.getLogger(__name__)

OUTPUT_DIR = ROOT / "article" / "figures"
FACTS_PATH = ROOT / "article" / "facts.json"
CASE_SCOPE = Scope(CASE_LEAGUE, CASE_SEASON)
CASE_POSITION = "FB"
CASE_BUDGET_EUR_M = 25.0
EXPORT_SCALE = 2
# O kaleido registra cada arquivo temporário em INFO; só os avisos interessam.
QUIET_LOGGERS = ("kaleido", "choreographer")
PICK_COLUMNS = ["stint", "Squad", "Age", "minutes", "score", "value_eur_m"]


def value_coverage_by_league(players: pd.DataFrame) -> dict[str, float]:
    """Fração das passagens avaliadas na temporada do caso com valor de mercado conhecido, por liga."""
    stints = players[players["season"] == CASE_SEASON].drop_duplicates(["league", "stint"])
    return {league: round(float(group["value_eur_m"].notna().mean()), 3) for league, group in stints.groupby("league")}


def _records(frame: pd.DataFrame) -> list[dict[str, object]]:
    """Linhas em JSON, com valor ausente como `null` em vez de NaN."""
    return json.loads(frame.to_json(orient="records", force_ascii=False))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for noisy in QUIET_LOGGERS:
        logging.getLogger(noisy).setLevel(logging.WARNING)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_processed()
    players = with_market_values(data.players, data.tm_players, data.tm_links)

    diagnosis = diagnose_club(players, CASE_SCOPE, CASE_CLUB)
    history = diagnosis_history(players, CASE_LEAGUE, CASE_CLUB)
    result = shortlist(players, CASE_SCOPE, CASE_CLUB, CASE_POSITION, budget_eur_m=CASE_BUDGET_EUR_M)
    current = incumbent(players, CASE_SCOPE, CASE_CLUB, CASE_POSITION)
    candidate = str(result.picks["stint"].iloc[0])
    profile = percentile_profile(players, CASE_SCOPE, CASE_POSITION, [candidate, current])
    others = [league for league in LEAGUES if league != CASE_LEAGUE]
    highlights = league_highlights(players, CASE_SEASON, CASE_POSITION, others, budget_eur_m=CASE_BUDGET_EUR_M)
    scoped = in_scope(players, CASE_SCOPE)
    candidate_id = scoped.loc[scoped["stint"] == candidate, "player_id"].iloc[0]
    evolution = season_history(players, candidate_id, CASE_POSITION)

    figures = {
        "fig1_diagnostico.png": diagnosis_chart(players, CASE_SCOPE, diagnosis, CASE_CLUB),
        "fig2_mercado.png": market_chart(
            players,
            CASE_SCOPE,
            result.picks,
            CASE_CLUB,
            CASE_POSITION,
            budget_eur_m=CASE_BUDGET_EUR_M,
            unpriced=result.unpriced,
        ),
        "fig3_decisao.png": comparison_chart(profile, candidate, current),
        "fig4_historico.png": diagnosis_history_chart(history, CASE_SCOPE, CASE_CLUB),
        "fig5_outras_ligas.png": other_leagues_chart(
            players, CASE_SEASON, CASE_POSITION, others, highlights, budget_eur_m=CASE_BUDGET_EUR_M
        ),
        "fig6_evolucao.png": evolution_chart(evolution, candidate, CASE_POSITION, RadarRole.PICK),
    }
    for name, figure in figures.items():
        figure.write_image(OUTPUT_DIR / name, width=FIGURE_WIDTH, scale=EXPORT_SCALE)
        logger.info("Figura gerada: %s", name)

    case_history = history[history["position_group"] == CASE_POSITION]
    facts = {
        "report": data.report,
        "case": {
            "league": CASE_LEAGUE,
            "season": CASE_SEASON,
            "club": CASE_CLUB,
            "position": CASE_POSITION,
            "budget_eur_m": CASE_BUDGET_EUR_M,
            "incumbent": current,
            "candidate": candidate,
        },
        "diagnosis": _records(diagnosis),
        "position_gap_by_season": {
            season: None if pd.isna(gap) else round(float(gap), 1)
            for season, gap in zip(case_history["season"], case_history["gap"])
        },
        "picks": _records(result.picks[PICK_COLUMNS]),
        "unpriced": result.unpriced["stint"].tolist(),
        "other_league_highlights": _records(highlights[["league", *PICK_COLUMNS]]),
        "candidate_history": _records(evolution),
        "value_coverage_by_league": value_coverage_by_league(players),
    }
    FACTS_PATH.write_text(json.dumps(facts, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    logger.info("Números do artigo: %s", FACTS_PATH.name)


if __name__ == "__main__":
    main()
