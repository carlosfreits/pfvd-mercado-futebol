"""Leitura do Transfermarkt e ligação com o FBref.

O Transfermarkt é uma foto única do mercado, tirada entre maio e outubro de 2025: um
jogador tem o mesmo valor e o mesmo clube atual em todos os arquivos, inclusive nos
de temporadas antigas. Por isso a base vira uma tabela com uma linha por jogador, e o
valor só é tratado como contemporâneo do desempenho em `CURRENT_SEASON`.

Os arquivos vêm em dois formatos, reconhecidos pela presença da data de nascimento:

- inglês (`en`): `DOB` preenchido e valores como `€35.00m` e `€500k`;
- português (`pt`): sem `DOB`, só a idade, e valores como `€7.00` (milhões) e `€200` (milhares).
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Iterable
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz
from unidecode import unidecode

from src.scope import LEAGUES

logger = logging.getLogger(__name__)

TRANSFERMARKT_SUBDIR = Path("Transfermarkt")
RAW_COLUMNS = ["Name", "ID", "Value", "Value last updated", "DOB", "Age", "Height (m)", "Nationality", "Position", "Team"]
FORMAT_EN = "en"
FORMAT_PT = "pt"
EN_VALUE = re.compile(r"^€(\d+(?:\.\d+)?)([mk])$")
# No formato português, valor com casas decimais está em milhões e inteiro, em milhares.
# Nos dados, os inteiros vão de 10 a 950 e os decimais, de 1,00 a 200,00, sem sobreposição.
PT_MILLIONS = re.compile(r"^€(\d+\.\d+)$")
PT_THOUSANDS = re.compile(r"^€(\d+)$")
UNIT_TO_MILLIONS = {"m": 1.0, "k": 0.001}
NAME_NOT_FOUND = "Nome não encontrado"
POSITION_NOT_FOUND = "Posição não encontrada"
DATE_FORMAT = "%b %d, %Y"
# Ano em que a idade do formato português foi registrada (coleta de 2025).
AGE_REFERENCE_YEAR = 2025
NAME_SIMILARITY_CUTOFF = 90.0
SUBSET_SCORE = NAME_SIMILARITY_CUTOFF
# Alta: nome idêntico e ano de nascimento exato. Média: as demais ligações aceitas.
CONFIDENCE_HIGH = "alta"
CONFIDENCE_MEDIUM = "média"
# Colunas do Transfermarkt levadas para as passagens do FBref.
MARKET_COLUMNS = ["tm_id", "tm_name", "value_eur_m", "value_updated", "tm_club", "tm_position"]


def parse_value(raw: object, source_format: str) -> float:
    """Converte o valor de mercado em milhões de euros; o que não seguir o padrão do formato vira NaN.

    No inglês, `€35.00m` vale 35 e `€500k`, 0,5; sem unidade, o valor é rejeitado. No
    português, `€7.00` vale 7 e `€200`, 0,2. A regra do português foi conferida em 1.396
    jogadores que aparecem nos dois formatos: 90% têm valor idêntico e 99% ficam a menos
    de 2 vezes de diferença.
    """
    text = str(raw).strip()
    if source_format == FORMAT_EN:
        match = EN_VALUE.match(text)
        return float(match.group(1)) * UNIT_TO_MILLIONS[match.group(2)] if match else math.nan
    if match := PT_MILLIONS.match(text):
        return float(match.group(1))
    if match := PT_THOUSANDS.match(text):
        return float(match.group(1)) * UNIT_TO_MILLIONS["k"]
    return math.nan


def file_format(raw: pd.DataFrame) -> str:
    """Reconhece o formato do arquivo: só o inglês traz a data de nascimento."""
    return FORMAT_EN if raw["DOB"].notna().any() else FORMAT_PT


def read_transfermarkt(data_dir: Path, leagues: Iterable[str] = LEAGUES) -> pd.DataFrame:
    """Lê todos os arquivos das ligas, marcando liga, temporada e formato de cada linha.

    Entram todas as temporadas da pasta, inclusive 2019-20: como o valor é o mesmo em
    todas, um arquivo a mais só aumenta a chance de encontrar o jogador. Sem nenhum
    arquivo, devolve uma tabela vazia: o Transfermarkt é complementar, e o projeto
    funciona sem ele, com todos os jogadores "sem valor".
    """
    frames = []
    for league in leagues:
        for path in sorted((data_dir / TRANSFERMARKT_SUBDIR / league).glob("*/jogadores.csv")):
            raw = pd.read_csv(path).drop(columns="Unnamed: 0", errors="ignore")
            frames.append(raw.assign(league=league, season=path.parent.name, source_format=file_format(raw)))
    if not frames:
        logger.warning("Nenhum arquivo do Transfermarkt em %s: os jogadores ficam sem valor.", data_dir)
        return pd.DataFrame(columns=[*RAW_COLUMNS, "league", "season", "source_format"])
    return pd.concat(frames, ignore_index=True)


def player_table(raw: pd.DataFrame) -> pd.DataFrame:
    """Reduz as leituras a uma linha por jogador (`ID`), com o valor em milhões de euros.

    Cerca de metade das linhas repete o mesmo `ID`, uma delas com "Posição não
    encontrada". Fica a linha mais informativa: formato inglês (tem data de nascimento e
    data do valor), posição conhecida, valor preenchido e valor mais recente. A coluna
    `leagues` guarda todas as ligas em que o jogador aparece, para a junção com o FBref.
    """
    named = raw[raw["Name"].notna() & (raw["Name"] != NAME_NOT_FOUND)]
    rows = named.assign(
        Position=named["Position"].mask(named["Position"] == POSITION_NOT_FOUND),
        value_eur_m=[parse_value(value, fmt) for value, fmt in zip(named["Value"], named["source_format"], strict=True)],
        value_updated=pd.to_datetime(named["Value last updated"], format=DATE_FORMAT, errors="coerce"),
        is_en=named["source_format"] == FORMAT_EN,
    )
    leagues = rows.groupby("ID")["league"].agg(lambda values: ";".join(sorted(set(values))))
    best = rows.assign(
        has_position=rows["Position"].notna(), has_value=rows["value_eur_m"].notna()
    ).sort_values(["is_en", "has_position", "has_value", "value_updated"], ascending=False, na_position="last")
    table = best.drop_duplicates("ID").set_index("ID").assign(leagues=leagues)
    return table.drop(columns=["is_en", "has_position", "has_value", "league", "season"]).reset_index()


def tm_players(raw: pd.DataFrame) -> pd.DataFrame:
    """Tabela final do Transfermarkt, com nomes de coluna do projeto e o ano de nascimento.

    No formato inglês o ano vem da data de nascimento (`birth_year_exact`). No português,
    só há a idade na data da coleta, então o ano é aproximado por `AGE_REFERENCE_YEAR - idade`
    e pode errar em um ano.
    """
    table = player_table(raw)
    exact_year = pd.to_datetime(table["DOB"], format=DATE_FORMAT, errors="coerce").dt.year
    return pd.DataFrame(
        {
            "tm_id": table["ID"],
            "tm_name": table["Name"],
            "birth_year": exact_year.fillna(AGE_REFERENCE_YEAR - table["Age"]),
            "birth_year_exact": exact_year.notna(),
            "value_eur_m": table["value_eur_m"],
            "value_updated": table["value_updated"].dt.date,
            "tm_club": table["Team"],
            "tm_position": table["Position"],
            "height_m": table["Height (m)"],
            "nationality": table["Nationality"],
            "leagues": table["leagues"],
            "source_format": table["source_format"],
        }
    )


def normalize_name(name: object) -> str:
    """Remove acentos e pontuação para comparar nomes entre as fontes."""
    return " ".join(re.sub(r"[^a-z ]", " ", unidecode(str(name)).lower()).split())


def name_score(fbref_name: str, tm_name: str, exact_year: bool) -> float:
    """Semelhança entre dois nomes já normalizados, de 0 a 100, sem depender da ordem das palavras.

    - Nomes de uma palavra só exigem igualdade exata, porque são os que mais se repetem.
    - Os demais usam `token_sort_ratio`, que compara os nomes inteiros. O `token_set_ratio`
      da versão anterior dava 100 quando um nome estava contido no outro ("marcelo hermes" ×
      "marcelo").
    - Um nome de duas ou mais palavras contido no outro ("jose gaya" × "jose luis gaya")
      só é aceito com ano de nascimento exato, e recebe `SUBSET_SCORE`, que leva à confiança média.
    """
    fbref_words, tm_words = fbref_name.split(), tm_name.split()
    if len(fbref_words) == 1 or len(tm_words) == 1:
        return 100.0 if fbref_name == tm_name else 0.0
    score = float(fuzz.token_sort_ratio(fbref_name, tm_name))
    shorter, longer = sorted((set(fbref_words), set(tm_words)), key=len)
    if score < NAME_SIMILARITY_CUTOFF and exact_year and shorter < longer:
        return SUBSET_SCORE
    return score


def _candidates(players: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Todos os pares FBref × Transfermarkt que passam nas regras, com a semelhança do nome."""
    fbref = players.groupby("player_id").agg(
        names=("Player", lambda names: sorted({normalize_name(name) for name in names})),
        born=("Born", "first"),
        leagues=("league", lambda leagues: set(leagues)),
    )
    market = market.assign(key=market["tm_name"].map(normalize_name), league_set=market["leagues"].str.split(";").map(set))
    by_year = {int(year): rows for year, rows in market.dropna(subset=["birth_year"]).groupby("birth_year")}
    rows = []
    for player_id, names, born, leagues in fbref.itertuples(name=None):
        if pd.isna(born):
            continue
        pool = [by_year[year] for year in range(int(born) - 1, int(born) + 2) if year in by_year]
        for candidate in pd.concat(pool).itertuples() if pool else []:
            exact = bool(candidate.birth_year_exact)
            if exact and candidate.birth_year != born:
                continue
            single_word = min(len(name.split()) for name in names) == 1 or len(candidate.key.split()) == 1
            if single_word and not exact:
                continue
            if not leagues & candidate.league_set:
                continue
            score = max(name_score(name, candidate.key, exact) for name in names)
            if score >= NAME_SIMILARITY_CUTOFF:
                rows.append((player_id, candidate.tm_id, score, exact))
    return pd.DataFrame(rows, columns=["player_id", "tm_id", "name_score", "birth_year_exact"])


def _unique_best(candidates: pd.DataFrame, key: str) -> pd.DataFrame:
    """Fica, para cada `key`, só com o melhor par; empate no melhor valor descarta a chave inteira."""
    best = candidates[candidates["name_score"] == candidates.groupby(key)["name_score"].transform("max")]
    return best[~best.duplicated(key, keep=False)]


def link_players(players: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Liga cada jogador do FBref (`player_id`) a no máximo um do Transfermarkt (`tm_id`), e vice-versa.

    `players` deve ter todas as linhas do FBref, inclusive as com menos de 720 minutos:
    elas também mostram em que ligas o jogador passou.

    Regras: aparecer na mesma liga nas duas fontes; ano de nascimento igual quando o
    Transfermarkt tem a data, ou com até um ano de diferença quando só tem a idade; nome
    com semelhança de pelo menos `NAME_SIMILARITY_CUTOFF`; e, para nomes de uma palavra
    só, nome idêntico e ano exato. Quando há empate no melhor candidato, o jogador fica
    sem ligação: na dúvida, o cartão mostra "sem dado" em vez de um valor de outra pessoa.
    """
    candidates = _candidates(players, market)
    links = _unique_best(_unique_best(candidates, "player_id"), "tm_id")
    exact_match = (links["name_score"] == 100) & links["birth_year_exact"]
    return links.assign(confidence=exact_match.map({True: CONFIDENCE_HIGH, False: CONFIDENCE_MEDIUM})).reset_index(drop=True)


def with_market_values(players: pd.DataFrame, market: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta às passagens o valor e o clube atual do Transfermarkt, quando há ligação.

    O valor é o mesmo em todas as temporadas do jogador, porque é uma foto de 2025. Quem
    não tem ligação fica com `value_eur_m` vazio, e a interface mostra "sem dado".
    """
    linked = links[["player_id", "tm_id", "confidence"]].merge(market[MARKET_COLUMNS], on="tm_id", how="left")
    linked = linked.rename(columns={"confidence": "tm_confidence"})
    return players.merge(linked, on="player_id", how="left", validate="many_to_one")


def market_coverage(players: pd.DataFrame, market: pd.DataFrame, links: pd.DataFrame) -> dict[str, object]:
    """Quanto do FBref avaliado (720 minutos ou mais) tem ligação e valor conhecido no Transfermarkt.

    A cobertura é por passagem, em cada liga-temporada. Em temporadas antigas o valor
    é o de 2025, então a cobertura ali mostra só se o jogador foi encontrado.
    """
    stints = players.drop_duplicates(["league", "season", "player_id", "Squad"])
    valued = links.merge(market[["tm_id", "value_eur_m"]], on="tm_id").dropna(subset=["value_eur_m"])["player_id"]
    stints = stints.assign(linked=stints["player_id"].isin(links["player_id"]), valued=stints["player_id"].isin(valued))
    by_scope = stints.groupby(["league", "season"])[["linked", "valued"]].mean().round(3)
    return {
        "tm_players": int(len(market)),
        "links": int(len(links)),
        "links_by_confidence": {str(level): int(count) for level, count in links["confidence"].value_counts().items()},
        "rated_stints_linked": round(float(stints["linked"].mean()), 3),
        "rated_stints_with_value": round(float(stints["valued"].mean()), 3),
        "by_scope": {f"{league}/{season}": row._asdict() for (league, season), row in zip(by_scope.index, by_scope.itertuples(index=False))},
    }
