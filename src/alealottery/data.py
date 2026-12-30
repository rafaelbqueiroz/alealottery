"""Histórico de concursos: download, leitura das duas APIs conhecidas e CSV local."""

import csv
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np

from .games import Game

CAIXA = "https://servicebus2.caixa.gov.br/portaldeloterias/api"
MIRROR = "https://loteriascaixa-api.herokuapp.com/api"


@dataclass(frozen=True)
class Draw:
    contest: int
    day: date
    numbers: tuple[int, ...]
    revenue: float = 0.0  # arrecadação do concurso
    rollover: float = 0.0  # acumulado para o concurso seguinte
    winners: dict[int, int] = field(default_factory=dict)  # acertos -> ganhadores
    prizes: dict[int, float] = field(default_factory=dict)  # acertos -> prêmio por ganhador


def validate(game: Game, draw: Draw) -> Draw:
    if len(set(draw.numbers)) != game.drawn or not set(draw.numbers) <= set(game.numbers):
        raise ValueError(f"concurso {draw.contest}: dezenas inválidas {draw.numbers}")
    return draw


def _day(text: str) -> date:
    d, m, y = text.split("/")
    return date(int(y), int(m), int(d))


def parse(game: Game, raw: dict) -> Draw:
    """Aceita o JSON da Caixa e o do espelho comunitário."""
    caixa = "listaDezenas" in raw
    tiers = raw["listaRateioPremio" if caixa else "premiacoes"] or []
    # Nas duas APIs a faixa 1 é a de maior prêmio, na mesma ordem de game.tiers.
    by_tier = {game.tiers[t["faixa"] - 1]: t for t in tiers if 1 <= t["faixa"] <= len(game.tiers)}
    return validate(
        game,
        Draw(
            contest=int(raw["numero" if caixa else "concurso"]),
            day=_day(raw["dataApuracao" if caixa else "data"]),
            numbers=tuple(sorted(int(n) for n in raw["listaDezenas" if caixa else "dezenas"])),
            revenue=float(raw.get("valorArrecadado") or 0),
            rollover=float(raw.get("valorAcumuladoProximoConcurso") or 0),
            winners={
                k: int(t["numeroDeGanhadores" if caixa else "ganhadores"])
                for k, t in by_tier.items()
            },
            prizes={k: float(t["valorPremio"] or 0) for k, t in by_tier.items()},
        ),
    )


def _get(url: str) -> object:
    headers = {"User-Agent": "lottery-data-client/1.0", "Accept": "application/json"}
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == 3:
                raise  # recusa explícita: insistir não ajuda
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(2**attempt)


def merge(old: list[Draw], new: list[Draw]) -> list[Draw]:
    """Junta históricos. Dezenas de um concurso já conhecido nunca podem mudar."""
    known = {d.contest: d for d in old}
    for d in new:
        if d.contest in known and known[d.contest].numbers != d.numbers:
            raise ValueError(f"fontes divergem no concurso {d.contest}: confira na Caixa")
        known[d.contest] = d
    if missing := set(range(1, max(known) + 1)) - set(known):
        raise ValueError(f"faltam concursos no histórico: {sorted(missing)[:10]}")
    return [known[c] for c in sorted(known)]


def update(game: Game, draws: list[Draw]) -> tuple[list[Draw], bool]:
    """Baixa o histórico do espelho e confere o último concurso com a Caixa.

    A Caixa recusa acessos de alguns servidores. Nesse caso devolve False no segundo item.
    """
    draws = merge(draws, [parse(game, r) for r in _get(f"{MIRROR}/{game.key}")])
    try:
        latest = parse(game, _get(f"{CAIXA}/{game.key}"))
        missing = range(draws[-1].contest + 1, latest.contest)
        new = [parse(game, _get(f"{CAIXA}/{game.key}/{c}")) for c in missing]
    except (urllib.error.URLError, TimeoutError):
        return draws, False
    return merge(draws, [*new, latest]), True


def audit(game: Game, draws: list[Draw], since: int, pause: float = 0.3) -> list[int]:
    """Compara as dezenas locais com a Caixa, concurso a concurso. Devolve os divergentes."""
    wrong = []
    for d in draws:
        if d.contest >= since:
            if parse(game, _get(f"{CAIXA}/{game.key}/{d.contest}")).numbers != d.numbers:
                wrong.append(d.contest)
            time.sleep(pause)
    return wrong


def save(game: Game, draws: list[Draw], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(
            [
                "concurso",
                "data",
                *(f"d{i + 1}" for i in range(game.drawn)),
                "arrecadado",
                "acumulado",
            ]
            + [f"{c}_{k}" for k in game.tiers for c in ("ganhadores", "premio")]
        )
        for d in draws:
            row = [
                d.contest,
                d.day.isoformat(),
                *d.numbers,
                f"{d.revenue:.2f}",
                f"{d.rollover:.2f}",
            ]
            for k in game.tiers:
                row += [d.winners.get(k, 0), f"{d.prizes.get(k, 0):.2f}"]
            out.writerow(row)


def load(game: Game, path: Path) -> list[Draw]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return [
            validate(
                game,
                Draw(
                    contest=int(r["concurso"]),
                    day=date.fromisoformat(r["data"]),
                    numbers=tuple(int(r[f"d{i + 1}"]) for i in range(game.drawn)),
                    revenue=float(r["arrecadado"]),
                    rollover=float(r["acumulado"]),
                    winners={k: int(r[f"ganhadores_{k}"]) for k in game.tiers},
                    prizes={k: float(r[f"premio_{k}"]) for k in game.tiers},
                ),
            )
            for r in csv.DictReader(f)
        ]


def is_virada(draw: Draw) -> bool:
    """Mega da Virada: 31/12 de 2009 a 2024; desde a edição de 2025, sorteada em 01/01."""
    day = (draw.day.month, draw.day.day)
    return (
        day == (12, 31) if 2009 <= draw.day.year <= 2024 else day == (1, 1) and draw.day.year > 2025
    )


def matrix(game: Game, draws: list[Draw]) -> np.ndarray:
    """Matriz concursos x números, com 1 onde o número saiu."""
    m = np.zeros((len(draws), game.pool), dtype=np.int8)
    for i, d in enumerate(draws):
        m[i, [n - game.first for n in d.numbers]] = 1
    return m
