"""Gráficos do produto. O mesmo código gera as figuras do artigo e as do dashboard.

Codificação fixa em todas as telas: azul e losango para o clube analisado, laranja
e círculo grande para jogadores indicados, cinza para o contexto da liga. Cor e
forma são redundantes, para a identidade não depender só da cor.

O artigo usa `ARTICLE_THEME` (claro) e o dashboard, `NIGHT_THEME` (escuro). Os dois
mantêm os mesmos matizes; só a luminosidade muda para funcionar em cada fundo.
As cores de jogador (clube, indicado, foco e segundo jogador) foram conferidas com
um validador de daltonismo e contraste em todos os pares, nos dois fundos.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.rating import (
    BASE_SCORE,
    HIGHLIGHT_SCORE,
    MIN_MINUTES,
    POSITION_LABELS,
    POSITION_WEIGHTS,
    RARE_EVENT_METRICS,
    rank_player_metrics,
    squad_floor,
)
from src.scope import LEAGUES, SEASONS, Scope, in_scope, scope_label, season_label


@dataclass(frozen=True)
class ChartTheme:
    """Cores e fonte de um gráfico, sem alterar a codificação nem os dados."""

    club: str
    pick: str
    context: str
    median: str
    ink: str
    secondary_ink: str
    grid: str
    axis: str
    surface: str
    hover_background: str
    font: str
    focus: str = "#2bab95"
    second_player: str = "#b04c9a"
    # Escala divergente do diagnóstico no tempo: vermelho abaixo da mediana, cinza neutro
    # no zero e azul acima. Os polos vêm da paleta de referência e foram validados para
    # daltonismo e contraste nos dois fundos.
    below: str = "#ec4647"
    neutral: str = "#efefef"
    above: str = "#257de0"


class RadarRole(Enum):
    """Papel do jogador, que define a cor e a forma em todos os gráficos de jogador."""

    CLUB = "club"
    PICK = "pick"
    OTHER = "other"


ARTICLE_THEME = ChartTheme(
    club="#2a78d6",
    pick="#eb6834",
    # Escuro o bastante para 3:1 com o fundo claro, sem competir com azul e laranja.
    context="#8a887f",
    median="#52514e",
    ink="#0b0b0b",
    secondary_ink="#52514e",
    grid="#e1e0d9",
    axis="#c3c2b7",
    surface="#fcfcfb",
    hover_background="#ffffff",
    font='system-ui, -apple-system, "Segoe UI", sans-serif',
)
NIGHT_THEME = ChartTheme(
    club="#4b93ea",
    pick="#e96630",
    context="#8fa398",
    median="#eef5ef",
    ink="#eef5ef",
    secondary_ink="#c3d1c8",
    grid="#1d3a2b",
    axis="#3d5c4b",
    surface="#0b1f17",
    hover_background="#12301f",
    font="Barlow, system-ui, sans-serif",
    below="#eb6263",
    neutral="#383838",
    above="#338ced",
)

JITTER_SEED = 7
JITTER_WIDTH = 0.22
AGE_JITTER = 0.25
AGE_TICK_STEP = 2
PICK_LABELS = 5
# Espaço que um nome ocupa à direita do ponto, em anos e em pontos de nota.
LABEL_SPAN_YEARS = 2.5
LABEL_HEIGHT_POINTS = 4.0
MARKET_HEIGHT = 640
FADED_OPACITY = 0.4
OPEN_PICK_SIZE = 12
OPEN_CONTEXT_SIZE = 8
PANEL_SPACING = 0.03
PANEL_AGE_TICK = 5
PANEL_HEIGHT = 560
EVOLUTION_HEIGHT = 480
EVOLUTION_MARGIN_BOTTOM = 56
EVOLUTION_LABEL_SHIFT = 18
FIGURE_WIDTH = 960
MARGIN_TOP = 120
MARGIN_BOTTOM = 130
SUBTITLE_LINE_PX = 24
TITLE_PAD_PX = 32
LEGEND_OFFSET_PX = 84
AXIS_TITLE_STANDOFF = 12
BASE_FONT_SIZE = 16
SMALL_FONT_SIZE = 13
TITLE_FONT_SIZE = 22
RADAR_HEIGHT = 640
RADAR_LABEL_WIDTH = 13
RADAR_DOMAIN_X = [0.22, 0.78]
RADAR_DOMAIN_Y = [0.1, 0.86]
RADAR_MARGIN_BOTTOM = 90
RADAR_LEGEND_Y = -0.07
RADAR_RINGS = [25, 50, 75, 100]
MEDIAN_PERCENTILE = 50
DOT_ROW_PX = 56
DOT_MIN_HEIGHT = 440
DOT_EXTRA_PX = 220
# Diferenças maiores que isto (em pontos de nota) saturam a cor; o número da célula segue exato.
HEATMAP_LIMIT = 30.0
HEATMAP_ROW_PX = 52
HEATMAP_EXTRA_PX = 170
HEATMAP_MARGIN_BOTTOM = 24
CELL_GAP_PX = 2
MISSING_CELL = "–"


def _decimal(value: float, pattern: str = ".1f") -> str:
    """Formata com vírgula decimal e sinal de menos, como no restante do texto."""
    return format(value, pattern).replace(".", ",").replace("-", "−")


def _apply_layout(figure: go.Figure, title: str, subtitle: str, height: int, theme: ChartTheme) -> go.Figure:
    top = MARGIN_TOP + SUBTITLE_LINE_PX * subtitle.count("<br>")
    plot_height = height - top - MARGIN_BOTTOM
    figure.update_layout(
        separators=",.",
        title={
            "text": f"<b>{title}</b><br><span style='font-size:{BASE_FONT_SIZE}px;color:{theme.secondary_ink}'>{subtitle}</span>",
            "x": 0,
            "xanchor": "left",
            "y": 1,
            "yref": "container",
            "yanchor": "top",
            "pad": {"t": TITLE_PAD_PX},
            "font": {"size": TITLE_FONT_SIZE, "color": theme.ink},
        },
        meta={"headline": title, "subtitle": subtitle},
        template="none",
        height=height,
        margin={"l": 8, "r": 24, "t": top, "b": MARGIN_BOTTOM},
        paper_bgcolor=theme.surface,
        plot_bgcolor=theme.surface,
        font={"family": theme.font, "size": BASE_FONT_SIZE, "color": theme.secondary_ink},
        legend={"orientation": "h", "x": 0, "y": -LEGEND_OFFSET_PX / plot_height, "xanchor": "left", "yanchor": "top"},
        hoverlabel={"bgcolor": theme.hover_background, "font": {"color": theme.ink, "family": theme.font}},
    )
    axis_style = {"gridcolor": theme.grid, "linecolor": theme.axis, "zeroline": False, "automargin": True}
    figure.update_xaxes(**axis_style, title_standoff=AXIS_TITLE_STANDOFF)
    figure.update_yaxes(**axis_style)
    return figure


def diagnosis_chart(
    players: pd.DataFrame, scope: Scope, diagnosis: pd.DataFrame, club: str, theme: ChartTheme = ARTICLE_THEME
) -> go.Figure:
    """Mostra cada posição do clube sobre a distribuição da liga-temporada, da pior para a melhor.

    A diferença para a mediana fica no rótulo de cada linha, junto da posição a que se refere.
    """
    ordered = diagnosis.sort_values("gap", ascending=False).reset_index(drop=True)
    rows = {position: index for index, position in enumerate(ordered["position_group"])}
    scoped = in_scope(players, scope)
    subset = scoped[scoped["position_group"].isin(rows)]
    is_club = subset["Squad"] == club
    jitter = np.random.default_rng(JITTER_SEED).uniform(-JITTER_WIDTH, JITTER_WIDTH, len(subset))
    subset_rows = subset["position_group"].map(rows).to_numpy() + jitter

    figure = go.Figure()
    league = subset[~is_club]
    figure.add_scatter(
        x=league["score"],
        y=subset_rows[~is_club.to_numpy()],
        mode="markers",
        name="Outros jogadores da liga",
        marker={"color": theme.context, "size": 8, "opacity": 0.65},
        customdata=league[["Player", "Squad"]],
        hovertemplate="%{customdata[0]} (%{customdata[1]})<br>Nota %{x:.1f}<extra></extra>",
    )
    figure.add_scatter(
        x=ordered["league_median"],
        y=ordered.index,
        mode="markers",
        name="Mediana da liga",
        marker={"symbol": "line-ns", "color": theme.median, "size": 26, "line": {"width": 3, "color": theme.median}},
        hovertemplate="Mediana da liga: %{x:.1f}<extra></extra>",
    )
    squad = subset[is_club]
    figure.add_scatter(
        x=squad["score"],
        y=subset_rows[is_club.to_numpy()],
        mode="markers",
        name=club,
        marker={"symbol": "diamond", "color": theme.club, "size": 13, "line": {"width": 2, "color": theme.surface}},
        customdata=squad[["Player", "minutes"]],
        hovertemplate="%{customdata[0]}<br>Nota %{x:.1f} em %{customdata[1]:.0f} min<extra></extra>",
    )
    worst = ordered.iloc[-1]
    ticktext = []
    for label, gap in zip(ordered["label"], ordered["gap"]):
        value = _decimal(gap, "+.1f")
        value = f"<b>{value}</b>" if label == worst["label"] else value
        name = f"<b>{label}</b>" if label == worst["label"] else label
        ticktext.append(f"{name.replace(' / ', ' /<br>')} <span style='color:{theme.ink}'>{value}</span>")
    figure.update_xaxes(title="Nota de desempenho (50 = média da posição)", range=[-2, 102], tickvals=list(range(0, 101, 25)))
    figure.update_yaxes(
        tickmode="array",
        tickvals=list(ordered.index),
        ticktext=ticktext,
        showgrid=False,
        range=[-0.6, len(ordered) - 0.4],
    )
    return _apply_layout(
        figure,
        f"{worst['label']}: a posição mais fraca do {club}",
        f"Notas na {scope_label(*scope)}, jogadores com {MIN_MINUTES} minutos ou mais. "
        f"<br>O número ao lado da posição é a diferença do {club} para a mediana.",
        height=540,
        theme=theme,
    )


def _rgb(color: str) -> np.ndarray:
    return np.array([int(color[index : index + 2], 16) for index in (1, 3, 5)], dtype=float)


def _luminance(rgb: np.ndarray) -> float:
    channels = rgb / 255.0
    linear = np.where(channels <= 0.03928, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4)
    return float(linear @ np.array([0.2126, 0.7152, 0.0722]))


def _contrast(first: np.ndarray, second: np.ndarray) -> float:
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _diverging_rgb(value: float, theme: ChartTheme) -> np.ndarray:
    """Cor da célula: interpola do neutro até o polo, proporcional à diferença, como faz o Plotly."""
    share = min(abs(value), HEATMAP_LIMIT) / HEATMAP_LIMIT
    pole = theme.above if value > 0 else theme.below
    return _rgb(theme.neutral) + share * (_rgb(pole) - _rgb(theme.neutral))


def _cell_ink(value: float, theme: ChartTheme) -> str:
    """Escolhe, entre a tinta do tema e a cor do fundo, a de maior contraste com a célula."""
    if pd.isna(value):
        return theme.secondary_ink
    cell = _diverging_rgb(value, theme)
    return max((theme.ink, theme.surface), key=lambda ink: _contrast(_rgb(ink), cell))


def diagnosis_history_chart(
    history: pd.DataFrame, scope: Scope, club: str, theme: ChartTheme = ARTICLE_THEME
) -> go.Figure:
    """Mapa de calor posição × temporada com a diferença do clube para a mediana da posição na liga.

    Responde se a fraqueza é crônica ou pontual. A cor é um canal menos preciso que a
    posição, então cada célula traz o número; a escala é divergente e centrada em zero.
    Células vazias (traço) são temporadas fora da liga ou sem jogador com 720 minutos.
    """
    positions = list(POSITION_WEIGHTS)
    seasons = list(dict.fromkeys(history["season"]))
    grid = history.set_index(["position_group", "season"])
    gaps = grid["gap"].unstack("season").reindex(index=positions, columns=seasons)
    details = grid[["club_score", "league_median", "club_players"]]
    customdata = [
        [details.loc[(position, season)].tolist() for season in seasons] for position in positions
    ]
    labels = [POSITION_LABELS[position] for position in positions]
    columns = [
        f"<b>{season_label(season)}</b>" if season == scope.season else season_label(season) for season in seasons
    ]

    figure = go.Figure()
    figure.add_heatmap(
        z=gaps.to_numpy(),
        x=columns,
        y=labels,
        zmid=0,
        zmin=-HEATMAP_LIMIT,
        zmax=HEATMAP_LIMIT,
        colorscale=[[0.0, theme.below], [0.5, theme.neutral], [1.0, theme.above]],
        xgap=CELL_GAP_PX,
        ygap=CELL_GAP_PX,
        customdata=customdata,
        hovertemplate=(
            f"%{{y}}, %{{x}}<br>{club}: %{{customdata[0]:.1f}} × mediana %{{customdata[1]:.1f}}"
            "<br>Diferença: %{z:+.1f} com %{customdata[2]:.0f} jogador(es)<extra></extra>"
        ),
        hoverongaps=False,
        colorbar={
            "title": {"text": "Diferença", "side": "top"},
            "tickvals": [-HEATMAP_LIMIT, 0, HEATMAP_LIMIT],
            "ticktext": [f"−{HEATMAP_LIMIT:.0f} ou menos", "0", f"+{HEATMAP_LIMIT:.0f} ou mais"],
            "thickness": 12,
            "outlinewidth": 0,
        },
    )
    for row, position in enumerate(positions):
        for column, season in enumerate(seasons):
            value = gaps.loc[position, season]
            figure.add_annotation(
                x=columns[column],
                y=labels[row],
                text=MISSING_CELL if pd.isna(value) else _decimal(value, "+.1f"),
                showarrow=False,
                font={"size": BASE_FONT_SIZE, "color": _cell_ink(value, theme)},
            )
    figure.update_xaxes(side="top", showgrid=False)
    figure.update_yaxes(autorange="reversed", showgrid=False)

    below = (gaps < 0).sum(axis=1)
    seen = gaps.notna().sum(axis=1)
    worst = below.idxmax() if seen.sum() else None
    if worst is None:
        headline = f"Sem diagnóstico do {club} na {LEAGUES[scope.league]}"
    else:
        headline = (
            f"{POSITION_LABELS[worst]}: abaixo da mediana em {below[worst]} de {seen[worst]} temporadas do {club}"
        )
    _apply_layout(
        figure,
        headline,
        f"Nota do {club} na posição (média ponderada por minutos) menos a mediana da {LEAGUES[scope.league]}. "
        f"<br>Azul: acima da mediana; vermelho: abaixo. {MISSING_CELL}: fora da liga ou sem jogador com {MIN_MINUTES} minutos.",
        height=HEATMAP_ROW_PX * len(positions) + HEATMAP_EXTRA_PX,
        theme=theme,
    )
    # Sem legenda horizontal embaixo: a escala de cor fica à direita.
    return figure.update_layout(margin={"b": HEATMAP_MARGIN_BOTTOM})


def _value_text(values: pd.Series) -> pd.Series:
    """Valor de mercado para o hover, ou o aviso de que não há dado no Transfermarkt."""
    return values.map(lambda value: "sem valor no Transfermarkt" if pd.isna(value) else f"€{_decimal(value)} mi")


def _market_hover(frame: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    value = frame["value_eur_m"] if "value_eur_m" in frame else pd.Series(np.nan, index=frame.index)
    data = frame[["stint", "Squad", "Age", "minutes"]].assign(value=_value_text(value))
    template = (
        "%{customdata[0]} (%{customdata[1]})<br>%{customdata[2]:.0f} anos, %{customdata[3]:.0f} min"
        "<br>Nota %{y:.1f}<br>Valor: %{customdata[4]}<extra></extra>"
    )
    return data, template


def _label_sides(ages: np.ndarray, scores: np.ndarray) -> list[str]:
    """Põe o nome à direita do ponto, ou à esquerda quando outro ponto ocupa o espaço à direita."""
    sides = []
    for age, score in zip(ages, scores, strict=True):
        blocked = ((ages > age) & (ages - age < LABEL_SPAN_YEARS) & (np.abs(scores - score) < LABEL_HEIGHT_POINTS)).any()
        sides.append("middle left" if blocked else "middle right")
    return sides


def _open_marker(color: str, size: int) -> dict[str, object]:
    """Círculo vazado: a forma, e não só a cor, indica que o valor é desconhecido."""
    return {"symbol": "circle-open", "color": color, "size": size, "line": {"width": 2, "color": color}}


def _context_layers(
    others: pd.DataFrame, theme: ChartTheme, budget_eur_m: float | None
) -> list[tuple[pd.DataFrame, str, dict[str, object]]]:
    """Camadas cinza do contexto: uma só sem orçamento; com orçamento, separadas pela situação do valor."""
    base = {"color": theme.context, "size": 9, "opacity": 0.8}
    if budget_eur_m is None:
        return [(others, "Outros jogadores da posição", base)]
    value = others["value_eur_m"]
    return [
        (others[value <= budget_eur_m], "Outros, dentro do orçamento", base),
        (others[value > budget_eur_m], "Acima do orçamento", {**base, "opacity": FADED_OPACITY}),
        (others[value.isna()], "Sem valor no Transfermarkt", _open_marker(theme.context, OPEN_CONTEXT_SIZE)),
    ]


def _jittered_age(frame: pd.DataFrame) -> np.ndarray:
    """Idade com deslocamento pequeno e fixo, para pontos da mesma idade não se sobreporem."""
    rng = np.random.default_rng(JITTER_SEED)
    return frame["Age"].to_numpy(dtype=float) + rng.uniform(-AGE_JITTER, AGE_JITTER, len(frame))


def market_chart(
    players: pd.DataFrame,
    scope: Scope,
    picks: pd.DataFrame,
    club: str,
    position: str,
    age_range: tuple[float, float] | None = None,
    theme: ChartTheme = ARTICLE_THEME,
    budget_eur_m: float | None = None,
    unpriced: pd.DataFrame | None = None,
) -> go.Figure:
    """Nota × idade dos jogadores da posição na liga-temporada, com as regras de indicação.

    A idade existe para todos os jogadores e pesa no custo e na revenda; o valor de
    mercado, que só existe para parte deles, fica no hover. A linha azul é a nota média
    do elenco (quem está acima dela supera o elenco) e a faixa sombreada, a idade buscada.

    Com orçamento, a forma e a opacidade mostram a situação de cada jogador: marcador
    cheio cabe no orçamento, esmaecido está acima e vazado não tem valor conhecido.
    `unpriced` são os que passam nas regras de desempenho mas não têm valor: aparecem
    como círculo laranja vazado, para não sumirem.
    """
    scoped = in_scope(players, scope)
    group = scoped[scoped["position_group"] == position]
    squad = group[group["Squad"] == club]
    unpriced = picks.iloc[:0] if unpriced is None else unpriced
    shown = set(picks["stint"]) | set(unpriced["stint"])
    others = group[(group["Squad"] != club) & ~group["stint"].isin(shown)]
    floor = squad_floor(players, scope, club, position)

    figure = go.Figure()
    if age_range is not None:
        # As idades são inteiras: a faixa vai meio ano além de cada ponta, para cobrir o deslocamento dos pontos.
        figure.add_vrect(
            x0=age_range[0] - 0.5, x1=age_range[1] + 0.5, fillcolor=theme.grid, opacity=0.5, line_width=0, layer="below"
        )
    for frame, name, marker in (
        *_context_layers(others, theme, budget_eur_m),
        (squad, f"Elenco do {club}", {"symbol": "diamond", "color": theme.club, "size": 14}),
        (unpriced, "Atende às regras, sem valor conhecido", _open_marker(theme.pick, OPEN_PICK_SIZE)),
    ):
        if frame.empty:
            continue
        data, template = _market_hover(frame)
        figure.add_scatter(
            x=_jittered_age(frame),
            y=frame["score"],
            mode="markers",
            name=name,
            marker={"line": {"width": 2, "color": theme.surface}, **marker},
            customdata=data,
            hovertemplate=template,
        )
    data, template = _market_hover(picks)
    labelled = set(picks.nlargest(PICK_LABELS, "score")["stint"])
    ages = _jittered_age(picks)
    figure.add_scatter(
        x=ages,
        y=picks["score"],
        mode="markers+text",
        name="Indicados pelas regras",
        text=[stint if stint in labelled else "" for stint in picks["stint"]],
        textposition=_label_sides(ages, picks["score"].to_numpy(dtype=float)),
        textfont={"color": theme.ink, "size": SMALL_FONT_SIZE},
        marker={"color": theme.pick, "size": 14, "line": {"width": 2, "color": theme.surface}},
        customdata=data,
        hovertemplate=template,
    )
    figure.add_hline(y=floor, line={"color": theme.club, "width": 1})
    figure.add_annotation(
        x=0,
        xref="paper",
        y=floor,
        xanchor="left",
        yanchor="bottom",
        showarrow=False,
        text=f"Média do elenco: {_decimal(floor)}",
        font={"color": theme.secondary_ink, "size": SMALL_FONT_SIZE},
    )
    figure.update_xaxes(title="Idade (anos)", dtick=AGE_TICK_STEP)
    figure.update_yaxes(title="Nota (50 = média da posição)", range=[0, 105])

    rules = ["nota acima do elenco"]
    if age_range:
        rules.append(f"{age_range[0]:.0f} a {age_range[1]:.0f} anos")
    if budget_eur_m is not None:
        rules.append(f"até €{_decimal(budget_eur_m, '.0f')} mi")
    subtitle = (
        f"{scope_label(*scope)}, jogadores com {MIN_MINUTES} minutos ou mais. Os {PICK_LABELS} indicados de maior nota "
        "têm o nome no gráfico; <br>os demais aparecem ao passar o cursor, com o valor de mercado quando existe."
    )
    if budget_eur_m is not None:
        verb = "atende" if len(unpriced) == 1 else "atendem"
        subtitle += (
            "<br>Valor do Transfermarkt (2025): esmaecido está acima do orçamento e vazado não tem valor. "
            f"{len(unpriced)} {verb} às regras sem valor conhecido."
        )
    return _apply_layout(
        figure, _market_headline(len(picks), position, rules), subtitle, height=MARKET_HEIGHT, theme=theme
    )


def _market_headline(count: int, position: str, rules: list[str]) -> str:
    """Título com a conclusão: quantas opções e por quais regras, como em "3 opções para lateral: A, B e C"."""
    label = POSITION_LABELS[position].lower()
    if count == 0:
        return f"Nenhuma opção para {label} atende às regras"
    joined = rules[0] if len(rules) == 1 else f"{', '.join(rules[:-1])} e {rules[-1]}"
    return f"{count} {'opção' if count == 1 else 'opções'} para {label}: {joined}"


def other_leagues_chart(
    players: pd.DataFrame,
    season: str,
    position: str,
    leagues: list[str],
    highlights: pd.DataFrame,
    age_range: tuple[float, float] | None = None,
    theme: ChartTheme = ARTICLE_THEME,
    budget_eur_m: float | None = None,
) -> go.Figure:
    """Um painel por liga com nota × idade da posição, destacando quem tem nota 70 ou mais.

    Painéis separados (pequenos múltiplos) porque a nota é relativa a cada liga: colocar
    todas no mesmo eixo sugeriria uma comparação direta que os dados não permitem. O eixo
    da nota é o mesmo em todos os painéis, e a linha tracejada marca o corte de 70. Sem
    nomes nos pontos: os painéis são estreitos e os nomes se sobreporiam; eles aparecem
    no hover e na tabela de destaques.
    """
    figure = make_subplots(
        rows=1,
        cols=len(leagues),
        shared_yaxes=True,
        horizontal_spacing=PANEL_SPACING,
        subplot_titles=[LEAGUES[league] for league in leagues],
    )
    for column, league in enumerate(leagues, start=1):
        group = players[
            (players["season"] == season) & (players["league"] == league) & (players["position_group"] == position)
        ]
        stars = highlights[highlights["league"] == league]
        context = group[~group["stint"].isin(stars["stint"])]
        context_name = "Outros jogadores da posição" if budget_eur_m is None else "Outros (nota abaixo de 70 ou acima do orçamento)"
        layers = [(context, context_name, {"color": theme.context, "size": 7, "opacity": 0.7})]
        if budget_eur_m is None:
            layers.append((stars, "Destaques (nota 70 ou mais)", {"color": theme.pick, "size": 11}))
        else:
            priced = stars["value_eur_m"].notna()
            layers.append((stars[priced], "Destaques dentro do orçamento", {"color": theme.pick, "size": 11}))
            layers.append((stars[~priced], "Destaques sem valor conhecido", _open_marker(theme.pick, OPEN_PICK_SIZE)))
        for frame, name, marker in layers:
            if frame.empty:
                continue
            data, template = _market_hover(frame)
            figure.add_scatter(
                x=_jittered_age(frame),
                y=frame["score"],
                mode="markers",
                name=name,
                legendgroup=name,
                showlegend=name not in {trace.name for trace in figure.data},
                marker={"line": {"width": 1, "color": theme.surface}, **marker},
                customdata=data,
                hovertemplate=template,
                row=1,
                col=column,
            )
        if age_range is not None:
            figure.add_vrect(
                x0=age_range[0] - 0.5, x1=age_range[1] + 0.5, fillcolor=theme.grid, opacity=0.5, line_width=0,
                layer="below", row=1, col=column,
            )
        figure.add_hline(y=HIGHLIGHT_SCORE, line={"color": theme.median, "width": 1, "dash": "dash"}, row=1, col=column)
    figure.update_xaxes(title="Idade", dtick=PANEL_AGE_TICK)
    figure.update_yaxes(range=[0, 105])
    figure.update_yaxes(title="Nota na própria liga", row=1, col=1)
    figure.update_annotations(font={"size": BASE_FONT_SIZE, "color": theme.ink})

    label = POSITION_LABELS[position].lower()
    count = len(highlights)
    headline = (
        f"{count} {'destaque' if count == 1 else 'destaques'} para {label} em outras ligas"
        if count
        else f"Nenhum destaque para {label} em outras ligas com estes filtros"
    )
    budget = "" if budget_eur_m is None else f" Sem quem vale mais de €{_decimal(budget_eur_m, '.0f')} mi."
    subtitle = (
        f"{season_label(season)}. Tracejado: nota 70, um desvio-padrão acima da média da posição na própria liga.{budget}"
        "<br>A nota é relativa a cada liga, então compare a posição dentro do painel, e não entre painéis."
    )
    return _apply_layout(figure, headline, subtitle, height=PANEL_HEIGHT, theme=theme)


def _league_segments(history: pd.DataFrame) -> list[pd.DataFrame]:
    """Separa a série em trechos contínuos: troca de liga ou temporada sem nota abre um trecho novo."""
    ordered = history.sort_values(["season", "league"]).reset_index(drop=True)
    position = ordered["season"].map(SEASONS.index)
    breaks = ordered["league"].ne(ordered["league"].shift()) | position.diff().ne(1)
    return [segment for _, segment in ordered.groupby(breaks.cumsum())]


def evolution_chart(
    history: pd.DataFrame, name: str, position: str, role: RadarRole, theme: ChartTheme = ARTICLE_THEME
) -> go.Figure:
    """Nota do jogador na posição em cada temporada, com a média da posição como referência.

    Série temporal, por isso linha. A nota é relativa à liga de cada temporada: quando o
    jogador muda de liga, a linha se interrompe e o novo trecho recebe o nome da liga,
    para não sugerir que os valores estão na mesma escala. A cor e a forma do marcador
    seguem o papel do jogador, como nos demais gráficos.
    """
    color, symbol = _role_style(role, theme)
    labels = [season_label(season) for season in SEASONS]
    figure = go.Figure()
    for index, segment in enumerate(_league_segments(history)):
        x = [season_label(season) for season in segment["season"]]
        figure.add_scatter(
            x=x,
            y=segment["score"],
            mode="lines+markers",
            name=name,
            showlegend=index == 0,
            line={"color": color, "width": 2},
            marker={"color": color, "symbol": symbol, "size": 11, "line": {"width": 2, "color": theme.surface}},
            customdata=segment[["clubs", "minutes"]].assign(league=segment["league"].map(LEAGUES)),
            hovertemplate=(
                "%{x}: nota %{y:.1f}<br>%{customdata[2]}, %{customdata[0]}<br>%{customdata[1]:.0f} min<extra></extra>"
            ),
        )
        figure.add_annotation(
            x=x[0],
            y=segment["score"].iloc[0],
            text=LEAGUES[segment["league"].iloc[0]],
            yshift=EVOLUTION_LABEL_SHIFT,
            showarrow=False,
            font={"size": SMALL_FONT_SIZE, "color": theme.secondary_ink},
        )
    figure.add_hline(y=BASE_SCORE, line={"color": theme.median, "width": 1, "dash": "dash"})
    figure.update_xaxes(type="category", categoryorder="array", categoryarray=labels, range=[-0.5, len(labels) - 0.5])
    figure.update_yaxes(title="Nota (50 = média)", range=[0, 110])

    label = POSITION_LABELS[position].lower()
    above = int((history["score"] > BASE_SCORE).sum())
    seasons = history["season"].nunique()
    headline = (
        f"{name}: acima da média como {label} em {above} de {len(history)} temporadas avaliadas"
        if len(history)
        else f"{name}: sem temporada com {MIN_MINUTES} minutos como {label}"
    )
    subtitle = (
        f"Temporadas com {MIN_MINUTES} minutos ou mais na posição, nas cinco ligas. Tracejado: média da posição (50). "
        "<br>A nota é relativa à liga de cada temporada; a linha se interrompe na troca de liga ou em temporada sem nota."
    )
    if seasons < len(history):
        subtitle += " Na mesma temporada, dois pontos indicam duas ligas."
    _apply_layout(figure, headline, subtitle, height=EVOLUTION_HEIGHT, theme=theme)
    # Um jogador só: o título já o nomeia, então não há legenda e a margem de baixo encolhe.
    return figure.update_layout(showlegend=False, margin={"b": EVOLUTION_MARGIN_BOTTOM})


def _role_style(role: RadarRole, theme: ChartTheme) -> tuple[str, str]:
    """Mantém azul e losango para o clube e laranja e círculo para os indicados."""
    styles = {
        RadarRole.CLUB: (theme.club, "diamond"),
        RadarRole.PICK: (theme.pick, "circle"),
        RadarRole.OTHER: (theme.focus, "square"),
    }
    return styles[role]


def _pair_styles(first: RadarRole, second: RadarRole, theme: ChartTheme) -> list[tuple[str, str]]:
    """Dois jogadores do mesmo grupo teriam cor e forma iguais, então o segundo muda as duas."""
    second_style = (theme.second_player, "triangle-up") if first == second else _role_style(second, theme)
    return [_role_style(first, theme), second_style]


def _plotted(profile: pd.DataFrame) -> pd.DataFrame:
    return profile[~profile["metric"].isin(RARE_EVENT_METRICS)]


def short_name(stint: str) -> str:
    """Sobrenome para textos curtos, sem o clube que o rótulo ganha entre parênteses em homônimos.

    `Djed Spence` vira `Spence`; `Danilo (Juventus)` vira `Danilo (Juventus)`, porque o
    nome sozinho não distingue os dois Danilos.
    """
    if "(" in stint:
        return stint
    return stint.split()[-1]


def _rare_note(profile: pd.DataFrame, names: list[str]) -> str:
    """Resume em contagens os eventos raros que ficam fora dos gráficos de percentil."""
    rare = profile[profile["metric"].isin(RARE_EVENT_METRICS)]
    parts = []
    for label, rows in rare.groupby("label", sort=False):
        totals = rows.set_index("stint")["season_total"]
        counts = ", ".join(f"{short_name(name)} {totals[name]:.0f}" for name in names if name in totals)
        parts.append(f"{label.lower()} na temporada: {counts}")
    return "Evento raro, mostrado em contagem: " + "; ".join(parts) + "." if parts else ""


def comparison_chart(
    profile: pd.DataFrame,
    candidate: str,
    incumbent: str,
    theme: ChartTheme = ARTICLE_THEME,
    candidate_role: RadarRole = RadarRole.PICK,
    incumbent_role: RadarRole = RadarRole.CLUB,
) -> go.Figure:
    """Compara dois jogadores em percentis da posição com um ponto por jogador e métrica.

    O traço entre os pontos mostra a diferença. As métricas vão da mais pesada (no topo)
    à menos pesada, e o peso aparece no rótulo.
    """
    plotted = _plotted(profile)
    weights = plotted[plotted["stint"] == candidate].sort_values("weight", ascending=True)
    order = weights["label"].tolist()
    ticktext = [
        f"{label} <span style='font-size:{SMALL_FONT_SIZE}px;color:{theme.secondary_ink}'>peso {_decimal(weight)}</span>"
        for label, weight in zip(weights["label"], weights["weight"])
    ]
    first = plotted[plotted["stint"] == candidate].set_index("label").reindex(order)
    second = plotted[plotted["stint"] == incumbent].set_index("label").reindex(order)

    figure = go.Figure()
    figure.add_scatter(
        x=[value for low, high in zip(first["percentile"], second["percentile"]) for value in (low, high, None)],
        y=[value for label in order for value in (label, label, None)],
        mode="lines",
        line={"color": theme.axis, "width": 3},
        hoverinfo="skip",
        showlegend=False,
    )
    for player, rows, (color, symbol) in zip(
        (candidate, incumbent), (first, second), _pair_styles(candidate_role, incumbent_role, theme)
    ):
        figure.add_scatter(
            x=rows["percentile"],
            y=order,
            mode="markers",
            name=player,
            marker={"color": color, "symbol": symbol, "size": 15, "line": {"width": 2, "color": theme.surface}},
            customdata=rows[["per_90"]],
            hovertemplate=f"{player}<br>%{{y}}: percentil %{{x:.0f}}<br>Valor por 90 min (ou taxa): %{{customdata[0]:.2f}}<extra></extra>",
        )
    figure.add_vline(x=MEDIAN_PERCENTILE, line={"color": theme.median, "width": 1})
    figure.add_annotation(
        x=MEDIAN_PERCENTILE,
        y=1,
        yref="paper",
        yanchor="bottom",
        showarrow=False,
        text="Mediana da posição",
        font={"size": BASE_FONT_SIZE, "color": theme.secondary_ink},
    )
    figure.update_xaxes(title="Percentil na posição (100 = melhor)", range=[-3, 103], tickvals=[0, 25, 50, 75, 100])
    figure.update_yaxes(tickmode="array", tickvals=order, ticktext=ticktext, showgrid=True)
    wins = _metric_wins(plotted, candidate, incumbent)
    subtitle = "Por 90 minutos, da métrica mais pesada à menos pesada. 100 é o melhor, mesmo em métricas negativas."
    note = _rare_note(profile, [candidate, incumbent])
    return _apply_layout(
        figure,
        f"{candidate} supera {incumbent} em {wins} de {len(order)} métricas",
        f"{subtitle}<br>{note}" if note else subtitle,
        height=max(DOT_MIN_HEIGHT, DOT_ROW_PX * len(order) + DOT_EXTRA_PX),
        theme=theme,
    )


def _closed(values: list) -> list:
    """Repete o primeiro ponto para fechar o polígono do radar."""
    return [*values, values[0]]


def radar_chart(
    profile: pd.DataFrame, player: str, position: str, role: RadarRole, theme: ChartTheme = ARTICLE_THEME
) -> go.Figure:
    """Mostra o perfil de um jogador em percentis da posição, sobre a mediana tracejada.

    Só um jogador e sem preenchimento: a área do polígono depende da ordem dos eixos e não
    tem significado. Para comparar dois jogadores, use `comparison_chart`.
    """
    ordered = _plotted(profile)
    ordered = ordered[ordered["stint"] == player].sort_values("weight", ascending=False)
    percentiles = ordered["percentile"].astype(int).tolist()
    axis_labels = [
        f"{'<br>'.join(textwrap.wrap(label, RADAR_LABEL_WIDTH, break_long_words=False))}<br><b>{value}</b>"
        for label, value in zip(ordered["label"], percentiles)
    ]
    color, symbol = _role_style(role, theme)

    figure = go.Figure()
    figure.add_scatterpolar(
        r=_closed([MEDIAN_PERCENTILE] * len(axis_labels)),
        theta=_closed(axis_labels),
        mode="lines",
        name="Mediana da posição",
        line={"color": theme.median, "width": 2, "dash": "dash"},
        hoverinfo="skip",
    )
    figure.add_scatterpolar(
        r=_closed(percentiles),
        theta=_closed(axis_labels),
        mode="lines+markers",
        name=player,
        line={"color": color, "width": 3},
        marker={"color": color, "symbol": symbol, "size": 11, "line": {"width": 2, "color": theme.surface}},
        customdata=_closed([[player, label, value] for label, value in zip(ordered["label"], ordered["per_90"])]),
        hovertemplate="%{customdata[0]}<br>%{customdata[1]}: percentil %{r:.0f}<br>Valor por 90 min (ou taxa): %{customdata[2]:.2f}<extra></extra>",
    )
    figure.update_layout(
        polar={
            "domain": {"x": RADAR_DOMAIN_X, "y": RADAR_DOMAIN_Y},
            "bgcolor": theme.surface,
            # Os anéis marcam 25, 50, 75 e 100; o valor exato está em negrito em cada eixo.
            "radialaxis": {"range": [0, 100], "tickvals": RADAR_RINGS, "showticklabels": False, "gridcolor": theme.grid, "linecolor": theme.axis},
            "angularaxis": {"direction": "clockwise", "rotation": 90, "gridcolor": theme.grid, "linecolor": theme.axis},
        }
    )
    # Só a primeira letra muda, para preservar siglas como xG e PSxG.
    strongest = [
        label[0].lower() + label[1:] for label in rank_player_metrics(profile, player, position)["label"].head(2)
    ]
    subtitle = (
        f"Percentis entre os jogadores da posição na mesma liga-temporada, com {MIN_MINUTES} minutos ou mais."
        "<br>Anéis a cada 25; 100 é o melhor."
    )
    note = _rare_note(profile, [player])
    _apply_layout(
        figure,
        f"{player}: mais forte em {strongest[0]} e {strongest[1]}",
        f"{subtitle}<br>{note}" if note else subtitle,
        height=RADAR_HEIGHT,
        theme=theme,
    )
    return figure.update_layout(margin={"b": RADAR_MARGIN_BOTTOM}, legend={"y": RADAR_LEGEND_Y})


def _metric_wins(profile: pd.DataFrame, candidate: str, incumbent: str) -> int:
    pivot = profile.pivot(index="metric", columns="stint", values="percentile")
    return int((pivot[candidate] > pivot[incumbent]).sum())
