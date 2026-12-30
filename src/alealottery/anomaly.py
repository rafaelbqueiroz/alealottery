"""Testes pré-registrados das anomalias encontradas em 30/12/2026.

Os concursos do período congelado geraram a hipótese, então não servem de prova. Se houver
vício real e estável, as mesmas dezenas continuarão favorecidas nos concursos futuros.

Regra: uma única leitura ao fim do período futuro, unilateral, alfa de 5%. Não alterar.
"""

import math
from dataclasses import dataclass

from .data import Draw, matrix
from .games import Game


@dataclass(frozen=True)
class Hypothesis:
    frozen: range
    future: range


HYPOTHESES = {
    # Corte em 1550 escolhido depois de ver os dados.
    "megasena": Hypothesis(range(1550, 3100), range(3100, 3500)),
    # Histórico inteiro, vindo da varredura mundial.
    "lotofacil": Hypothesis(range(1, 3867), range(3867, 5367)),
}


def hypothesis(game: Game) -> Hypothesis:
    if game.key not in HYPOTHESES:
        raise ValueError(f"não há hipótese congelada para {game.name}")
    return HYPOTHESES[game.key]


def _unit(game: Game) -> float:
    n, k = game.pool, game.drawn
    return k * (n - k) / (n * (n - 1))


def test(game: Game, draws: list[Draw]) -> tuple[int, float, float]:
    """Devolve (concursos futuros já vistos, z, p unilateral)."""
    h = hypothesis(game)
    past = matrix(game, [d for d in draws if d.contest in h.frozen])
    new = matrix(game, [d for d in draws if d.contest in h.future])
    if len(past) != len(h.frozen):
        raise ValueError(f"histórico incompleto entre {h.frozen.start} e {h.frozen.stop - 1}")
    if not len(new):
        return 0, 0.0, 0.5
    w = past.mean(0) - game.drawn / game.pool
    variance = _unit(game) * float((w**2).sum())
    z = float((new @ w).sum()) / math.sqrt(len(new) * variance)
    return len(new), z, math.erfc(z / math.sqrt(2)) / 2


def power(game: Game, chi2_ratio: float) -> float:
    """Chance de o teste acusar, se o excesso observado (qui-quadrado / graus) for todo real."""
    h = hypothesis(game)
    noise = _unit(game) / len(h.frozen)  # variância amostral por dezena
    signal = noise * max(chi2_ratio - 1, 0)
    z = math.sqrt(len(h.future) * game.pool) * signal
    z /= math.sqrt(_unit(game) * (signal + noise))
    return math.erfc((1.645 - z) / math.sqrt(2)) / 2
