"""Linha de comando: alea odds | atualizar | testar | backtest | popularidade | apostar | conferir"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from . import anomaly, backtest, data, ledger, odds, popularity, randomness, scan, value, world
from .games import GAMES, Game
from .strategies import STRATEGIES, pick_from


def num(x: float, places: int = 0) -> str:
    return f"{x:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cmd_odds(game: Game, args) -> None:
    print(f"{game.name}: marcar {game.pick} de {game.pool}, sorteiam-se {game.drawn}")
    for k in game.tiers:
        print(f"  {k:>2} acertos: 1 em {num(1 / odds.p_hits(game, k))}")
    p = odds.p_hits(game, game.tiers[0])
    n = odds.draws_until_likely_win(p)
    print(f"  Uma aposta por concurso, 156 concursos por ano: {num(n / 156)} anos até ter")
    print("  50% de chance acumulada de levar o prêmio principal ao menos uma vez.")


def cmd_update(game: Game, args) -> None:
    draws, checked = data.update(game, args.draws)
    data.save(game, draws, args.csv)
    print(f"{len(draws)} concursos, até o {draws[-1].contest} ({draws[-1].day:%d/%m/%Y})")
    print(
        "Último concurso conferido com a Caixa."
        if checked
        else "Aviso: a Caixa não respondeu; dados só do espelho comunitário."
    )


def cmd_frequency(game: Game, args) -> None:
    counts = data.matrix(game, args.draws).sum(0)
    order = np.argsort(-counts, kind="stable")
    expected = len(args.draws) * game.drawn / game.pool
    print(f"{game.name}, {num(len(args.draws))} concursos. Esperado por dezena: {num(expected, 1)}")
    for label, idx in (("Mais sorteadas", order[:10]), ("Menos sorteadas", order[::-1][:10])):
        print(f"  {label}: " + ", ".join(f"{i + game.first:02d} ({counts[i]})" for i in idx))


def cmd_test(game: Game, args) -> None:
    m = data.matrix(game, args.draws)
    stat, p = randomness.uniformity(game, m)
    print(f"Aleatoriedade em {len(m)} concursos (p acima de 0,05 = compatível com o acaso)")
    print(f"  Uniformidade das dezenas: qui-quadrado {num(stat, 1)}, p = {num(p, 3)}")
    for lag in (1, 2, 3):
        mean, p = randomness.serial_overlap(game, m, lag)
        print(f"  Repetição após {lag} concurso(s): média {num(mean, 3)}, p = {num(p, 3)}")
    lift = odds.min_detectable_lift(game, len(m))
    print(f"  Limite do teste: não enxerga vantagem menor que {num(100 * lift, 1)}% em acertos.")


def cmd_backtest(game: Game, args) -> None:
    results = backtest.run(game, args.draws, warmup=args.aquecimento)
    n = len(results[0].hits)
    print(
        f"{n} concursos previstos, uma aposta cada. Acaso: {num(odds.mean_hits(game), 3)} acertos"
    )
    tiers = [k for k in sorted(game.tiers) if k]
    print(
        f"{'estratégia':<13}{'média':>7}{'z':>7}{'p':>7}{'p Holm':>8}"
        + "".join(f"{f'{k}ac':>6}" for k in tiers)
    )
    for r in results:
        counts = "".join(f"{(r.hits == k).sum():>6}" for k in tiers)
        print(
            f"{r.strategy:<13}{num(r.hits.mean(), 3):>7}{num(r.z, 2):>7}"
            f"{num(r.p_value, 3):>7}{num(r.p_adjusted, 3):>8}{counts}"
        )
    expected = "".join(f"{num(backtest.expected_tier(game, k, n), 2):>6}" for k in tiers)
    print(f"{'(esperado)':<13}{num(odds.mean_hits(game), 3):>7}{'':>22}{expected}")
    luck = backtest.best_of_random(game, n)
    print(f"Melhor de 1.000 apostadores aleatórios: média {num(luck[0], 3)}. É só sorte.")


def cmd_popularity(game: Game, args) -> None:
    for tier in [k for k in sorted(game.tiers) if k][:2]:
        r, n, _ = popularity.out_of_sample(game, args.draws, tier)
        print(f"Faixa de {tier} acertos: correlação fora da amostra {num(r, 3)} em {n} concursos")
    w = popularity.fit(game, args.draws, game.tiers[-1]).weights
    order = np.argsort(w)
    show = lambda idx: " ".join(f"{i + game.first:02d}" for i in idx)
    print(f"  Menos apostadas: {show(order[:10])}")
    print(f"  Mais apostadas:  {show(order[::-1][:10])}")


def cmd_audit(game: Game, args) -> None:
    wrong = data.audit(game, args.draws, args.desde)
    print(f"Divergentes da Caixa desde o concurso {args.desde}: {wrong or 'nenhum'}")


def cmd_anomaly(game: Game, args) -> None:
    n, z, p = anomaly.test(game, args.draws)
    total = len(anomaly.hypothesis(game).future)
    print(
        f"{game.name}, hipótese congelada em 30/12/2026: {n} de {total} concursos futuros observados"
    )
    if n < total:
        print(f"  Parcial, sem valor de prova: z = {num(z, 2)}. A leitura é só no fim.")
    else:
        verdict = "a anomalia persistiu" if p < 0.05 else "era flutuação ou erro"
        print(f"  Leitura final: z = {num(z, 2)}, p = {num(p, 4)}: {verdict}")


def cmd_value(game: Game, args) -> None:
    if not game.price:
        raise ValueError(f"preço da aposta de {game.name} ainda não conferido")
    model = popularity.fit(game, args.draws, game.tiers[-1])
    lowest = float(np.sort(model.weights)[: game.pick].sum())
    print(f"Prêmio principal R$ {num(args.premio)}, arrecadação R$ {num(args.arrecadacao)}")
    print(f"Valor médio devolvido por aposta de R$ {num(game.price, 2)} (só o prêmio principal):")
    for label, crowd in (
        ("combinação de popularidade média", 1.0),
        ("seis menos populares, efeito fraco", np.exp(0.34 * lowest)),
        ("seis menos populares, efeito central", np.exp(1.05 * lowest)),
        ("seis menos populares, efeito forte", np.exp(1.76 * lowest)),
    ):
        v = value.top_prize_value(game, args.premio, args.arrecadacao, crowd)
        print(f"  {label:<38} R$ {num(v, 2)}")
    print("A chance de ganhar é a mesma em todas as linhas. Só muda com quantos se divide.")


def cmd_collect(game: Game, args) -> None:
    sizes = world.collect(args.raiz / "data" / "mundo", datetime.now(UTC).year)
    print(f"{len(sizes)} séries, {num(sum(sizes.values()))} sorteios")


def _examine(series: world.Series) -> list[scan.Finding]:
    return scan.examine(series.key, series.matrix(), series.drawn)


def cmd_scan(game: Game, args) -> None:
    series = [s for s in world.load(args.raiz / "data" / "mundo") if len(s.rows) >= scan.MIN_DRAWS]
    if not series:
        raise ValueError("sem dados do mundo. Rode primeiro: alea coletar")
    with ProcessPoolExecutor() as pool:
        found = scan.false_discovery([f for fs in pool.map(_examine, series) for f in fs])
    print(
        f"{len(series)} séries, {num(sum(len(s.rows) for s in series))} sorteios, {len(found)} testes"
    )
    low = sum(f.p < 0.05 for f in found)
    print(f"p abaixo de 0,05: {low} (o acaso daria cerca de {len(found) * 0.05:.0f})")
    print(f"{'série':<28}{'teste':<14}{'sorteios':>9}{'p':>9}{'q':>8}")
    for f in found[: args.linhas]:
        flag = "  <- suspeita" if f.q < 0.05 else ""
        print(f"{f.series:<28}{f.test:<14}{f.draws:>9}{num(f.p, 5):>9}{num(f.q, 3):>8}{flag}")


def cmd_bet(game: Game, args) -> None:
    last = args.draws[-1].contest
    contest = args.concurso or last + 1
    if args.dezenas:
        numbers = tuple(sorted(set(args.dezenas)))
        if len(numbers) != game.pick or not set(numbers) <= set(game.numbers):
            raise ValueError(f"informe {game.pick} dezenas diferentes do volante")
        if args.nome in STRATEGIES:
            raise ValueError(f"{args.nome} já é o nome de uma estratégia automática")
        bets = {args.nome: [numbers]}
    else:
        bets = {
            s: [pick_from(game, s, args.draws, contest, i) for i in range(args.bilhetes)]
            for s in STRATEGIES
        }
    new = ledger.register(args.ledger, contest, last, bets)
    print(f"Concurso {contest}: {new} apostas virtuais novas em {args.ledger}")
    for e in ledger.read(args.ledger):
        if e["concurso"] == contest:
            print(f"  {e['estrategia']:<13}" + " ".join(f"{n:02d}" for n in e["dezenas"]))


def cmd_settle(game: Game, args) -> None:
    entries = ledger.read(args.ledger)
    rows = ledger.settle(game, entries, args.draws)
    print(f"Diário íntegro: {len(entries)} apostas, {len(rows)} já sorteadas")
    for s in dict.fromkeys(r["estrategia"] for r in rows):
        mine = [r for r in rows if r["estrategia"] == s]
        line = f"  {s:<13}{len(mine):>5} apostas, média {num(np.mean([r['acertos'] for r in mine]), 3)}"
        line += f", melhor {max(r['acertos'] for r in mine)}, prêmios R$ {num(sum(r['premio'] for r in mine), 2)}"
        if game.price:
            line += f", custo evitado R$ {num(len(mine) * game.price, 2)}"
        print(line)


COMMANDS = {
    "odds": (cmd_odds, "probabilidades exatas"),
    "atualizar": (cmd_update, "baixa concursos novos"),
    "frequencia": (cmd_frequency, "dezenas mais e menos sorteadas"),
    "testar": (cmd_test, "testa se os sorteios são compatíveis com o acaso"),
    "backtest": (cmd_backtest, "compara as estratégias no histórico"),
    "popularidade": (cmd_popularity, "estima quais dezenas o público mais aposta"),
    "valor": (cmd_value, "valor esperado da aposta, dado o prêmio e a arrecadação"),
    "anomalia": (cmd_anomaly, "acompanha o teste pré-registrado de vício"),
    "auditar": (cmd_audit, "compara o histórico local com a Caixa"),
    "coletar": (cmd_collect, "baixa loterias do Brasil, dos EUA e do Reino Unido"),
    "varrer": (cmd_scan, "caça vieses em todas as séries coletadas"),
    "apostar": (cmd_bet, "registra apostas virtuais para o próximo concurso"),
    "conferir": (cmd_settle, "confere as apostas virtuais já sorteadas"),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="alea", description="AleaLottery: explorando os limites do acaso."
    )
    parser.add_argument("--jogo", choices=GAMES, default="megasena")
    parser.add_argument("--raiz", type=Path, default=Path("."), help="pasta com data/ e ledger/")
    sub = parser.add_subparsers(dest="comando", required=True)
    for name, (_, text) in COMMANDS.items():
        p = sub.add_parser(name, help=text)
        if name == "backtest":
            p.add_argument("--aquecimento", type=int, default=backtest.WARMUP)
        if name == "varrer":
            p.add_argument("--linhas", type=int, default=12)
        if name == "auditar":
            p.add_argument("--desde", type=int, default=1)
        if name == "valor":
            p.add_argument("--premio", type=float, required=True)
            p.add_argument("--arrecadacao", type=float, required=True)
        if name == "apostar":
            p.add_argument("--concurso", type=int)
            p.add_argument("--bilhetes", type=int, default=1, help="apostas por estratégia")
            p.add_argument("--dezenas", type=int, nargs="+", help="registra só esta aposta sua")
            p.add_argument("--nome", default="manual", help="nome da aposta em --dezenas")
    args = parser.parse_args(argv)
    game = GAMES[args.jogo]
    args.csv = args.raiz / "data" / f"{game.key}.csv"
    args.ledger = args.raiz / "ledger" / f"{game.key}.jsonl"
    args.draws = data.load(game, args.csv)
    if not args.draws and args.comando not in ("odds", "atualizar", "coletar", "varrer"):
        print("Sem histórico local. Rode primeiro: alea atualizar", file=sys.stderr)
        return 1
    try:
        COMMANDS[args.comando][0](game, args)
    except (ValueError, OSError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
