"""Definição das loterias. Uma modalidade nova é só mais uma entrada em GAMES."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Game:
    key: str
    name: str
    first: int  # menor número do volante
    pool: int  # quantos números existem no volante
    drawn: int  # quantos são sorteados
    pick: int  # quantos a aposta simples marca
    tiers: tuple[int, ...]  # acertos premiados, do maior para o menor
    price: float | None = None  # aposta simples; None = ainda não conferido em fonte oficial

    @property
    def numbers(self) -> range:
        return range(self.first, self.first + self.pool)


GAMES = {
    g.key: g
    for g in (
        Game("megasena", "Mega-Sena", 1, 60, 6, 6, (6, 5, 4), price=6.0),
        Game("quina", "Quina", 1, 80, 5, 5, (5, 4, 3, 2)),
        Game("lotofacil", "Lotofácil", 1, 25, 15, 15, (15, 14, 13, 12, 11)),
        Game("lotomania", "Lotomania", 0, 100, 20, 50, (20, 19, 18, 17, 16, 15, 0)),
    )
}
MEGASENA = GAMES["megasena"]
