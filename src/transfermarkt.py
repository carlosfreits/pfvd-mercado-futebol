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

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from src.scope import LEAGUES

TRANSFERMARKT_SUBDIR = Path("Transfermarkt")
FORMAT_EN = "en"
FORMAT_PT = "pt"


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
