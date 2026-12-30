"""Quanto vale, em média, uma aposta quando o prêmio é dividido."""

import math

from .games import Game
from .odds import p_hits


def share(rivals: float) -> float:
    """Fração média do prêmio que sobra, com `rivals` outros ganhadores esperados (Poisson)."""
    return 1.0 if rivals == 0 else -math.expm1(-rivals) / rivals


def top_prize_value(game: Game, pot: float, revenue: float, crowd: float = 1.0) -> float:
    """Valor esperado (R$) do prêmio principal para uma aposta simples.

    `crowd` é a popularidade da combinação: 1 = média, 0,5 = metade dos apostadores da média.
    """
    p = p_hits(game, game.tiers[0])
    return p * pot * share(revenue / game.price * p * crowd)
