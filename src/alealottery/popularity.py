"""Prever pessoas, não bolas.

O prêmio é rateado, então importa quantos apostaram nas mesmas dezenas. Isso deixa rastro
público: quando saem dezenas populares, há mais ganhadores do que a arrecadação explicaria.

Modelo: log(ganhadores / arrecadação) = nível do ano + soma dos pesos das dezenas sorteadas.
O nível do ano absorve preço da aposta e hábitos da época.
"""

from dataclasses import dataclass

import numpy as np

from .data import Draw, matrix
from .games import Game


def usable(draw: Draw, tier: int) -> bool:
    # A arrecadação falta até 2009 e há registros antigos com valor simbólico.
    return draw.revenue > 1e6 and draw.winners.get(tier, 0) > 0


def crowding(draws: list[Draw], tier: int) -> np.ndarray:
    """log(ganhadores / arrecadação), descontada a mediana do ano."""
    y = np.log([d.winners[tier] / d.revenue for d in draws])
    years = np.array([d.day.year for d in draws])
    for year in np.unique(years):
        y[years == year] -= np.median(y[years == year])
    return y


@dataclass(frozen=True)
class Popularity:
    weights: np.ndarray  # por número, centrados em zero; positivo = popular

    def score(self, m: np.ndarray) -> np.ndarray:
        return m @ self.weights


def fit(game: Game, draws: list[Draw], tier: int, ridge: float = 5.0) -> Popularity:
    train = [d for d in draws if usable(d, tier)]
    if len(train) < 2 * game.pool:
        raise ValueError("dados de ganhadores e arrecadação insuficientes para o modelo")
    x = matrix(game, train) - game.drawn / game.pool
    y = crowding(train, tier)
    w = np.linalg.solve(x.T @ x + ridge * np.eye(game.pool), x.T @ (y - y.mean()))
    return Popularity(w - w.mean())


def out_of_sample(game: Game, draws: list[Draw], tier: int, train_fraction: float = 0.7):
    """Ajusta no passado e mede no futuro. Devolve (correlação, concursos de teste, modelo)."""
    data = [d for d in draws if usable(d, tier)]
    cut = int(len(data) * train_fraction)
    model = fit(game, data[:cut], tier)
    test = data[cut:]
    r = np.corrcoef(model.score(matrix(game, test)), crowding(test, tier))[0, 1]
    return float(r), len(test), model
