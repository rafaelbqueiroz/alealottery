"""Backtest passo a passo: cada concurso é previsto só com os anteriores."""

from dataclasses import dataclass

import numpy as np

from .data import Draw, matrix
from .games import Game
from .odds import mean_hits, p_hits, var_hits, z_pvalue
from .strategies import STRATEGIES, pick

# A arrecadação só existe a partir do concurso 1077, e a estratégia impopular depende dela.
WARMUP = 1300


@dataclass(frozen=True)
class Result:
    strategy: str
    hits: np.ndarray  # acertos em cada concurso
    z: float
    p_value: float
    p_adjusted: float  # Holm: corrige por termos testado várias estratégias


def run(
    game: Game, draws: list[Draw], names=tuple(STRATEGIES), warmup: int = WARMUP
) -> list[Result]:
    if len(draws) <= warmup:
        raise ValueError(f"são necessários mais de {warmup} concursos")
    m = matrix(game, draws)
    rows = []
    for name in names:
        hits = np.array(
            [
                len(
                    set(pick(game, name, draws[:t], m[:t], draws[t].contest))
                    & set(draws[t].numbers)
                )
                for t in range(warmup, len(draws))
            ]
        )
        z = (hits.mean() - mean_hits(game)) / np.sqrt(var_hits(game) / len(hits))
        rows.append((name, hits, float(z), z_pvalue(float(z))))
    adjusted = holm([r[3] for r in rows])
    return [Result(*r, p) for r, p in zip(rows, adjusted)]


def holm(p_values: list[float]) -> list[float]:
    out = [0.0] * len(p_values)
    worst = 0.0
    for rank, i in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        worst = max(worst, min(1.0, (len(p_values) - rank) * p_values[i]))
        out[i] = worst
    return out


def best_of_random(game: Game, draws: int, players: int = 1000, seed: int = 0) -> np.ndarray:
    """Média de acertos de `players` apostadores puramente aleatórios, do melhor ao pior.

    Mostra o quanto o "melhor sistema" entre muitos se destaca sem mérito nenhum.
    """
    rng = np.random.default_rng(seed)
    totals = rng.hypergeometric(game.pick, game.pool - game.pick, game.drawn, (players, draws))
    return np.sort(totals.mean(1))[::-1]


def expected_tier(game: Game, hits: int, draws: int) -> float:
    return p_hits(game, hits) * draws
