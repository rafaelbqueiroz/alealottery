"""Diário de apostas virtuais: registradas antes do sorteio, conferidas depois.

Cada linha guarda o hash da anterior. Alterar uma aposta antiga quebra a corrente, e o commit
no GitHub prova a data. Sem isso, "teríamos ganhado" não vale nada.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from .data import Draw
from .games import Game


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def read(path: Path) -> list[dict]:
    """Lê o diário e recusa qualquer adulteração."""
    entries = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    previous = ""
    for i, e in enumerate(entries, 1):
        if e["anterior"] != previous or e["hash"] != _digest(e):
            raise ValueError(f"diário adulterado na linha {i}")
        previous = e["hash"]
    return entries


def register(path: Path, contest: int, last_known: int, bets: dict[str, list[tuple]]) -> int:
    """Registra apostas para um concurso futuro. Devolve quantas são novas."""
    if contest <= last_known:
        raise ValueError(f"o concurso {contest} já tem resultado: registrar agora seria trapaça")
    entries = read(path)
    done = {(e["concurso"], e["estrategia"], e["bilhete"]) for e in entries}
    previous = entries[-1]["hash"] if entries else ""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    lines = []
    for strategy, tickets in bets.items():
        for i, numbers in enumerate(tickets):
            if (contest, strategy, i) in done:
                continue  # a primeira versão vale
            entry = {
                "concurso": contest,
                "estrategia": strategy,
                "bilhete": i,
                "dezenas": list(numbers),
                "registrado_em": now,
                "ultimo_concurso_conhecido": last_known,
                "anterior": previous,
            }
            previous = entry["hash"] = _digest(entry)
            lines.append(json.dumps(entry, ensure_ascii=False) + "\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.writelines(lines)
    return len(lines)


def prize(game: Game, draw: Draw, hits: int) -> float:
    """Quanto a aposta virtual teria recebido, já contando que ela dividiria o rateio."""
    if hits not in game.tiers:
        return 0.0
    n = draw.winners.get(hits, 0)
    if n:
        return draw.prizes[hits] * n / (n + 1)
    # Sem ganhador na faixa principal, levaria o que acumulou.
    return draw.rollover if hits == game.tiers[0] else 0.0


def settle(game: Game, entries: list[dict], draws: list[Draw]) -> list[dict]:
    """Confere as apostas cujos concursos já saíram."""
    results = {d.contest: d for d in draws}
    out = []
    for e in entries:
        if draw := results.get(e["concurso"]):
            hits = len(set(e["dezenas"]) & set(draw.numbers))
            out.append({**e, "acertos": hits, "premio": prize(game, draw, hits)})
    return out
