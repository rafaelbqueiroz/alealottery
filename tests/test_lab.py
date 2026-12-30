import json
from datetime import date, timedelta
from math import comb

import numpy as np
import pytest

from alealottery import (
    anomaly,
    backtest,
    cli,
    data,
    ledger,
    odds,
    popularity,
    randomness,
    scan,
    value,
    world,
)
from alealottery.data import Draw
from alealottery.games import GAMES, MEGASENA
from alealottery.strategies import STRATEGIES, pick_from

CROWD = np.linspace(0.12, -0.12, 60)  # público sintético: prefere números baixos


def synthetic(n: int, seed: int = 0, bias: float = 1.0) -> list[Draw]:
    """Urna simulada. `bias` > 1 faz as dezenas 1 a 6 saírem mais."""
    rng = np.random.default_rng(seed)
    weights = np.ones(60)
    weights[:6] = bias
    draws = []
    for i in range(n):
        idx = rng.choice(60, 6, replace=False, p=weights / weights.sum())
        revenue = rng.uniform(3e7, 1e8)
        rate = revenue / 5 * odds.p_hits(MEGASENA, 4)
        winners = {
            6: 0,
            5: int(rng.poisson(rate / 60 * np.exp(1.25 * CROWD[idx].sum()))),
            4: int(rng.poisson(rate * np.exp(CROWD[idx].sum()))),
        }
        numbers = tuple(sorted(int(j) + 1 for j in idx))
        day = date(2000, 1, 1) + timedelta(days=3 * i)
        draws.append(Draw(i + 1, day, numbers, revenue, 5e7, winners, {6: 0.0, 5: 5e4, 4: 1e3}))
    return draws


@pytest.fixture(scope="module")
def fair():
    return synthetic(1500)


def test_known_odds():
    assert round(1 / odds.p_hits(MEGASENA, 6)) == 50_063_860
    assert round(1 / odds.p_hits(MEGASENA, 5)) == 154_518
    assert round(1 / odds.p_hits(MEGASENA, 4)) == 2_332
    assert round(1 / odds.p_hits(MEGASENA, 6, marked=7)) == 7_151_980
    assert round(1 / odds.p_hits(GAMES["lotofacil"], 15)) == comb(25, 15)
    assert int(1 / odds.p_hits(GAMES["lotomania"], 20)) == 11_372_635  # a Caixa trunca


@pytest.mark.parametrize("game", GAMES.values(), ids=GAMES)
def test_distribution_is_coherent(game):
    p = [odds.p_hits(game, k) for k in range(game.drawn + 1)]
    mean = sum(k * q for k, q in enumerate(p))
    assert sum(p) == pytest.approx(1)
    assert mean == pytest.approx(odds.mean_hits(game))
    assert sum(k * k * q for k, q in enumerate(p)) - mean**2 == pytest.approx(odds.var_hits(game))


def test_chi2_tail():
    # Valores de tabela: percentis de 95%.
    assert odds.chi2_sf(3.841, 1) == pytest.approx(0.05, abs=1e-4)
    assert odds.chi2_sf(77.931, 59) == pytest.approx(0.05, abs=1e-4)
    assert odds.chi2_sf(42.339, 59) == pytest.approx(0.95, abs=1e-4)


def test_false_alarm_rate_is_honest():
    """Em urnas justas, os testes devem acusar cerca de 5% das vezes."""
    rng = np.random.default_rng(1)
    alarms = np.zeros(2)
    for _ in range(600):
        m = np.zeros((300, 60), dtype=np.int8)
        np.put_along_axis(m, rng.random((300, 60)).argsort(1)[:, :6], 1, axis=1)
        alarms += [
            randomness.uniformity(MEGASENA, m)[1] < 0.05,
            randomness.serial_overlap(MEGASENA, m)[1] < 0.05,
        ]
    assert np.all((alarms / 600 > 0.025) & (alarms / 600 < 0.08))


def test_detects_loaded_urn():
    """Controle positivo: se houvesse vício, o laboratório o encontraria."""
    draws = synthetic(1500, bias=2.0)
    assert randomness.uniformity(MEGASENA, data.matrix(MEGASENA, draws))[1] < 1e-6
    results = {r.strategy: r for r in backtest.run(MEGASENA, draws, warmup=500)}
    assert results["quentes"].p_adjusted < 0.01 and results["quentes"].z > 0
    assert results["ml"].p_adjusted < 0.01 and results["ml"].z > 0


def test_no_strategy_beats_fair_urn(fair):
    assert all(r.p_adjusted > 0.05 for r in backtest.run(MEGASENA, fair, warmup=500))


@pytest.mark.parametrize("name", STRATEGIES)
def test_strategies_never_see_the_future(fair, name):
    """Mudar o futuro não pode mudar a aposta; repetir deve dar o mesmo resultado."""
    first = pick_from(MEGASENA, name, fair[:700], 701)
    altered = fair[:700] + synthetic(100, seed=9)
    assert pick_from(MEGASENA, name, altered[:700], 701) == first
    assert len(set(first)) == 6 and set(first) <= set(MEGASENA.numbers)


def test_popularity_recovers_the_crowd(fair):
    r, _, _ = popularity.out_of_sample(MEGASENA, fair, 4)
    weights = popularity.fit(MEGASENA, fair, 4).weights
    assert r > 0.8
    assert np.corrcoef(weights, CROWD)[0, 1] > 0.95


def test_parses_both_apis_and_roundtrips(tmp_path):
    caixa = {
        "numero": 10,
        "dataApuracao": "31/12/2025",
        "listaDezenas": ["01", "02", "03", "04", "05", "60"],
        "valorArrecadado": 100.0,
        "valorAcumuladoProximoConcurso": 7.5,
        "listaRateioPremio": [
            {"faixa": 1, "numeroDeGanhadores": 0, "valorPremio": 0.0},
            {"faixa": 2, "numeroDeGanhadores": 2, "valorPremio": 50.5},
            {"faixa": 3, "numeroDeGanhadores": 9, "valorPremio": 1.25},
        ],
    }
    mirror = {
        "concurso": 10,
        "data": "31/12/2025",
        "dezenas": caixa["listaDezenas"],
        "valorArrecadado": 100.0,
        "valorAcumuladoProximoConcurso": 7.5,
        "premiacoes": [
            {
                "faixa": t["faixa"],
                "ganhadores": t["numeroDeGanhadores"],
                "valorPremio": t["valorPremio"],
            }
            for t in caixa["listaRateioPremio"]
        ],
    }
    draw = data.parse(MEGASENA, caixa)
    assert data.parse(MEGASENA, mirror) == draw
    data.save(MEGASENA, [draw], tmp_path / "x.csv")
    assert data.load(MEGASENA, tmp_path / "x.csv") == [draw]
    with pytest.raises(ValueError):
        data.parse(MEGASENA, {**caixa, "listaDezenas": ["01"] * 6})


def test_ledger_blocks_cheating(tmp_path):
    path = tmp_path / "l.jsonl"
    assert (
        ledger.register(path, 11, 10, {"a": [(1, 2, 3, 4, 5, 6)], "b": [(7, 8, 9, 10, 11, 12)]})
        == 2
    )
    assert ledger.register(path, 11, 10, {"a": [(55, 56, 57, 58, 59, 60)]}) == 0  # não troca aposta
    with pytest.raises(ValueError, match="trapaça"):
        ledger.register(path, 10, 10, {"a": [(1, 2, 3, 4, 5, 6)]})
    lines = path.read_text().splitlines()
    forged = json.loads(lines[0]) | {"dezenas": [1, 2, 3, 4, 5, 7]}
    path.write_text("\n".join([json.dumps(forged), lines[1]]) + "\n")
    with pytest.raises(ValueError, match="adulterado"):
        ledger.read(path)


def test_settlement(tmp_path):
    path = tmp_path / "l.jsonl"
    bets = {
        "seis": [(1, 2, 3, 4, 5, 6)],
        "quatro": [(1, 2, 3, 4, 50, 51)],
        "zero": [(20, 21, 22, 23, 24, 25)],
    }
    ledger.register(path, 11, 10, bets)
    draw = Draw(
        11,
        date(2026, 1, 1),
        (1, 2, 3, 4, 5, 6),
        1e8,
        5e7,
        {6: 0, 5: 0, 4: 9},
        {6: 0, 5: 0, 4: 1000},
    )
    rows = {r["estrategia"]: r for r in ledger.settle(MEGASENA, ledger.read(path), [draw])}
    assert (rows["seis"]["acertos"], rows["seis"]["premio"]) == (6, 5e7)
    assert (rows["quatro"]["acertos"], rows["quatro"]["premio"]) == (4, 900)
    assert (rows["zero"]["acertos"], rows["zero"]["premio"]) == (0, 0)
    assert ledger.settle(MEGASENA, ledger.read(path), []) == []


def test_merge_rejects_conflicts_and_holes(fair):
    assert data.merge(fair[:5], fair[3:8]) == fair[:8]
    changed = Draw(2, fair[1].day, (1, 2, 3, 4, 5, 6))
    with pytest.raises(ValueError, match="divergem"):
        data.merge(fair[:5], [changed])
    with pytest.raises(ValueError, match="faltam"):
        data.merge(fair[:5], fair[6:8])


def test_virada_dates():
    days = {
        date(2024, 12, 31): True,
        date(2026, 1, 1): True,
        date(2027, 1, 1): True,
        date(2008, 12, 31): False,
        date(2025, 12, 31): False,
        date(2026, 12, 15): False,
    }
    assert all(data.is_virada(Draw(1, d, ())) == v for d, v in days.items())


def test_frozen_anomaly_test():
    """Sem vício o teste acusa cerca de 5% das vezes; com vício persistente, acusa quase sempre."""
    rng = np.random.default_rng(3)

    def history(weights):
        keys = rng.random((3499, 60)) ** (1 / weights)  # sorteio ponderado sem reposição
        rows = np.sort(np.argsort(-keys, 1)[:, :6] + 1, 1)
        return [Draw(i + 1, date(2020, 1, 1), tuple(map(int, r))) for i, r in enumerate(rows)]

    fair = [anomaly.test(MEGASENA, history(np.ones(60)))[2] < 0.05 for _ in range(100)]
    loaded = [
        anomaly.test(MEGASENA, history(np.linspace(0.8, 1.2, 60)))[2] < 0.05 for _ in range(10)
    ]
    assert sum(fair) <= 12 and sum(loaded) >= 9


def test_shared_prize_value():
    alone = value.top_prize_value(MEGASENA, 1e9, 1e-9)
    assert alone == pytest.approx(1e9 / 50_063_860)
    rng = np.random.default_rng(0)
    assert value.share(10) == pytest.approx((1 / (1 + rng.poisson(10, 200_000))).mean(), rel=0.01)
    crowded = value.top_prize_value(MEGASENA, 1e9, 3e9)
    assert crowded < value.top_prize_value(MEGASENA, 1e9, 3e9, crowd=0.5) < alone


def _urn(rng, draws, pool, drawn, weights=None):
    keys = rng.random((draws, pool))
    if weights is not None:
        keys = keys ** (1 / weights)
    m = np.zeros((draws, pool), dtype=np.int8)
    np.put_along_axis(m, np.argsort(-keys, 1)[:, :drawn], 1, axis=1)
    return m


@pytest.mark.parametrize(("pool", "drawn"), [(60, 6), (25, 15), (10, 1)])
def test_scan_false_alarms(pool, drawn):
    """Em urnas justas cada teste acusa perto de 5%, inclusive o calibrado por simulação."""
    rng = np.random.default_rng(4)
    p = []
    for _ in range(150):
        m = _urn(rng, 320, pool, drawn)
        p.append(
            [scan.persistence(m, drawn), scan.memory(m, drawn), scan.temporary(m, drawn, 1000)]
        )
    assert np.all((np.array(p) < 0.05).mean(0) < 0.11)


def test_scan_finds_a_temporary_defect():
    """Um único número viciado durante um quarto do histórico."""
    rng = np.random.default_rng(5)
    m = _urn(rng, 1600, 60, 6)
    weights = np.ones(60)
    weights[37] = 2.5
    m[400:800] = _urn(rng, 400, 60, 6, weights)
    assert scan.temporary(m, 6, 2000) < 0.01


def test_false_discovery_control():
    found = scan.false_discovery([scan.Finding("x", "t", 1, p) for p in (0.04, 0.001, 0.9, 0.5)])
    assert [f.p for f in found] == [0.001, 0.04, 0.5, 0.9]
    assert [f.q for f in found] == pytest.approx([0.004, 0.08, 2 / 3, 0.9])


def test_world_parsing():
    html = (
        '<a href="/lotto/results-31-12-1994" t>'
        + "".join(
            f'<div class="result small lotto-ball">{n}</div>' for n in (9, 17, 32, 36, 42, 44)
        )
        + '<div class="result small lotto-bonus-ball">16</div>'
    )
    assert list(world.parse_uk(html)) == [("1994-12-31", (9, 17, 32, 36, 42, 44))]
    assert world._powerball("2015-10-03") == (59, 35) and world._powerball("2015-10-07") == (69, 26)
    assert world._megamillions("2025-04-08") == (70, 24)
    rows = [
        ("2020-01-02", (1, 2, 3, 4, 5, 6)),
        ("2020-01-01", (1, 1, 3, 4, 5, 6)),
        ("2020-01-01", (1, 2, 3, 4, 5, 49)),
    ]
    assert [r[0] for r in world.check("uk-lotto-49", rows)] == ["2020-01-01", "2020-01-02"]


def test_manual_bet(fair, tmp_path):
    data.save(MEGASENA, fair[:10], tmp_path / "data" / "megasena.csv")
    base = ["--raiz", str(tmp_path), "apostar", "--dezenas"]
    assert cli.main([*base, "46", "10", "11", "35", "37", "38", "--nome", "minha"]) == 0
    assert cli.main([*base, "1", "2", "3", "4", "5", "5"]) == 1
    assert cli.main([*base, "1", "2", "3", "4", "5", "6", "--nome", "ml"]) == 1
    (entry,) = ledger.read(tmp_path / "ledger" / "megasena.jsonl")
    assert (entry["concurso"], entry["estrategia"]) == (11, "minha")
    assert entry["dezenas"] == [10, 11, 35, 37, 38, 46]
