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

import math
import re
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from src.scope import LEAGUES

TRANSFERMARKT_SUBDIR = Path("Transfermarkt")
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
    todas, um arquivo a mais só aumenta a chance de encontrar o jogador.
    """
    frames = []
    for league in leagues:
        for path in sorted((data_dir / TRANSFERMARKT_SUBDIR / league).glob("*/jogadores.csv")):
            raw = pd.read_csv(path).drop(columns="Unnamed: 0", errors="ignore")
            frames.append(raw.assign(league=league, season=path.parent.name, source_format=file_format(raw)))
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
