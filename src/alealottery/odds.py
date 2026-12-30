"""Probabilidades exatas e poder estatístico. Nada aqui é estimado a partir de dados."""

import math
from math import comb

from .games import Game


def p_hits(game: Game, hits: int, marked: int | None = None) -> float:
    """P(acertar exatamente `hits`) marcando `marked` números (hipergeométrica)."""
    m = game.pick if marked is None else marked
    if hits < 0 or hits > min(m, game.drawn) or game.drawn - hits > game.pool - m:
        return 0.0
    return comb(m, hits) * comb(game.pool - m, game.drawn - hits) / comb(game.pool, game.drawn)


def mean_hits(game: Game) -> float:
    return game.pick * game.drawn / game.pool


def var_hits(game: Game) -> float:
    n, k, m = game.pool, game.drawn, game.pick
    return m * (k / n) * (1 - k / n) * (n - m) / (n - 1)


def min_detectable_lift(game: Game, draws: int) -> float:
    """Menor ganho relativo na média de acertos detectável com 80% de poder (alfa 5% bilateral)."""
    return (1.96 + 0.84) * math.sqrt(var_hits(game) / draws) / mean_hits(game)


def draws_until_likely_win(p: float, confidence: float = 0.5) -> float:
    """Concursos, com uma aposta cada, até a chance acumulada de ganhar chegar a `confidence`."""
    return math.log(1 - confidence) / math.log1p(-p)


def z_pvalue(z: float) -> float:
    """p-valor bilateral da normal."""
    return math.erfc(abs(z) / math.sqrt(2))


def chi2_sf(x: float, df: int) -> float:
    """P(qui-quadrado com `df` graus > x)."""
    if x <= 0:
        return 1.0
    a, x = df / 2, x / 2
    front = math.exp(-x + a * math.log(x) - math.lgamma(a))
    if x < a + 1:  # série
        term = total = 1 / a
        n = a
        while term > total * 1e-15:
            n += 1
            term *= x / n
            total += term
        return 1 - total * front
    b = x + 1 - a  # fração contínua (Lentz)
    c = 1e300
    d = h = 1 / b
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2
        d = 1 / (an * d + b)
        c = b + an / c
        h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return h * front
