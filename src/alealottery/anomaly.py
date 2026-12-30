"""Teste pré-registrado da anomalia encontrada em 30/12/2026 na Mega-Sena.

As dezenas dos concursos 1550 a 3099 fogem da uniformidade. O corte foi escolhido depois de
ver os dados, então esses concursos não servem de prova. A hipótese fica congelada: se houver
vício real, as mesmas dezenas continuarão favorecidas nos concursos 3100 a 3499.

Regra: uma única leitura ao fim dos 400 concursos, unilateral, alfa de 5%. Não alterar.
"""

import math

import numpy as np

from .data import Draw, matrix
from .games import MEGASENA as GAME

FROZEN = range(1550, 3100)
FUTURE = range(3100, 3500)


def test(draws: list[Draw]) -> tuple[int, float, float]:
    """Devolve (concursos futuros já vistos, z, p unilateral)."""
    past = matrix(GAME, [d for d in draws if d.contest in FROZEN])
    new = matrix(GAME, [d for d in draws if d.contest in FUTURE])
    if len(past) != len(FROZEN):
        raise ValueError("histórico incompleto entre os concursos 1550 e 3099")
    if not len(new):
        return 0, 0.0, 0.5
    w = past.mean(0) - GAME.drawn / GAME.pool
    n, k = GAME.pool, GAME.drawn
    variance = k * (n - k) / (n * (n - 1)) * float((w**2).sum())
    z = float((new @ w).sum()) / math.sqrt(len(new) * variance)
    return len(new), z, math.erfc(z / math.sqrt(2)) / 2


def power(future: int, chi2_ratio: float) -> float:
    """Chance de o teste acusar, se o excesso observado (qui-quadrado / graus) for todo real."""
    n, k = GAME.pool, GAME.drawn
    noise = k * (n - k) / (n * (n - 1)) / len(FROZEN)  # variância amostral por dezena
    signal = noise * max(chi2_ratio - 1, 0)
    unit = k * (n - k) / (n * (n - 1))
    z = math.sqrt(future * n) * signal / math.sqrt(unit * (signal + noise))
    return float(np.clip(math.erfc((1.645 - z) / math.sqrt(2)) / 2, 0, 1))
