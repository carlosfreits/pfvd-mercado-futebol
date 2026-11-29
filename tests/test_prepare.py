"""Testes do pipeline de dados e da nota."""

import math
from pathlib import Path

import pandas as pd
import pytest

from src.prepare import (
    CASE_LEAGUE,
    CASE_SEASON,
    DATA_DIR,
    FBREF_PLAYERS_SUBDIR,
    METRIC_COLUMNS,
    Dataset,
    add_stint_labels,
    build_dataset,
    check_clubs,
    load_fbref,
    player_ids,
    possible_minutes,
)
from src.rating import (
    HIGHLIGHT_SCORE,
    MIN_MINUTES,
    POSITION_WEIGHTS,
    add_scores,
    agreement_summary,
    diagnose_club,
    diagnosis_history,
    equal_weight_rank_agreement,
    incumbent,
    league_highlights,
    listed_positions,
    percentile_profile,
    previous_season_scores,
    season_history,
    shortlist,
    squad_floor,
)
from src.scope import CURRENT_SEASON, LEAGUES, SEASONS, Scope, previous_season, scope_label, season_label


def test_scope_label_uses_display_name_and_short_season() -> None:
    assert season_label("2024-2025") == "2024-25"
    assert scope_label("Serie_A_TIM", "2020-2021") == "Serie A 2020-21"


def test_previous_season_stops_at_the_first_one() -> None:
    assert previous_season("2024-2025") == "2023-2024"
    assert previous_season(SEASONS[0]) is None


def test_brasileirao_is_not_an_included_league() -> None:
    assert "Brasileirao_A" not in LEAGUES
    assert CURRENT_SEASON == SEASONS[-1] == "2024-2025"


def test_player_ids_come_from_the_fbref_link() -> None:
    links = pd.Series(["https://fbref.com/en/players/7a2e46a8/Alisson", "sem link"])
    assert player_ids(links).tolist()[0] == "7a2e46a8"
    assert pd.isna(player_ids(links).iloc[1])


def _write_fbref_season(root: Path, league: str, season: str) -> None:
    """Grava uma liga-temporada mínima no formato do FBref: um jogador de linha e um goleiro."""
    folder = root / FBREF_PLAYERS_SUBDIR / f"{league}_{season}"
    folder.mkdir(parents=True)
    base = {
        "Nation": "engENG",
        "Squad": "Clube",
        "Age": "25",
        "Born": "1999",
        "wages_euros_weekly": "1000.0",
        **{metric: "1" for metric in METRIC_COLUMNS},
    }
    pd.DataFrame(
        [{**base, "Player": "Linha", "Pos": "DF", "position": "DF (CB)", "minutes": "2,508", "progressive_passes": "1,204",
          "player_link": "https://fbref.com/en/players/aaaaaaaa/Linha"}]
    ).to_csv(folder / "jogadores.csv", index=False)
    pd.DataFrame(
        [{**base, "Player": "Goleiro", "Pos": "GK", "position": "GK", "gk_minutes": "900",
          "player_link": "https://fbref.com/en/players/bbbbbbbb/Goleiro"}]
    ).to_csv(folder / "goleiros.csv", index=False)


def test_load_fbref_reads_every_scope_and_converts_numbers(tmp_path: Path) -> None:
    for season in ("2023-2024", "2024-2025"):
        _write_fbref_season(tmp_path, "Premier_League", season)
    loaded = load_fbref(tmp_path, leagues=["Premier_League"], seasons=["2023-2024", "2024-2025"])
    assert len(loaded) == 4
    assert set(loaded["season"]) == {"2023-2024", "2024-2025"}
    linha = loaded[loaded["Player"] == "Linha"].iloc[0]
    assert linha["minutes"] == 2508.0
    assert linha["progressive_passes"] == 1204.0
    assert linha["player_id"] == "aaaaaaaa"
    assert loaded.loc[loaded["Player"] == "Goleiro", "minutes"].iloc[0] == 900.0


@pytest.mark.parametrize(
    ("general", "detailed", "expected"),
    [
        ("DF", "DF-MF (DM-FB, right)", ["DM", "FB"]),
        ("DF", "DF (FB, left)", ["FB"]),
        ("FW,MF", "FW-MF (AM-WM)", ["AM", "WM"]),
        ("MF", "MF", ["CM"]),
        ("FW", "FW", ["AM"]),
        ("GK", "GK", ["GK"]),
        # O detalhe vem do perfil atual: quem hoje é zagueiro mas jogou de meia na temporada fica como meia.
        ("MF", "DF (CB)", ["CM"]),
        ("FW,MF", "DF-FW (CB-AM)", ["AM"]),
    ],
)
def test_listed_positions_keeps_every_detailed_position(general: str, detailed: str, expected: list[str]) -> None:
    assert listed_positions(general, detailed) == expected


def test_add_scores_creates_one_row_per_listed_position() -> None:
    players = _players(position="DF (CB)")
    players.loc[0, "position"] = "DF (CB-FB)"
    for metric in POSITION_WEIGHTS["FB"]:
        if metric not in players:
            players[metric] = 1.0
    scored = add_scores(players)
    assert sorted(scored.loc[scored["Player"] == "P0", "position_group"]) == ["CB", "FB"]


def _players(
    count: int = 12, position: str = "DF (CB)", league: str = "Premier_League", season: str = "2024-2025"
) -> pd.DataFrame:
    metrics = {metric: [float(i) for i in range(count)] for metric in POSITION_WEIGHTS["CB"]}
    return pd.DataFrame(
        {
            "league": [league] * count,
            "season": [season] * count,
            "Player": [f"P{i}" for i in range(count)],
            "stint": [f"P{i}" for i in range(count)],
            "Squad": ["Clube"] * count,
            "Pos": ["DF"] * count,
            "position": [position] * count,
            "minutes": [MIN_MINUTES * 2.0] * count,
            **metrics,
        }
    )


def test_scores_are_standardized_within_each_league_and_season() -> None:
    weak = _players(league="Ligue_1")
    strong = _players(league="Premier_League")
    strong[list(POSITION_WEIGHTS["CB"])] = strong[list(POSITION_WEIGHTS["CB"])] * 3 + 10
    strong["aerials_won_pct"] = weak["aerials_won_pct"]
    scored = add_scores(pd.concat([weak, strong], ignore_index=True))
    by_league = scored.pivot(index="Player", columns="league", values="score")
    pd.testing.assert_series_equal(by_league["Ligue_1"], by_league["Premier_League"], check_names=False)
    assert scored.groupby("league")["score"].mean().round(6).eq(50.0).all()


def test_add_scores_filters_minutes_and_keeps_scale() -> None:
    players = _players()
    players.loc[0, "minutes"] = MIN_MINUTES - 1
    scored = add_scores(players)
    assert "P0" not in set(scored["Player"])
    assert scored["score"].between(0, 100).all()


def test_add_scores_does_not_mutate_input() -> None:
    players = _players()
    columns = list(players.columns)
    add_scores(players)
    assert list(players.columns) == columns


def test_score_uses_per_90_rates_not_totals() -> None:
    players = _players()
    doubled = players.assign(
        minutes=players["minutes"] * 2,
        **{m: players[m] * 2 for m in POSITION_WEIGHTS["CB"] if m != "aerials_won_pct"},
        aerials_won_pct=players["aerials_won_pct"],
    )
    pd.testing.assert_series_equal(add_scores(players)["score"], add_scores(doubled)["score"])


CASE_SCOPE = Scope("Premier_League", "2024-2025")
OTHER_SCOPE = Scope("La_Liga", "2024-2025")


def _scoped(rows: list[dict[str, object]], scope: Scope = CASE_SCOPE) -> pd.DataFrame:
    return pd.DataFrame(rows).assign(league=scope.league, season=scope.season)


def _market_rows() -> pd.DataFrame:
    base = {"position_group": "FB", "minutes": 1000.0, "Age": 25.0}
    return pd.concat(
        [
            _scoped(
                [
                    {**base, "player_id": "t", "Player": "Titular", "Squad": "Caso", "score": 40.0, "value_eur_m": 5.0},
                    {**base, "player_id": "i", "Player": "Indicado", "Squad": "X", "score": 60.0, "value_eur_m": 10.0},
                    {**base, "player_id": "c", "Player": "Caro", "Squad": "X", "score": 70.0, "value_eur_m": 50.0},
                    {**base, "player_id": "p", "Player": "Pior", "Squad": "X", "score": 30.0, "value_eur_m": 5.0},
                    {**base, "player_id": "v", "Player": "Veterano", "Squad": "X", "score": 65.0, "value_eur_m": 2.0, "Age": 34.0},
                    {**base, "player_id": "s", "Player": "SemValor", "Squad": "X", "score": 55.0, "value_eur_m": math.nan},
                ]
            ),
            _scoped([{**base, "player_id": "o", "Player": "OutraLiga", "Squad": "Z", "score": 90.0, "value_eur_m": 5.0}], OTHER_SCOPE),
        ],
        ignore_index=True,
    )


def test_shortlist_keeps_players_above_the_squad_in_the_same_scope() -> None:
    picks = shortlist(_market_rows(), CASE_SCOPE, "Caso", "FB").picks
    assert picks["Player"].tolist() == ["Caro", "Veterano", "Indicado", "SemValor"]


def test_shortlist_filters_by_age_range() -> None:
    picks = shortlist(_market_rows(), CASE_SCOPE, "Caso", "FB", age_range=(18.0, 30.0)).picks
    assert "Veterano" not in picks["Player"].tolist()


def test_budget_keeps_unpriced_players_apart_instead_of_dropping_them() -> None:
    result = shortlist(_market_rows(), CASE_SCOPE, "Caso", "FB", budget_eur_m=20.0)
    assert result.picks["Player"].tolist() == ["Veterano", "Indicado"]
    assert result.unpriced["Player"].tolist() == ["SemValor"]


def test_budget_is_refused_outside_the_current_season() -> None:
    with pytest.raises(ValueError, match="2024-2025"):
        shortlist(_market_rows(), Scope("Premier_League", "2023-2024"), "Caso", "FB", budget_eur_m=20.0)


def test_diagnosis_and_squad_floor_only_use_the_chosen_scope() -> None:
    base = {"position_group": "FB", "minutes": 1000.0}
    players = pd.concat(
        [
            _scoped([{**base, "Squad": "Caso", "score": 40.0}, {**base, "Squad": "X", "score": 60.0}]),
            _scoped([{**base, "Squad": "Caso", "score": 90.0}], Scope("Premier_League", "2023-2024")),
        ],
        ignore_index=True,
    )
    assert squad_floor(players, CASE_SCOPE, "Caso", "FB") == 40.0
    diagnosis = diagnose_club(players, CASE_SCOPE, "Caso").iloc[0]
    assert (diagnosis["club_score"], diagnosis["league_median"], diagnosis["club_players"]) == (40.0, 50.0, 1)


def test_percentile_profile_rewards_low_values_on_negative_metrics() -> None:
    profile = percentile_profile(add_scores(_players()), CASE_SCOPE, "CB", ["P11"])
    by_metric = profile.set_index("metric")["percentile"]
    assert by_metric["clearances"] == 100
    assert by_metric["errors"] < by_metric["clearances"]


@pytest.fixture(scope="module")
def dataset() -> Dataset:
    if not (DATA_DIR / FBREF_PLAYERS_SUBDIR).exists():
        pytest.skip("Os dados brutos não são distribuídos com o repositório.")
    return build_dataset()


def test_real_dataset_covers_every_league_and_season(dataset: Dataset) -> None:
    players = dataset.players
    scopes = set(players[["league", "season"]].itertuples(index=False, name=None))
    assert scopes == {(league, season) for league in LEAGUES for season in SEASONS}


def test_real_dataset_respects_minutes_and_score_range(dataset: Dataset) -> None:
    players = dataset.players
    assert (players["minutes"] >= MIN_MINUTES).all()
    assert players["score"].between(0, 100).all()


def test_real_dataset_identifies_every_player(dataset: Dataset) -> None:
    players = dataset.players
    assert players["player_id"].notna().all()
    assert (players.groupby("player_id")["Born"].nunique() <= 1).all()


def test_real_dataset_case_club_is_in_the_case_scope(dataset: Dataset) -> None:
    players, report = dataset.players, dataset.report
    scope = players[(players["league"] == CASE_LEAGUE) & (players["season"] == CASE_SEASON)]
    assert report["case_club"] in set(scope["Squad"])


def test_real_dataset_teams_match_the_player_clubs(dataset: Dataset) -> None:
    clubs = dataset.players.groupby(["league", "season"])["Squad"].apply(set)
    teams = dataset.teams.groupby(["league", "season"])["Squad"].apply(set)
    for scope, squads in clubs.items():
        assert squads <= teams[scope], scope


def test_possible_minutes_come_from_games_played() -> None:
    teams = pd.DataFrame(
        {"league": ["Bundesliga", "Premier_League"], "season": ["2024-2025"] * 2, "possible_minutes": [3060, 3420]}
    )
    assert possible_minutes(teams) == {"Bundesliga/2024-2025": 3060, "Premier_League/2024-2025": 3420}


def test_real_dataset_reports_possible_minutes(dataset: Dataset) -> None:
    minutes = dataset.report["possible_minutes"]
    assert minutes["Premier_League/2024-2025"] == 3420
    assert minutes["Bundesliga/2024-2025"] == 3060


def test_check_clubs_stops_on_a_club_missing_from_the_table() -> None:
    teams = pd.DataFrame({"league": ["Premier_League"], "season": ["2024-2025"], "Squad": ["Brentford"]})
    players = teams.assign(Squad=["Brentford FC"])
    with pytest.raises(ValueError, match="Brentford FC"):
        check_clubs(players, teams)
    check_clubs(teams, teams)


def test_stint_labels_are_unique_within_each_scope() -> None:
    rows = [
        ("Premier_League", "aaaaaaaa", "Danilo", "Clube A", 1995),
        ("Premier_League", "bbbbbbbb", "Danilo", "Clube B", 1999),
        ("Premier_League", "cccccccc", "Mudou", "Clube A", 2000),
        ("Premier_League", "cccccccc", "Mudou", "Clube B", 2000),
        ("Premier_League", "dddddddd", "Igual", "Clube A", 1990),
        ("Premier_League", "eeeeeeee", "Igual", "Clube A", 1991),
        ("La_Liga", "ffffffff", "Danilo", "Clube C", 1995),
    ]
    players = pd.DataFrame(rows, columns=["league", "player_id", "Player", "Squad", "Born"]).assign(season="2024-2025")
    labels = add_stint_labels(players).set_index(["league", "player_id", "Squad"])["stint"]
    assert labels[("Premier_League", "aaaaaaaa", "Clube A")] == "Danilo (Clube A)"
    assert labels[("Premier_League", "cccccccc", "Clube B")] == "Mudou (Clube B)"
    assert labels[("Premier_League", "eeeeeeee", "Clube A")] == "Igual (Clube A, 1991)"
    assert labels[("La_Liga", "ffffffff", "Clube C")] == "Danilo"


def test_real_dataset_has_one_row_per_stint_and_position(dataset: Dataset) -> None:
    players = dataset.players
    assert not players.duplicated(["league", "season", "player_id", "Squad", "position_group"]).any()
    stints = players.drop_duplicates(["league", "season", "player_id", "Squad"])
    assert not stints.duplicated(["league", "season", "stint"]).any()


@pytest.mark.parametrize("league", ["Premier_League", "Bundesliga"])
def test_minimum_minutes_is_the_same_in_every_league(league: str) -> None:
    players = _players(league=league)
    players.loc[0, "minutes"] = 719.0
    players.loc[1, "minutes"] = 720.0
    kept = set(add_scores(players)["Player"])
    assert MIN_MINUTES == 720
    assert "P0" not in kept and "P1" in kept


def _history() -> pd.DataFrame:
    """Candidatos em 2024-25 e o que cada um fez em 2023-24."""
    base = {"position_group": "FB", "minutes": 1000.0, "Age": 25.0}
    current = _scoped(
        [
            {**base, "player_id": "t", "Player": "Titular", "Squad": "Caso", "score": 40.0},
            {**base, "player_id": "a", "Player": "Constante", "Squad": "X", "score": 60.0},
            {**base, "player_id": "b", "Player": "Oscilou", "Squad": "X", "score": 62.0},
            {**base, "player_id": "c", "Player": "Chegou", "Squad": "X", "score": 64.0},
            {**base, "player_id": "d", "Player": "MudouDeLiga", "Squad": "X", "score": 66.0},
        ]
    )
    previous = Scope("Premier_League", "2023-2024")
    history = pd.concat(
        [
            _scoped([{**base, "player_id": "a", "Squad": "X", "score": 58.0}], previous),
            _scoped([{**base, "player_id": "b", "Squad": "X", "score": 45.0}], previous),
            _scoped([{**base, "player_id": "d", "Squad": "Z", "score": 70.0}], Scope("La_Liga", "2023-2024")),
        ]
    )
    return pd.concat([current, history], ignore_index=True)


def test_sustained_rule_needs_a_good_previous_season_in_any_league() -> None:
    picks = shortlist(_history(), CASE_SCOPE, "Caso", "FB", require_sustained=True).picks
    # Quem chegou de fora das cinco ligas (ou jogou menos de 720 minutos) não tem como comprovar.
    assert sorted(picks["Player"]) == ["Constante", "MudouDeLiga"]


def test_sustained_rule_weights_two_stints_by_minutes() -> None:
    base = {"position_group": "FB", "season": "2023-2024", "league": "Premier_League", "player_id": "a"}
    rows = pd.DataFrame([{**base, "score": 40.0, "minutes": 1000.0}, {**base, "score": 70.0, "minutes": 3000.0}])
    assert previous_season_scores(rows, "2024-2025", "FB")["a"] == pytest.approx(62.5)


def test_sustained_rule_finds_nobody_in_the_first_season() -> None:
    assert previous_season_scores(_history(), SEASONS[0], "FB").empty


def test_percentile_profile_separates_homonyms_and_other_scopes() -> None:
    first = _players(count=6)
    first.loc[0, "stint"] = "Danilo (Clube A)"
    first.loc[5, "stint"] = "Danilo (Clube B)"
    other = _players(count=6, league="La_Liga")
    other[list(POSITION_WEIGHTS["CB"])] = 0.0
    scored = add_scores(pd.concat([first, other], ignore_index=True))
    profile = percentile_profile(scored, CASE_SCOPE, "CB", ["Danilo (Clube A)", "Danilo (Clube B)"])
    clearances = profile[profile["metric"] == "clearances"].set_index("stint")["percentile"]
    assert clearances["Danilo (Clube B)"] == 100
    assert clearances["Danilo (Clube A)"] < 50


def test_rank_agreement_is_reported_per_scope_and_summarized() -> None:
    players = add_scores(pd.concat([_players(), _players(league="La_Liga")], ignore_index=True))
    agreement = equal_weight_rank_agreement(players)
    assert set(agreement) == {"Premier_League/2024-2025", "La_Liga/2024-2025"}
    assert agreement_summary(agreement)["CB"]["median"] == pytest.approx(agreement["La_Liga/2024-2025"]["CB"])


def test_season_history_has_one_point_per_scope_weighted_by_minutes() -> None:
    base = {"player_id": "a", "position_group": "FB"}
    rows = pd.concat(
        [
            _scoped(
                [
                    {**base, "Squad": "X", "score": 40.0, "minutes": 1000.0},
                    {**base, "Squad": "Y", "score": 70.0, "minutes": 3000.0},
                ]
            ),
            _scoped([{**base, "Squad": "Z", "score": 55.0, "minutes": 2000.0}], Scope("La_Liga", "2023-2024")),
            _scoped(
                [{**base, "Squad": "Z", "score": 99.0, "minutes": 2000.0, "position_group": "CB"}],
                Scope("La_Liga", "2022-2023"),
            ),
        ],
        ignore_index=True,
    )
    history = season_history(rows, "a", "FB")
    assert history[["league", "season", "clubs"]].values.tolist() == [
        ["La_Liga", "2023-2024", "Z"],
        ["Premier_League", "2024-2025", "X, Y"],
    ]
    assert history["score"].tolist() == [55.0, 62.5]
    assert season_history(rows, "inexistente", "FB").empty


def test_real_dataset_has_one_transfermarkt_row_per_player(dataset: Dataset) -> None:
    market = dataset.tm_players
    assert market["tm_id"].is_unique
    assert market["value_eur_m"].dropna().between(0.01, 250).all()


def test_real_dataset_links_are_one_to_one(dataset: Dataset) -> None:
    links = dataset.tm_links
    assert links["player_id"].is_unique and links["tm_id"].is_unique
    assert set(links["tm_id"]) <= set(dataset.tm_players["tm_id"])


def test_diagnosis_of_a_club_outside_the_scope_is_empty() -> None:
    players = _scoped([{"position_group": "FB", "minutes": 1000.0, "Squad": "X", "score": 60.0}])
    assert diagnose_club(players, CASE_SCOPE, "Recém-promovido").empty


def test_diagnosis_history_keeps_seasons_without_the_club_as_gaps() -> None:
    base = {"position_group": "FB", "minutes": 1000.0}
    players = pd.concat(
        [
            _scoped([{**base, "Squad": "Caso", "score": 40.0}, {**base, "Squad": "X", "score": 60.0}]),
            _scoped([{**base, "Squad": "X", "score": 60.0}], Scope("Premier_League", "2023-2024")),
        ],
        ignore_index=True,
    )
    history = diagnosis_history(players, "Premier_League", "Caso").set_index(["season", "position_group"])
    assert len(history) == len(SEASONS) * len(POSITION_WEIGHTS)
    assert history.loc[("2024-2025", "FB"), "gap"] == -10.0
    assert pd.isna(history.loc[("2023-2024", "FB"), "gap"])
    assert history.loc[("2023-2024", "FB"), "label"] == "Lateral"


def test_league_highlights_use_a_cut_relative_to_each_league() -> None:
    base = {"position_group": "FB", "minutes": 1000.0, "Age": 25.0, "value_eur_m": 10.0}
    players = pd.concat(
        [
            _scoped([{**base, "stint": "Forte", "score": 75.0}, {**base, "stint": "Médio", "score": 65.0}], OTHER_SCOPE),
            _scoped(
                [
                    {**base, "stint": "Caro", "score": 80.0, "value_eur_m": 90.0},
                    {**base, "stint": "SemValor", "score": 72.0, "value_eur_m": math.nan},
                    {**base, "stint": "Velho", "score": 85.0, "Age": 34.0},
                ],
                Scope("Bundesliga", "2024-2025"),
            ),
            _scoped([{**base, "stint": "MesmaLiga", "score": 90.0}]),
        ],
        ignore_index=True,
    )
    highlights = league_highlights(players, "2024-2025", "FB", ["La_Liga", "Bundesliga"], (18.0, 30.0), 20.0)
    assert sorted(highlights["stint"]) == ["Forte", "SemValor"]
    assert HIGHLIGHT_SCORE == 70.0


def test_incumbent_is_the_squad_player_with_most_minutes() -> None:
    base = {"position_group": "FB", "Squad": "Caso", "score": 50.0}
    players = _scoped([{**base, "stint": "Reserva", "minutes": 900.0}, {**base, "stint": "Titular", "minutes": 2500.0}])
    assert incumbent(players, CASE_SCOPE, "Caso", "FB") == "Titular"
    assert incumbent(players, CASE_SCOPE, "Caso", "CB") is None
