"""O sorteio é compatível com o acaso? Se for, prever as bolas é impossível por construção."""

import numpy as np

from .games import Game
from .odds import chi2_sf, z_pvalue


def uniformity(game: Game, m: np.ndarray) -> tuple[float, float]:
    """Qui-quadrado das frequências, com correção para sorteio sem reposição (Joe, 1993).

    Sem o fator (n-1)/(n-k) o teste comum erra, porque as bolas de um concurso não se repetem.
    """
    expected = len(m) * game.drawn / game.pool
    stat = float(((m.sum(0) - expected) ** 2 / expected).sum())
    stat *= (game.pool - 1) / (game.pool - game.drawn)
    return stat, chi2_sf(stat, game.pool - 1)


def serial_overlap(game: Game, m: np.ndarray, lag: int = 1) -> tuple[float, float]:
    """Memória: quantas dezenas se repetem entre concursos separados por `lag`."""
    overlap = (m[lag:] * m[:-lag]).sum(1)
    expected = game.drawn**2 / game.pool
    variance = expected * (1 - game.drawn / game.pool) * (game.pool - game.drawn) / (game.pool - 1)
    z = (overlap.mean() - expected) / np.sqrt(variance / len(overlap))
    return float(overlap.mean()), z_pvalue(float(z))
