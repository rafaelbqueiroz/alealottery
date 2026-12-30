"""Coleta de loterias do mundo para a caça a vieses.

Cada série é um mesmo jogo com as mesmas regras: quando o volante muda, começa outra série,
porque também muda o conjunto de bolas. O formato local é um CSV por série: data e dezenas.
"""

import csv
import re
import time
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .data import MIRROR, _day, _get

NY = "https://data.ny.gov/resource"
UK = "https://www.lottery.co.uk/lotto/results/archive-{}"
Row = tuple[str, tuple[int, ...]]  # (data ISO, dezenas)


@dataclass(frozen=True)
class Series:
    key: str
    first: int
    pool: int
    drawn: int
    days: tuple[str, ...]
    rows: np.ndarray  # sorteios x dezenas

    def matrix(self) -> np.ndarray:
        m = np.zeros((len(self.rows), self.pool), dtype=np.int8)
        np.put_along_axis(m, self.rows - self.first, 1, axis=1)
        return m


# chave: (primeiro número, total de números, quantos saem)
RULES: dict[str, tuple[int, int, int]] = {
    "br-quina": (1, 80, 5),
    "br-lotofacil": (1, 25, 15),
    "br-lotomania": (0, 100, 20),
    "br-duplasena-1": (1, 50, 6),
    "br-duplasena-2": (1, 50, 6),
    "br-timemania": (1, 80, 7),
    "br-diadesorte": (1, 31, 7),
    "br-maismilionaria": (1, 50, 6),
    "br-maismilionaria-trevos": (1, 6, 2),
    **{f"br-supersete-{i}": (0, 10, 1) for i in range(1, 8)},
    "us-powerball-59": (1, 59, 5),
    "us-powerball-69": (1, 69, 5),
    "us-powerball-bola-39": (1, 39, 1),
    "us-powerball-bola-35": (1, 35, 1),
    "us-powerball-bola-26": (1, 26, 1),
    "us-megamillions-52": (1, 52, 5),
    "us-megamillions-56": (1, 56, 5),
    "us-megamillions-75": (1, 75, 5),
    "us-megamillions-70": (1, 70, 5),
    "us-megamillions-bola-52": (1, 52, 1),
    "us-megamillions-bola-46": (1, 46, 1),
    "us-megamillions-bola-15": (1, 15, 1),
    "us-megamillions-bola-25": (1, 25, 1),
    "us-megamillions-bola-24": (1, 24, 1),
    "us-ny-lotto": (1, 59, 6),
    "us-ny-take5-noite": (1, 39, 5),
    "us-ny-take5-dia": (1, 39, 5),
    "us-ny-pick10": (1, 80, 20),
    "us-ny-sweetmillion": (1, 40, 6),
    "us-cash4life": (1, 60, 5),
    "us-cash4life-bola": (1, 4, 1),
    **{f"us-ny-numbers-{t}-{i}": (0, 10, 1) for t in ("dia", "noite") for i in (1, 2, 3)},
    **{f"us-ny-win4-{t}-{i}": (0, 10, 1) for t in ("dia", "noite") for i in (1, 2, 3, 4)},
    "uk-lotto-49": (1, 49, 6),
    "uk-lotto-59": (1, 59, 6),
}


def _brazil() -> Iterator[tuple[str, Row]]:
    for game in ("quina", "lotofacil", "lotomania", "timemania", "diadesorte"):
        for r in _get(f"{MIRROR}/{game}"):
            yield f"br-{game}", (_day(r["data"]).isoformat(), _ints(r["dezenas"]))
    for r in _get(f"{MIRROR}/duplasena"):
        day, balls = _day(r["data"]).isoformat(), _ints(r["dezenas"])
        yield "br-duplasena-1", (day, balls[:6])
        yield "br-duplasena-2", (day, balls[6:])
    for r in _get(f"{MIRROR}/maismilionaria"):
        day = _day(r["data"]).isoformat()
        yield "br-maismilionaria", (day, _ints(r["dezenas"]))
        yield "br-maismilionaria-trevos", (day, _ints(r["trevos"]))
    for r in _get(f"{MIRROR}/supersete"):
        for i, digit in enumerate(_ints(r["dezenas"]), 1):
            yield f"br-supersete-{i}", (_day(r["data"]).isoformat(), (digit,))


def _powerball(day: str) -> tuple[int, int]:
    if day < "2012-01-15":
        return 59, 39
    return (59, 35) if day < "2015-10-07" else (69, 26)


def _megamillions(day: str) -> tuple[int, int]:
    for limit, sizes in (
        ("2005-06-22", (52, 52)),
        ("2013-10-22", (56, 46)),
        ("2017-10-31", (75, 15)),
        ("2025-04-08", (70, 25)),
    ):
        if day < limit:
            return sizes
    return 70, 24


def _usa() -> Iterator[tuple[str, Row]]:
    def table(dataset: str):
        for r in _get(f"{NY}/{dataset}.json?$limit=50000"):
            yield r["draw_date"][:10], r

    for day, r in table("d6yy-54nr"):
        balls = _ints(r["winning_numbers"].split())
        white, red = _powerball(day)
        yield f"us-powerball-{white}", (day, balls[:5])
        yield f"us-powerball-bola-{red}", (day, balls[5:])
    for day, r in table("5xaw-6ayf"):
        white, gold = _megamillions(day)
        yield f"us-megamillions-{white}", (day, _ints(r["winning_numbers"].split()))
        yield f"us-megamillions-bola-{gold}", (day, (int(r["mega_ball"]),))
    for day, r in table("dg63-4siq"):
        for column, name in (("evening", "noite"), ("midday", "dia")):
            if text := r.get(f"{column}_winning_numbers"):
                yield f"us-ny-take5-{name}", (day, _ints(text.split()))
    for dataset, key in (
        ("6nbc-h7bj", "us-ny-lotto"),
        ("bycu-cw7c", "us-ny-pick10"),
        ("xjtd-9p3n", "us-ny-sweetmillion"),
        ("kwxv-fwze", "us-cash4life"),
    ):
        for day, r in table(dataset):
            yield key, (day, _ints(r["winning_numbers"].split()))
            if "cash_ball" in r:
                yield f"{key}-bola", (day, (int(r["cash_ball"]),))
    for day, r in table("hsys-3def"):
        for column, name in (("midday", "dia"), ("evening", "noite")):
            for field, game, size in (("daily", "numbers", 3), ("win_4", "win4", 4)):
                if text := r.get(f"{column}_{field}"):
                    for i, digit in enumerate(text.strip().zfill(size), 1):
                        yield f"us-ny-{game}-{name}-{i}", (day, (int(digit),))


def parse_uk(html: str) -> Iterator[Row]:
    for block in html.split("/lotto/results-")[1:]:
        if when := re.match(r"(\d\d)-(\d\d)-(\d{4})\"", block):
            balls = re.findall(r'lotto-ball">\s*(\d+)', block)
            if len(balls) == 6:
                yield "-".join(reversed(when.groups())), _ints(balls)


def _uk(last_year: int) -> Iterator[tuple[str, Row]]:
    for year in range(1994, last_year + 1):
        request = urllib.request.Request(
            UK.format(year), headers={"User-Agent": "lottery-data-client/1.0"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            for day, balls in parse_uk(response.read().decode()):
                yield "uk-lotto-49" if day < "2015-10-10" else "uk-lotto-59", (day, balls)
        time.sleep(0.5)


def _ints(items) -> tuple[int, ...]:
    return tuple(int(i) for i in items)


def check(key: str, rows: list[Row]) -> list[Row]:
    """Descarta registros impossíveis (e avisa) e ordena por data."""
    first, pool, drawn = RULES[key]
    good = [
        r
        for r in rows
        if len(r[1]) == drawn == len(set(r[1])) and all(first <= n < first + pool for n in r[1])
    ]
    if len(good) < len(rows):
        bad = [r for r in rows if r not in good]
        print(f"  {key}: {len(bad)} registros inválidos descartados, ex.: {bad[0]}")
    return sorted(good, key=lambda r: r[0])


def collect(folder: Path, last_year: int) -> dict[str, int]:
    found: dict[str, list[Row]] = {key: [] for key in RULES}
    for source in (_brazil(), _usa(), _uk(last_year)):
        for key, row in source:
            found[key].append(row)
    folder.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for key, rows in found.items():
        rows = check(key, rows)
        sizes[key] = len(rows)
        with (folder / f"{key}.csv").open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([day, *balls] for day, balls in rows)
    return sizes


def load(folder: Path) -> list[Series]:
    out = []
    for key, rule in RULES.items():
        path = folder / f"{key}.csv"
        if path.exists():
            with path.open(newline="") as f:
                rows = list(csv.reader(f))
            numbers = np.array([[int(n) for n in r[1:]] for r in rows])
            out.append(Series(key, *rule, tuple(r[0] for r in rows), numbers))
    return out
