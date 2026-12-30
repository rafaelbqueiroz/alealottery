"""Caça a vieses em muitas loterias, com regras fixadas antes de ver os resultados.

Quatro testes por série:
  uniformidade  alguma dezena sai demais no período todo?
  persistência  as favorecidas da 1ª metade seguem favorecidas na 2ª? (a 2ª é a prova)
  memória       um sorteio influencia o seguinte?
  temporário    houve um trecho viciado? (maior desvio entre janelas, calibrado por simulação)

O controle de falsas descobertas (Benjamini-Hochberg) considera todos os testes de todas as séries.
"""

import math
from dataclasses import dataclass

import numpy as np

from .odds import chi2_sf, z_pvalue

TESTS = ("uniformidade", "persistência", "memória", "temporário")
BLOCKS = 16
MIN_DRAWS = 200


@dataclass(frozen=True)
class Finding:
    series: str
    test: str
    draws: int
    p: float
    q: float = 1.0  # p corrigido para todos os testes da varredura


def standardized(counts: np.ndarray, draws, pool: int, drawn: int) -> np.ndarray:
    """Desvios por número. Sob o acaso, a soma dos quadrados é qui-quadrado com pool-1 graus."""
    share = drawn / pool
    draws = np.asarray(draws, dtype=float)[..., None]
    return (counts - draws * share) / np.sqrt(draws * share * (1 - share) * pool / (pool - 1))


def _windows(blocks: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    """Maior qui-quadrado padronizado entre janelas de 2 a 8 blocos. Aceita lote de simulações."""
    pool = blocks.shape[-1]
    weighted = blocks * np.sqrt(sizes)[:, None]
    total = np.concatenate([np.zeros_like(weighted[..., :1, :]), weighted.cumsum(-2)], axis=-2)
    ends = np.concatenate([[0], sizes.cumsum()])
    best = np.full(blocks.shape[:-2], -np.inf)
    for width in range(2, BLOCKS // 2 + 1):
        diff = total[..., width:, :] - total[..., :-width, :]
        chi2 = (diff**2).sum(-1) / (ends[width:] - ends[:-width])
        best = np.maximum(best, chi2.max(-1))
    return (best - (pool - 1)) / math.sqrt(2 * (pool - 1))


def _noise(rng, shape: tuple[int, ...]) -> np.ndarray:
    g = rng.standard_normal(shape)
    return g - g.mean(-1, keepdims=True)


def temporary(m: np.ndarray, drawn: int, sims: int = 20_000, seed: int = 0) -> float:
    parts = np.array_split(m, BLOCKS)
    sizes = np.array([len(p) for p in parts])
    pool = m.shape[1]
    observed = _windows(
        standardized(np.array([p.sum(0) for p in parts]), sizes, pool, drawn), sizes
    )
    rng = np.random.default_rng(seed)
    above = done = 0
    while done < sims:
        above += int((_windows(_noise(rng, (1000, BLOCKS, pool)), sizes) >= observed).sum())
        done += 1000
    return (above + 1) / (sims + 1)


def persistence(m: np.ndarray, drawn: int) -> float:
    half = len(m) // 2
    first, second = (
        standardized(x.sum(0), len(x), m.shape[1], drawn) for x in (m[:half], m[half:])
    )
    z = float(first @ second) / float(np.linalg.norm(first))
    return math.erfc(z / math.sqrt(2)) / 2


def memory(m: np.ndarray, drawn: int) -> float:
    pool = m.shape[1]
    share = drawn / pool
    variance = drawn * share * (1 - share) * (pool - drawn) / (pool - 1)
    overlap = (m[1:] * m[:-1]).sum(1)
    return z_pvalue(float((overlap.mean() - drawn * share) / math.sqrt(variance / len(overlap))))


def examine(key: str, m: np.ndarray, drawn: int) -> list[Finding]:
    x = standardized(m.sum(0), len(m), m.shape[1], drawn)
    p_values = (
        chi2_sf(float((x**2).sum()), m.shape[1] - 1),
        persistence(m, drawn),
        memory(m, drawn),
        temporary(m, drawn),
    )
    return [Finding(key, test, len(m), p) for test, p in zip(TESTS, p_values)]


def false_discovery(findings: list[Finding]) -> list[Finding]:
    """Benjamini-Hochberg. Devolve ordenado, do mais ao menos suspeito."""
    ranked = sorted(findings, key=lambda f: f.p)
    out, q = [], 1.0
    for rank in range(len(ranked), 0, -1):
        f = ranked[rank - 1]
        q = min(q, f.p * len(ranked) / rank)
        out.append(Finding(f.series, f.test, f.draws, f.p, q))
    return out[::-1]


def detectable_bias(draws: int, pool: int, drawn: int) -> float:
    """Desvio relativo típico por dezena que a uniformidade detecta com cerca de 80% de poder."""
    df = pool - 1
    # Excesso de qui-quadrado necessário (aproximação normal), convertido em desvio relativo.
    excess = (1.645 + 0.84) * math.sqrt(2 * df) + 0.84**2
    share = drawn / pool
    return math.sqrt(excess / pool / (draws * share / (1 - share) * df / pool))
