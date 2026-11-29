"""Limpa e une FBref e Transfermarkt, gerando a base usada no artigo e no dashboard.

Uso: `uv run python -m src.prepare`
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

import pandas as pd
from rapidfuzz import fuzz
from unidecode import unidecode

from src.rating import POSITION_WEIGHTS, add_scores

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
FBREF_PLAYERS_SUBDIR = Path("FbRef") / "player_data"
FBREF_SQUADS_SUBDIR = Path("FbRef_squads")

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
# de 2025) é da mesma época do desempenho.
CURRENT_SEASON = SEASONS[-1]

CASE_LEAGUE = "Premier_League"
CASE_SEASON = CURRENT_SEASON
CASE_CLUB = "Brentford"
LEAGUE_LABEL = "Premier League 2024-25"

NAME_SCORE_CUTOFF = 85.0
MIN_CLUB_COVERAGE = 0.6
IDENTITY_COLUMNS = ["Player", "Nation", "Pos", "position", "Squad", "Age", "Born", "minutes", "player_link"]
PLAYER_ID_PATTERN = r"/players/([0-9a-f]{8})/"
# Salário semanal estimado, do perfil atual do jogador. Só é mostrado em 2024-25.
EXTRA_COLUMNS = ["wages_euros_weekly"]
METRIC_COLUMNS = sorted({metric for weights in POSITION_WEIGHTS.values() for metric in weights})
# Colunas da classificação de cada time, renomeadas sem o sufixo da tabela de origem.
TEAM_COLUMNS = {
    "squad": "Squad",
    "rank_res": "rank",
    "points_res": "points",
    "games_res": "games",
    "wins_res": "wins",
    "ties_res": "ties",
    "losses_res": "losses",
    "goals_for_res": "goals_for",
    "goals_against_res": "goals_against",
    "xg_for_res": "xg_for",
    "xg_against_res": "xg_against",
    "possession_std": "possession",
}
SCOPE_COLUMNS = ["league", "season"]
MINUTES_PER_GAME = 90
# Uma passagem é um jogador em um clube numa liga-temporada; quem troca de clube no meio da temporada tem duas.
STINT_KEY = [*SCOPE_COLUMNS, "player_id", "Squad"]
MATCH_COLUMNS = ["tm_id", "tm_name", "tm_club", "value_eur_m", "value_updated", "match_score"]
VALUE_PATTERN = re.compile(r"^€(\d+(?:\.\d+)?)([mk])$")
UNIT_TO_MILLIONS = {"m": 1.0, "k": 0.001}
TM_TO_FBREF_CLUB = {
    "Man Utd": "Manchester Utd",
    "Man City": "Manchester City",
    "Nott'm Forest": "Nott'ham Forest",
    "Newcastle": "Newcastle Utd",
}


def season_label(season: str) -> str:
    """Encurta `2024-2025` para `2024-25`, como nas publicações esportivas."""
    start, end = season.split("-")
    return f"{start}-{end[-2:]}"


def scope_label(league: str, season: str) -> str:
    """Nome da liga e da temporada para títulos e textos, como `Premier League 2024-25`."""
    return f"{LEAGUES[league]} {season_label(season)}"


def parse_value(raw: object) -> float:
    """Converte `€35.00m` ou `€500k` em milhões de euros; o resto vira NaN.

    Valores sem unidade são rejeitados de propósito: `€300` pode significar 300 mil,
    e adivinhar a unidade distorceria a escala em até mil vezes.
    """
    match = VALUE_PATTERN.match(str(raw).strip())
    if match is None:
        return math.nan
    return float(match.group(1)) * UNIT_TO_MILLIONS[match.group(2)]


def normalize_name(name: object) -> str:
    """Remove acentos e pontuação para comparar nomes entre as fontes."""
    return " ".join(re.sub(r"[^a-z ]", " ", unidecode(str(name)).lower()).split())


def _to_number(column: pd.Series) -> pd.Series:
    """Converte textos como `2,508` (vírgula de milhar do FBref) em número."""
    return pd.to_numeric(column.astype(str).str.replace(",", "", regex=False), errors="coerce")


def player_ids(links: pd.Series) -> pd.Series:
    """Extrai o código do jogador no FBref, que se mantém entre temporadas e ligas.

    `https://fbref.com/en/players/7a2e46a8/Alisson` vira `7a2e46a8`. O nome não serve
    de chave: com cinco ligas e cinco temporadas, dezenas de nomes se repetem.
    """
    return links.astype(str).str.extract(PLAYER_ID_PATTERN, expand=False)


def _read_fbref_season(data_dir: Path, league: str, season: str) -> pd.DataFrame:
    """Une jogadores de linha e goleiros de uma liga-temporada, marcando a origem."""
    folder = data_dir / FBREF_PLAYERS_SUBDIR / f"{league}_{season}"
    outfield = pd.read_csv(folder / "jogadores.csv", low_memory=False)
    keepers = pd.read_csv(folder / "goleiros.csv", low_memory=False)
    keepers = keepers.assign(minutes=keepers["gk_minutes"])
    combined = pd.concat([outfield, keepers], ignore_index=True, sort=False)
    return combined[IDENTITY_COLUMNS + EXTRA_COLUMNS + METRIC_COLUMNS].assign(league=league, season=season)


def load_fbref(
    data_dir: Path = DATA_DIR,
    leagues: Iterable[str] = LEAGUES,
    seasons: Iterable[str] = SEASONS,
) -> pd.DataFrame:
    """Lê todas as ligas-temporadas em uma linha por passagem em um clube."""
    combined = pd.concat(
        [_read_fbref_season(data_dir, league, season) for league in leagues for season in seasons],
        ignore_index=True,
    )
    numbers = {column: _to_number(combined[column]) for column in ["Born", "Age", *EXTRA_COLUMNS, *METRIC_COLUMNS]}
    return combined.assign(
        **numbers,
        player_id=player_ids(combined["player_link"]),
        minutes=_to_number(combined["minutes"]).fillna(0.0),
    )


def load_teams(
    data_dir: Path = DATA_DIR,
    leagues: Iterable[str] = LEAGUES,
    seasons: Iterable[str] = SEASONS,
) -> pd.DataFrame:
    """Lê a classificação de cada time por liga-temporada.

    Os arquivos de 2019-20 existem, mas ficam de fora: não há dados de jogadores dessa temporada.
    """
    frames = [
        pd.read_csv(data_dir / FBREF_SQUADS_SUBDIR / league / f"{season}_teams.csv")[list(TEAM_COLUMNS)]
        .rename(columns=TEAM_COLUMNS)
        .assign(league=league, season=season)
        for league in leagues
        for season in seasons
    ]
    teams = pd.concat(frames, ignore_index=True)
    teams = teams.assign(possible_minutes=teams["games"] * MINUTES_PER_GAME)
    return teams[[*SCOPE_COLUMNS, *TEAM_COLUMNS.values(), "possible_minutes"]].sort_values(
        [*SCOPE_COLUMNS, "rank"], ignore_index=True
    )


def check_clubs(players: pd.DataFrame, teams: pd.DataFrame) -> None:
    """Interrompe o pipeline se algum clube dos jogadores não estiver na classificação da mesma liga-temporada.

    Os dois arquivos vêm do FBref e usam o mesmo nome de clube. Uma diferença indica
    arquivo trocado ou incompleto, e seguir adiante esconderia o erro nos gráficos.
    """
    known = set(teams[[*SCOPE_COLUMNS, "Squad"]].itertuples(index=False, name=None))
    seen = set(players[[*SCOPE_COLUMNS, "Squad"]].itertuples(index=False, name=None))
    missing = sorted(seen - known)
    if missing:
        raise ValueError(f"Clubes sem classificação na mesma liga-temporada: {missing}")


def possible_minutes(teams: pd.DataFrame) -> dict[str, int]:
    """Minutos que um jogador poderia ter jogado em cada liga-temporada: 3.420 com 38 rodadas, 3.060 com 34."""
    by_scope = teams.groupby(SCOPE_COLUMNS)["possible_minutes"].max()
    return {f"{league}/{season}": int(minutes) for (league, season), minutes in by_scope.items()}


def load_transfermarkt(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Lê o Transfermarkt, retirando repetições e convertendo valor e clube."""
    market = pd.read_csv(raw_dir / "transfermarkt_jogadores.csv").drop_duplicates("ID")
    return market.assign(
        value_eur_m=market["Value"].map(parse_value),
        birth_year=pd.to_datetime(market["DOB"], errors="coerce", format="%b %d, %Y").dt.year,
        name_key=market["Name"].map(normalize_name),
        tm_club=market["Team"].replace(TM_TO_FBREF_CLUB),
    ).dropna(subset=["value_eur_m", "birth_year"])


def match_players(fbref: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Associa cada registro do Transfermarkt a no máximo uma linha do FBref.

    Exige mesmo ano de nascimento e nome parecido. Empates vão para a maior
    similaridade e, depois, para a passagem com mais minutos.
    """
    keys = fbref["Player"].map(normalize_name)
    candidates = []
    for index, player_key, born, minutes in zip(
        fbref.index, keys, fbref["Born"], fbref["minutes"], strict=True
    ):
        same_year = market[market["birth_year"] == born]
        for _, row in same_year.iterrows():
            similarity = fuzz.token_set_ratio(player_key, row["name_key"])
            if similarity >= NAME_SCORE_CUTOFF:
                candidates.append((similarity, minutes, index, row["ID"], row))

    candidates.sort(key=lambda item: (-item[0], -item[1]))
    used_rows: set[int] = set()
    used_ids: set[object] = set()
    matches = []
    for similarity, _, index, tm_id, row in candidates:
        if index in used_rows or tm_id in used_ids:
            continue
        used_rows.add(index)
        used_ids.add(tm_id)
        matches.append(
            {
                "fb_index": index,
                "tm_id": tm_id,
                "tm_name": row["Name"],
                "tm_club": row["tm_club"],
                "value_eur_m": row["value_eur_m"],
                "value_updated": row["Value last updated"],
                "match_score": similarity,
            }
        )
    joined = pd.DataFrame(matches, columns=["fb_index", *MATCH_COLUMNS]).set_index("fb_index")
    return fbref.join(joined, how="left")


def club_coverage(players: pd.DataFrame) -> pd.Series:
    """Fração dos jogadores de cada clube que recebeu valor de mercado."""
    unique_players = players.drop_duplicates(["Player", "Squad"])
    return (
        unique_players.groupby("Squad")["value_eur_m"]
        .apply(lambda values: values.notna().mean())
        .sort_values(ascending=False)
    )


def add_stint_labels(players: pd.DataFrame) -> pd.DataFrame:
    """Dá a cada passagem um rótulo único dentro da liga-temporada, para seletores e gráficos.

    O rótulo é o nome do jogador. Quando o nome se repete na liga-temporada, por homônimo
    ou por duas passagens do mesmo jogador, o clube entra entre parênteses; se ainda
    se repetir, entra também o ano de nascimento.
    """
    stints = players.drop_duplicates(STINT_KEY)[[*STINT_KEY, "Player", "Born"]].copy()
    name = stints["Player"].astype(str)
    with_club = name + " (" + stints["Squad"].astype(str) + ")"
    with_year = name + " (" + stints["Squad"].astype(str) + ", " + stints["Born"].map(_year_text) + ")"
    label = name.where(~_repeated(stints, name), with_club)
    stints["stint"] = label.where(~_repeated(stints, label), with_year)
    return players.merge(stints[[*STINT_KEY, "stint"]], on=STINT_KEY, how="left", validate="many_to_one")


def _repeated(stints: pd.DataFrame, labels: pd.Series) -> pd.Series:
    return stints.assign(label=labels).duplicated([*SCOPE_COLUMNS, "label"], keep=False)


def _year_text(born: float) -> str:
    return "?" if pd.isna(born) else f"{born:.0f}"


class Dataset(NamedTuple):
    """Tudo o que o pipeline gera: passagens com nota, classificação dos times e relatório."""

    players: pd.DataFrame
    teams: pd.DataFrame
    report: dict[str, object]


def build_dataset(data_dir: Path = DATA_DIR) -> Dataset:
    """Executa o pipeline e devolve jogadores, times e o relatório de cobertura."""
    players = add_stint_labels(add_scores(load_fbref(data_dir)))
    teams = load_teams(data_dir)
    check_clubs(players, teams)
    stints = players.drop_duplicates(STINT_KEY)
    report: dict[str, object] = {
        "leagues": {league: LEAGUES[league] for league in LEAGUES},
        "seasons": list(SEASONS),
        "case_club": CASE_CLUB,
        "players_rated": int(len(stints)),
        "player_position_rows": int(len(players)),
        "possible_minutes": possible_minutes(teams),
        "rated_by_scope": {
            f"{league}/{season}": int(count) for (league, season), count in stints.groupby(SCOPE_COLUMNS).size().items()
        },
    }
    return Dataset(players, teams, report)


def load_processed(processed_dir: Path = PROCESSED_DIR) -> Dataset:
    """Lê a base gerada por `main`."""
    return Dataset(
        players=pd.read_csv(processed_dir / "players.csv", low_memory=False),
        teams=pd.read_csv(processed_dir / "teams.csv"),
        report=json.loads((processed_dir / "coverage.json").read_text(encoding="utf-8")),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    players, teams, report = build_dataset()
    players.to_csv(PROCESSED_DIR / "players.csv", index=False)
    teams.to_csv(PROCESSED_DIR / "teams.csv", index=False)
    (PROCESSED_DIR / "coverage.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    logger.info("%s passagens avaliadas em %s linhas por posição.", report["players_rated"], report["player_position_rows"])


if __name__ == "__main__":
    main()
