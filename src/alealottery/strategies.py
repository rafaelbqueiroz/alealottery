"""Estratégias de escolha. Cada uma só recebe concursos anteriores ao que vai prever."""

import hashlib
from collections.abc import Callable

import numpy as np

from . import popularity
from .data import Draw, matrix
from .games import Game

# (jogo, concursos passados, matriz desses concursos, gerador) -> pontuação por número
Scorer = Callable[[Game, list[Draw], np.ndarray, np.random.Generator], np.ndarray]


def rng_for(game: Game, contest: int, strategy: str, ticket: int = 0) -> np.random.Generator:
    """Semente pública: qualquer pessoa consegue refazer a aposta e conferir."""
    digest = hashlib.sha256(f"{game.key}:{contest}:{strategy}:{ticket}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def gaps(m: np.ndarray) -> np.ndarray:
    """Concursos desde a última aparição de cada número."""
    seen = m.any(0)
    return np.where(seen, m[::-1].argmax(0), len(m))


def uniform(game, past, m, rng):
    return np.zeros(game.pool)


def hot(game, past, m, rng):
    return m[-100:].sum(0).astype(float)


def cold(game, past, m, rng):
    return -hot(game, past, m, rng)


def overdue(game, past, m, rng):
    return gaps(m).astype(float)


def _features(m: np.ndarray, t: int) -> np.ndarray:
    past = m[:t]
    return np.column_stack(
        [past[-w:].mean(0) for w in (5, 20, 100, 400)] + [past.mean(0), np.log1p(gaps(past))]
    )


def _ml_model(m: np.ndarray, start: int = 100, step: int = 3):
    """Regressão linear com ridge: P(número sair) a partir de frequências e atraso."""
    times = range(start, len(m), step)
    x = np.vstack([_features(m, t) for t in times])
    y = np.concatenate([m[t] for t in times]).astype(float)
    mu, sd = x.mean(0), x.std(0) + 1e-9
    z = (x - mu) / sd
    w = np.linalg.solve(z.T @ z + 10 * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return mu, sd, w


def _periodic(fit_fn, every: int = 100):
    """Reajusta o modelo a cada `every` concursos, sempre com dados já conhecidos."""
    cache = {}

    def get(game, past, m):
        cut = len(past) - len(past) % every
        # A chave inclui o conteúdo, para nunca reaproveitar modelo entre históricos diferentes.
        key = (game.key, cut, m[:cut].tobytes())
        if key not in cache:
            cache.clear()
            cache[key] = fit_fn(game, past[:cut], m[:cut])
        return cache[key]

    return get


_ml = _periodic(lambda game, past, m: _ml_model(m))
_pop = _periodic(lambda game, past, m: popularity.fit(game, past, game.tiers[-1]))


def machine_learning(game, past, m, rng):
    mu, sd, w = _ml(game, past, m)
    return ((_features(m, len(m)) - mu) / sd) @ w


def unpopular(game, past, m, rng):
    """Não tenta acertar mais: tenta dividir menos. O ruído evita apostar sempre igual."""
    weights = _pop(game, past, m).weights
    return -weights + rng.normal(0, weights.std(), game.pool)


STRATEGIES: dict[str, Scorer] = {
    "aleatoria": uniform,  # controle
    "quentes": hot,
    "frias": cold,
    "atrasadas": overdue,
    "ml": machine_learning,
    "impopulares": unpopular,
}


def pick(game: Game, name: str, past: list[Draw], m: np.ndarray, contest: int, ticket: int = 0):
    """Aposta da estratégia: as maiores pontuações, com empates decididos no acaso."""
    rng = rng_for(game, contest, name, ticket)
    scores = STRATEGIES[name](game, past, m, rng)
    order = np.lexsort((rng.random(game.pool), -scores))
    return tuple(sorted(int(i) + game.first for i in order[: game.pick]))


def pick_from(game: Game, name: str, past: list[Draw], contest: int, ticket: int = 0):
    return pick(game, name, past, matrix(game, past), contest, ticket)
