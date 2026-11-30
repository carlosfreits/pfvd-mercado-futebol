"""Executa o dashboard real em modo de teste."""

from streamlit.testing.v1 import AppTest

from src.rating import POSITION_LABELS

APP_PATH = "../app.py"
TIMEOUT_SECONDS = 120
CODE_BY_LABEL = {label: code for code, label in POSITION_LABELS.items()}
LEAGUE, SEASON, CLUB, POSITION = range(4)
CASE_BUDGET_EUR_M = 25
LOW_BUDGET_EUR_M = 5


def _run_app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=TIMEOUT_SECONDS).run()


def _metric_values(app: AppTest) -> dict[str, str]:
    return {metric.label: metric.value for metric in app.metric}


def _with_budget(app: AppTest, budget: int = CASE_BUDGET_EUR_M) -> AppTest:
    app.sidebar.toggle[0].set_value(True).run()
    app.sidebar.slider[1].set_value(budget).run()
    return app


def test_default_case_renders_without_errors() -> None:
    app = _run_app()
    assert not app.exception
    selects = [box.value for box in app.sidebar.selectbox]
    assert selects == ["Premier_League", "2024-2025", "Brentford", "FB"]


def test_default_cards_show_the_case_numbers() -> None:
    metrics = _metric_values(_run_app())
    assert metrics["Posição mais fraca"] == "Lateral"
    assert metrics["Nota do Brentford"] == "36,7"
    assert metrics["Mediana da liga"] == "50,9"


def test_every_club_and_position_renders_without_errors() -> None:
    app = _run_app()
    for club in list(app.sidebar.selectbox[CLUB].options):
        app.sidebar.selectbox[CLUB].set_value(club).run()
        assert not app.exception, club
        for label in list(app.sidebar.selectbox[POSITION].options):
            app.sidebar.selectbox[POSITION].set_value(CODE_BY_LABEL[label]).run()
            assert not app.exception, (club, label)


def test_budget_keeps_spence_among_the_picks() -> None:
    app = _with_budget(_run_app())
    assert not app.exception
    candidates = next(box for box in app.main.selectbox if box.label == "Candidato")
    assert "Djed Spence (Tottenham)" in candidates.options


def test_low_budget_replaces_player_cards_with_a_message() -> None:
    app = _with_budget(_run_app(), LOW_BUDGET_EUR_M)
    app.sidebar.slider[0].set_value((18, 21)).run()
    assert not app.exception
    assert "Candidato" not in [box.label for box in app.main.selectbox]
    assert _metric_values(app)["Indicados"] == "0"
    assert all("Nenhum jogador atende às regras" in box.value for box in app.info)


def test_players_tab_starts_with_first_pick_against_the_incumbent() -> None:
    selects = {box.label: box.value for box in _with_budget(_run_app()).main.selectbox}
    assert selects["Comparar com"] == "Kristoffer Ajer"


def test_players_tab_handles_no_comparison() -> None:
    app = _run_app()
    comparison = next(box for box in app.main.selectbox if box.label == "Comparar com")
    comparison.set_value("Só a mediana da posição").run()
    assert not app.exception


def test_budget_is_disabled_outside_the_current_season() -> None:
    app = _run_app()
    app.sidebar.selectbox[SEASON].set_value("2022-2023").run()
    assert not app.exception
    assert app.sidebar.toggle[0].disabled
    assert any("o valor do Transfermarkt é de 2025" in caption.value for caption in app.sidebar.caption)


def test_sustained_rule_is_disabled_in_the_first_season() -> None:
    app = _run_app()
    app.sidebar.selectbox[SEASON].set_value("2020-2021").run()
    assert not app.exception
    assert app.sidebar.checkbox[0].disabled


def test_budget_counts_the_players_without_a_known_value() -> None:
    app = _with_budget(_run_app())
    app.sidebar.slider[0].set_value((18, 30)).run()
    assert not app.exception
    assert _metric_values(app)["Sem valor conhecido"] == "4"
    assert any("Antonee Robinson" in caption.value for caption in app.caption)


def test_picks_come_with_the_market_value_warning() -> None:
    app = _run_app()
    assert any("não o preço de uma transferência" in caption.value for caption in app.caption)


def test_every_tab_shows_its_charts() -> None:
    app = _run_app()
    # Diagnóstico + histórico, mercado + outras ligas, decisão, radar + comparação + evolução.
    assert len(app.get("plotly_chart")) == 8


def test_header_shows_the_value_coverage_of_the_scope() -> None:
    app = _run_app()
    assert any("valor conhecido para" in block.value and "%" in block.value for block in app.markdown)


def _scenario(league: str, club: str, position: str) -> AppTest:
    app = _run_app()
    app.sidebar.selectbox[LEAGUE].set_value(league).run()
    app.sidebar.selectbox[CLUB].set_value(club).run()
    app.sidebar.selectbox[POSITION].set_value(position).run()
    return app


def test_position_without_picks_explains_instead_of_failing() -> None:
    app = _scenario("Premier_League", "Everton", "GK")
    assert not app.exception
    assert _metric_values(app)["Indicados"] == "0"
    assert any("Nenhum jogador atende às regras" in box.value for box in app.info)


def test_club_with_a_single_player_in_the_position() -> None:
    app = _scenario("Bundesliga", "Dortmund", "GK")
    assert not app.exception
    selects = {box.label: box.value for box in app.main.selectbox}
    assert selects["Comparar com"] == "Gregor Kobel"


def test_promoted_club_renders_the_history_with_gaps() -> None:
    app = _scenario("Premier_League", "Ipswich Town", "FB")
    assert not app.exception
    assert len(app.get("plotly_chart")) == 8


def test_player_with_two_stints_in_the_same_season() -> None:
    app = _scenario("Premier_League", "Brentford", "CB")
    player = next(box for box in app.main.selectbox if box.label == "Jogador")
    assert {"Trevoh Chalobah (Chelsea)", "Trevoh Chalobah (Crystal Palace)"} <= set(player.options)
    player.set_value("Trevoh Chalobah (Crystal Palace)").run()
    assert not app.exception
