"""Nota de desempenho, diagnóstico do elenco e regras de indicação.

Adaptado de `FootballRating` (Esportes-2025, Diretoria de Esportes da TAIL), que
define os pesos por posição e a escala 50 + 20 por desvio-padrão. Diferenças
deliberadas em relação ao original:

- métricas de volume são convertidas para "por 90 minutos", para a nota não
  premiar apenas quem jogou mais;
- a nota vale por posição: um jogador com duas posições listadas tem duas notas,
  sem média entre elas, porque o FBref lista as posições em ordem alfabética e
  não informa qual é a principal;
- notas são calculadas por passagem em um clube, evitando misturar duas passagens;
- a padronização é feita dentro de cada liga-temporada, porque as ligas não estão
  na mesma escala.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd

from src.scope import CURRENT_SEASON, SCOPE_COLUMNS, SEASONS, Scope, in_scope, previous_season

MIN_MINUTES = 720
BASE_SCORE = 50.0
POINTS_PER_STD = 20.0
# Um desvio-padrão acima da média da posição: o corte dos destaques em outras ligas.
HIGHLIGHT_SCORE = BASE_SCORE + POINTS_PER_STD

POSITION_WEIGHTS: dict[str, dict[str, float]] = {
    "GK": {
        "gk_clean_sheets": 3.0,
        "gk_saves": 2.8,
        "gk_save_pct": 2.5,
        "gk_passes_completed_launched": 1.5,
        "gk_passes_pct_launched": 1.8,
        "gk_goals_against": -2.5,
        "gk_psxg_net": 2.0,
        "gk_crosses_stopped_pct": 1.8,
    },
    "CB": {
        "tackles_won": 2.2,
        "interceptions": 2.2,
        "clearances": 2.5,
        "aerials_won_pct": 2.0,
        "blocks": 2.0,
        "progressive_passes": 1.8,
        "errors": -2.0,
        "own_goals": -1.8,
    },
    "FB": {
        "tackles_won": 2.0,
        "interceptions": 1.8,
        "crosses_into_penalty_area": 2.4,
        "assists": 2.2,
        "progressive_carries": 2.0,
        "take_ons_won": 1.8,
        "cards_red": -1.4,
    },
    "DM": {
        "tackles_won": 2.5,
        "interceptions": 2.5,
        "ball_recoveries": 2.0,
        "passes_pct": 2.2,
        "progressive_passes": 1.8,
        "fouls": -0.6,
        "dispossessed": -0.8,
    },
    "CM": {
        "progressive_passes": 2.2,
        "passes_into_final_third": 2.0,
        "assists": 2.0,
        "goals": 1.8,
        "progressive_carries": 1.8,
        "tackles": 1.6,
        "dispossessed": -1.0,
    },
    "AM": {
        "goals": 2.4,
        "assists": 2.6,
        "xg": 2.0,
        "xg_assist": 2.2,
        "shots_on_target": 2.0,
        "carries_into_penalty_area": 2.2,
        "take_ons_won": 1.8,
        "dispossessed": -1.2,
    },
    "WM": {
        "assists": 2.2,
        "crosses_into_penalty_area": 2.4,
        "xg_assist": 2.0,
        "take_ons_won": 2.2,
        "progressive_carries": 2.0,
        "goals": 1.8,
        "dispossessed": -1.2,
    },
}

RATE_METRICS = frozenset(
    {"aerials_won_pct", "passes_pct", "gk_save_pct", "gk_passes_pct_launched", "gk_crosses_stopped_pct"}
)
# Eventos que quase ninguém tem na temporada. Em percentil, um único cartão derruba o
# jogador para perto de zero, então os gráficos mostram a contagem em vez do percentil.
RARE_EVENT_METRICS = frozenset({"cards_red", "own_goals", "errors"})
GENERAL_POSITION_FALLBACK = {"DF": "CB", "MF": "CM", "FW": "AM"}
# Posições gerais com que cada posição detalhada é compatível. Laterais e volantes
# aparecem como DF ou MF, e meias-atacantes e pontas, como MF ou FW.
DETAILED_POSITION_GROUPS = {
    "CB": {"DF"},
    "FB": {"DF", "MF"},
    "DM": {"MF", "DF"},
    "CM": {"MF"},
    "AM": {"MF", "FW"},
    "WM": {"MF", "FW"},
}

POSITION_LABELS = {
    "GK": "Goleiro",
    "CB": "Zagueiro",
    "FB": "Lateral",
    "DM": "Volante",
    "CM": "Meio-campista",
    "AM": "Meia-atacante / atacante",
    "WM": "Ponta",
}

DIAGNOSIS_COLUMNS = ["position_group", "label", "club_score", "league_median", "gap", "club_players"]

METRIC_LABELS = {
    "gk_clean_sheets": "Jogos sem sofrer gol",
    "gk_saves": "Defesas",
    "gk_save_pct": "% de defesas",
    "gk_passes_completed_launched": "Lançamentos certos",
    "gk_passes_pct_launched": "% de lançamentos certos",
    "gk_goals_against": "Gols sofridos",
    "gk_psxg_net": "Gols evitados (PSxG)",
    "gk_crosses_stopped_pct": "% de cruzamentos cortados",
    "tackles_won": "Desarmes certos",
    "interceptions": "Interceptações",
    "clearances": "Cortes",
    "aerials_won_pct": "% de duelos aéreos",
    "blocks": "Bloqueios",
    "progressive_passes": "Passes progressivos",
    "errors": "Erros que geram finalização",
    "own_goals": "Gols contra",
    "crosses_into_penalty_area": "Cruzamentos na área",
    "assists": "Assistências",
    "progressive_carries": "Conduções progressivas",
    "take_ons_won": "Dribles certos",
    "cards_red": "Cartões vermelhos",
    "ball_recoveries": "Bolas recuperadas",
    "passes_pct": "% de passes certos",
    "fouls": "Faltas cometidas",
    "dispossessed": "Perdas de posse",
    "passes_into_final_third": "Passes ao terço final",
    "goals": "Gols",
    "tackles": "Desarmes",
    "xg": "Gols esperados (xG)",
    "xg_assist": "Assistências esperadas (xA)",
    "shots_on_target": "Finalizações no alvo",
    "carries_into_penalty_area": "Conduções até a área",
}


def listed_positions(general: object, detailed: object) -> list[str]:
    """Retorna as posições detalhadas compatíveis com a posição geral da temporada.

    A posição geral (`Pos`) é de cada temporada, mas o detalhe (`position`) vem do perfil
    atual. Um detalhe só vale se combinar com a posição geral daquela temporada; sem
    nenhum compatível, usa-se a posição geral.
    """
    general_text = str(general).upper()
    detailed_text = str(detailed).upper()
    if "GK" in general_text:
        return ["GK"]
    season_groups = {part.strip() for part in general_text.replace("-", ",").split(",")}
    if "(" in detailed_text and ")" in detailed_text:
        inside = detailed_text[detailed_text.find("(") + 1 : detailed_text.find(")")]
        tokens = [part.strip() for part in inside.replace("-", ",").split(",")]
        found = [
            token
            for token in tokens
            if token in POSITION_WEIGHTS and DETAILED_POSITION_GROUPS.get(token, set()) & season_groups
        ]
        if found:
            return found
    first_general = general_text.replace("-", ",").split(",")[0].strip()
    fallback = GENERAL_POSITION_FALLBACK.get(first_general)
    return [fallback] if fallback else []


def _per_90(frame: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    """Converte métricas de volume para por 90 minutos, sem alterar as de taxa."""
    converted = frame[metrics].astype(float).fillna(0.0)
    volume = [metric for metric in metrics if metric not in RATE_METRICS]
    nineties = frame["minutes"].astype(float) / 90.0
    return converted.assign(**{metric: converted[metric] / nineties for metric in volume})


def _position_scores(group: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    metrics = list(weights)
    values = _per_90(group, metrics)
    spread = values.std(ddof=0).replace(0.0, 1.0)
    z_scores = (values - values.mean()) / spread
    raw = z_scores.mul(pd.Series(weights)).sum(axis=1)
    raw_std = raw.std(ddof=0)
    if raw_std == 0:
        return pd.Series(BASE_SCORE, index=group.index)
    return (BASE_SCORE + raw / raw_std * POINTS_PER_STD).clip(0.0, 100.0).round(1)


def add_scores(players: pd.DataFrame) -> pd.DataFrame:
    """Gera uma linha por jogador e posição listada, com `position_group` e `score`.

    A nota é padronizada dentro de cada liga, temporada e posição: 50 é a média da
    posição naquela liga-temporada. Notas de ligas diferentes não estão na mesma escala.
    """
    positions = [
        listed_positions(general, detailed)
        for general, detailed in zip(players["Pos"], players["position"], strict=True)
    ]
    long = (
        players.assign(position_group=positions)
        .query("minutes >= @MIN_MINUTES")
        .explode("position_group")
        .dropna(subset=["position_group"])
        .reset_index(drop=True)
    )
    scores = [
        _position_scores(group, POSITION_WEIGHTS[position])
        for (*_, position), group in long.groupby([*SCOPE_COLUMNS, "position_group"])
    ]
    return long.assign(score=pd.concat(scores).reindex(long.index))


def equal_weight_rank_agreement(players: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Correlação de postos entre a nota e a mesma nota sem os pesos, por liga-temporada e posição.

    Mede quanto o ordenamento depende dos pesos escolhidos pelo projeto de origem. O
    resultado vem como `{"Premier_League/2024-2025": {"FB": 0.93, ...}, ...}`.
    """
    agreement: dict[str, dict[str, float]] = {}
    for (league, season, position), group in players.groupby([*SCOPE_COLUMNS, "position_group"]):
        weights = {metric: float(np.sign(weight)) for metric, weight in POSITION_WEIGHTS[position].items()}
        unweighted = _position_scores(group, weights)
        rho = round(float(group["score"].rank().corr(unweighted.rank())), 2)
        agreement.setdefault(f"{league}/{season}", {})[str(position)] = rho
    return agreement


def agreement_summary(agreement: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Resume a concordância de cada posição entre as ligas-temporadas: menor valor e mediana."""
    by_position = pd.DataFrame(agreement).T
    return {
        str(position): {"min": round(float(values.min()), 2), "median": round(float(values.median()), 2)}
        for position, values in by_position.items()
    }


def percentile_profile(players: pd.DataFrame, scope: Scope, position: str, stints: list[str]) -> pd.DataFrame:
    """Parcela da posição na liga-temporada com resultado igual ou pior; 100 é o melhor, mesmo em métricas negativas.

    Cada passagem é identificada pelo rótulo `stint`, único dentro da liga-temporada.
    """
    weights = POSITION_WEIGHTS[position]
    metrics = list(weights)
    scoped = in_scope(players, scope)
    group = scoped[scoped["position_group"] == position]
    values = _per_90(group, metrics)
    signs = pd.Series({metric: 1.0 if weight > 0 else -1.0 for metric, weight in weights.items()})
    ranks = values.mul(signs).rank(pct=True, method="max") * 100.0
    rows = [
        {
            "stint": stint,
            "metric": metric,
            "label": METRIC_LABELS[metric],
            "weight": abs(weights[metric]),
            "percentile": round(float(ranks.loc[index, metric]), 0),
            "per_90": round(float(values.loc[index, metric]), 2),
            "season_total": float(group.loc[index, metric]) if pd.notna(group.loc[index, metric]) else 0.0,
        }
        for stint in stints
        for index in group.index[group["stint"] == stint][:1]
        for metric in metrics
    ]
    return pd.DataFrame(rows)


def rank_player_metrics(profile: pd.DataFrame, stint: str, position: str) -> pd.DataFrame:
    """Ordena as métricas de produção do jogador, da mais forte para a mais fraca.

    Métricas negativas ficam de fora: 100 em cartões vermelhos só indica que o jogador não
    recebeu cartão, como acontece com a maioria dos laterais, e não um ponto forte.
    """
    weights = POSITION_WEIGHTS[position]
    rows = profile[(profile["stint"] == stint) & profile["metric"].map(lambda metric: weights[metric] > 0)]
    return rows.sort_values(["percentile", "weight"], ascending=False).reset_index(drop=True)


def lowest_player_metrics(profile: pd.DataFrame, stint: str) -> pd.DataFrame:
    """Ordena as métricas do menor percentil para o maior.

    Eventos raros ficam de fora: um único cartão vermelho vira percentil 3, o que
    exagera a diferença para quem não recebeu nenhum. Eles aparecem como contagem.
    """
    rows = profile[(profile["stint"] == stint) & ~profile["metric"].isin(RARE_EVENT_METRICS)]
    return rows.sort_values(["percentile", "weight"], ascending=[True, False]).reset_index(drop=True)


def squad_floor(players: pd.DataFrame, scope: Scope, club: str, position: str) -> float:
    """Nota média do elenco na posição, ponderada por minutos; é a nota que um reforço precisa superar."""
    scoped = in_scope(players, scope)
    squad = scoped[(scoped["position_group"] == position) & (scoped["Squad"] == club)]
    return float(np.average(squad["score"], weights=squad["minutes"])) if len(squad) else 0.0


class Shortlist(NamedTuple):
    """Indicados e, com orçamento, quem passa nas regras de desempenho mas não tem valor conhecido.

    Os sem valor ficam à parte para não sumirem em silêncio: não se sabe se cabem no orçamento.
    """

    picks: pd.DataFrame
    unpriced: pd.DataFrame


def previous_season_scores(players: pd.DataFrame, season: str, position: str) -> pd.Series:
    """Nota de cada jogador na posição na temporada anterior, em qualquer das cinco ligas.

    Com mais de uma passagem, vale a média ponderada por minutos. A nota é relativa à
    liga em que ele jogou, então quem mudou de liga é comparado com a média da liga antiga.
    """
    previous = previous_season(season)
    rows = players[(players["season"] == previous) & (players["position_group"] == position)]
    if rows.empty:
        return pd.Series(dtype=float)
    weighted = rows.assign(points=rows["score"] * rows["minutes"]).groupby("player_id")[["points", "minutes"]].sum()
    return weighted["points"] / weighted["minutes"]


def shortlist(
    players: pd.DataFrame,
    scope: Scope,
    club: str,
    position: str,
    age_range: tuple[float, float] | None = None,
    budget_eur_m: float | None = None,
    require_sustained: bool = False,
) -> Shortlist:
    """Lista reforços da mesma liga-temporada, da maior nota para a menor.

    Regras: nota acima da média do elenco na posição e, se informada, idade na faixa.
    Opcionais: exigir nota acima da média também na temporada anterior e limitar ao
    orçamento. O orçamento só vale em `CURRENT_SEASON`, a única em que o valor do
    Transfermarkt é da mesma época do desempenho.

    A sustentação exclui quem não tem nota na posição na temporada anterior: quem veio
    de fora das cinco ligas, jogou menos de 720 minutos ou está na primeira temporada
    analisada. Quem mudou de liga é julgado pela nota na liga antiga.
    """
    if budget_eur_m is not None and scope.season != CURRENT_SEASON:
        raise ValueError(f"O orçamento só pode ser usado em {CURRENT_SEASON}: o valor de mercado é de 2025.")
    scoped = in_scope(players, scope)
    group = scoped[scoped["position_group"] == position]
    selected = group[(group["Squad"] != club) & (group["score"] > squad_floor(players, scope, club, position))]
    if age_range is not None:
        selected = selected[selected["Age"].between(*age_range)]
    if require_sustained:
        previous = previous_season_scores(players, scope.season, position)
        selected = selected[selected["player_id"].map(previous).gt(BASE_SCORE)]
    selected = selected.sort_values("score", ascending=False).reset_index(drop=True)
    if budget_eur_m is None:
        return Shortlist(selected, selected.iloc[:0])
    value = selected["value_eur_m"]
    return Shortlist(
        selected[value <= budget_eur_m].reset_index(drop=True), selected[value.isna()].reset_index(drop=True)
    )


def diagnose_club(players: pd.DataFrame, scope: Scope, club: str) -> pd.DataFrame:
    """Compara, por posição, a nota média do clube (ponderada por minutos) com a liga-temporada."""
    rows = []
    for position, group in in_scope(players, scope).groupby("position_group"):
        squad = group[group["Squad"] == club]
        if squad.empty:
            continue
        weighted = np.average(squad["score"], weights=squad["minutes"])
        rows.append(
            {
                "position_group": position,
                "label": POSITION_LABELS[position],
                "club_score": round(float(weighted), 1),
                "league_median": round(float(group["score"].median()), 1),
                "gap": round(float(weighted - group["score"].median()), 1),
                "club_players": len(squad),
            }
        )
    return pd.DataFrame(rows, columns=DIAGNOSIS_COLUMNS).sort_values("gap").reset_index(drop=True)


def diagnosis_history(players: pd.DataFrame, league: str, club: str) -> pd.DataFrame:
    """Diagnóstico do clube em todas as temporadas da liga, uma linha por posição e temporada.

    Temporadas em que o clube não estava na liga, ou não teve jogador com 720 minutos na
    posição, ficam com valores vazios: o gráfico mostra a lacuna em vez de escondê-la.
    """
    grid = pd.MultiIndex.from_product([SEASONS, list(POSITION_LABELS)], names=["season", "position_group"])
    frames = [diagnose_club(players, Scope(league, season), club).assign(season=season) for season in SEASONS]
    history = pd.concat(frames, ignore_index=True).set_index(["season", "position_group"]).reindex(grid).reset_index()
    return history.assign(label=history["position_group"].map(POSITION_LABELS))


def season_history(players: pd.DataFrame, player_id: str, position: str) -> pd.DataFrame:
    """Nota do jogador na posição em cada temporada e liga, para o gráfico de evolução.

    Duas passagens na mesma liga-temporada viram um ponto, com a média ponderada por
    minutos. Temporadas sem nota (fora das cinco ligas ou com menos de 720 minutos)
    simplesmente não aparecem; o gráfico mostra a lacuna.
    """
    rows = players[(players["player_id"] == player_id) & (players["position_group"] == position)]
    columns = [*SCOPE_COLUMNS, "clubs", "minutes", "score"]
    if rows.empty:
        return pd.DataFrame(columns=columns)
    grouped = rows.assign(points=rows["score"] * rows["minutes"]).groupby(SCOPE_COLUMNS, as_index=False)
    history = grouped.agg(
        clubs=("Squad", lambda clubs: ", ".join(sorted(set(clubs)))),
        minutes=("minutes", "sum"),
        points=("points", "sum"),
    )
    history = history.assign(score=(history["points"] / history["minutes"]).round(1))
    return history[columns].sort_values(["season", "league"], ignore_index=True)


def league_highlights(
    players: pd.DataFrame,
    season: str,
    position: str,
    leagues: list[str],
    age_range: tuple[float, float] | None = None,
    budget_eur_m: float | None = None,
) -> pd.DataFrame:
    """Destaques da posição em outras ligas: nota de pelo menos `HIGHLIGHT_SCORE` na própria liga.

    A regra "acima do elenco" não vale entre ligas, porque a nota é relativa a cada uma.
    Um desvio-padrão acima da média da posição (70) é um corte que significa o mesmo em
    todas. Com orçamento (só em `CURRENT_SEASON`), sai quem tem valor acima dele; quem não
    tem valor fica, com `value_eur_m` vazio, para a interface marcar.
    """
    if budget_eur_m is not None and season != CURRENT_SEASON:
        raise ValueError(f"O orçamento só pode ser usado em {CURRENT_SEASON}: o valor de mercado é de 2025.")
    rows = players[
        (players["season"] == season)
        & players["league"].isin(leagues)
        & (players["position_group"] == position)
        & (players["score"] >= HIGHLIGHT_SCORE)
    ]
    if age_range is not None:
        rows = rows[rows["Age"].between(*age_range)]
    if budget_eur_m is not None:
        rows = rows[~(rows["value_eur_m"] > budget_eur_m)]
    return rows.sort_values(["league", "score"], ascending=[True, False]).reset_index(drop=True)


def incumbent(players: pd.DataFrame, scope: Scope, club: str, position: str) -> str | None:
    """Titular do clube na posição: a passagem com mais minutos. `None` se o clube não tem ninguém ali."""
    scoped = in_scope(players, scope)
    squad = scoped[(scoped["Squad"] == club) & (scoped["position_group"] == position)]
    return None if squad.empty else str(squad.sort_values("minutes", ascending=False)["stint"].iloc[0])
