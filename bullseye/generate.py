"""Puzzle generation.

Rule (as in the original "Il Bersaglio"): link ALL the words on the board into
one chain from START to END. Each word links only to its chain neighbours:
no other pair on the board may form a valid link, under any link type. So the
board's links are exactly the chain, and the order is unique.

Difficulty = chain length, word rarity, and how many non-"change" links.

Usage:
    python -m bullseye.generate                 # this ISO week
    python -m bullseye.generate --week 2026-W49 [--out web/puzzles/]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from dataclasses import dataclass
from pathlib import Path

from .graph import SPELLING_TYPES, Graph, load_vocab


@dataclass(frozen=True)
class Level:
    name: str
    words: int          # chain length in words
    max_rank: int       # vocabulary cut-off (lower = more common words)
    min_known: float    # familiarity: probit of share who know it (see graph.load_known)
    min_meaning: int    # min links in the chain that are meaning-based

    @property
    def links(self) -> int:
        return self.words - 1


LEVELS = [
    Level("easy",   10,  3_000, 2.05,  3),   # known by ~98%
    Level("medium", 20,  7_000, 1.645, 7),   # ~95%
    Level("hard",   30, 12_000, 1.28, 10),   # ~90%
]


MAX_TYPE_SHARE = 0.35  # no link type fills more than ~a third of the chain
MAX_RUN = 3            # no more than 3 consecutive links of the same type


def random_path(g: Graph, lv: Level, rng: random.Random) -> list[str] | None:
    """Random walk producing an induced path: no word links to any earlier
    word except its predecessor (so no shortcuts exist among path words).
    Link types are kept varied (see MAX_TYPE_SHARE / MAX_RUN)."""
    cap = max(MAX_RUN, round(MAX_TYPE_SHARE * lv.links))
    counts: dict[str, int] = {}
    types: list[str] = []
    ok = lambda w: g.playable(w, lv.max_rank, lv.min_known)
    start = rng.choice([w for w in g.vocab[: lv.max_rank] if g.adj.get(w) and ok(w)])
    path = [start]
    while len(path) <= lv.links:
        cur = path[-1]
        options = [
            n for n, t in g.adj[cur].items()
            if ok(n) and n not in path
            and counts.get(t, 0) < cap
            and not (len(types) >= MAX_RUN and all(x == t for x in types[-MAX_RUN:]))
            and not any(g.linked(n, p) for p in path[:-1])
        ]
        if not options:
            return None
        nxt = rng.choice(options)
        t = g.adj[cur][nxt]
        counts[t] = counts.get(t, 0) + 1
        types.append(t)
        path.append(nxt)
    meaning = sum(g.link_type(a, b) not in SPELLING_TYPES for a, b in zip(path, path[1:]))
    return path if meaning >= lv.min_meaning else None


def board_links(g: Graph, words: list[str]) -> list[list[str]]:
    """Every pair on the board a player could see as linked (strong or weak)."""
    return sorted(
        [a, b, g.link_type(a, b) or g.weak[a][b]]
        for i, a in enumerate(words) for b in words[i + 1:]
        if g.linked(a, b)
    )


def make_puzzle(g: Graph, lv: Level, rng: random.Random, tries: int = 20_000) -> dict:
    for _ in range(tries):
        chain = random_path(g, lv, rng)
        if not chain:
            continue
        words = chain[:]
        rng.shuffle(words)
        links = board_links(g, words)
        # Strict rule: the only links on the board are the chain's own.
        assert {frozenset(l[:2]) for l in links} == {frozenset(p) for p in zip(chain, chain[1:])}
        return {
            "level": lv.name,
            "start": chain[0],
            "end": chain[-1],
            "words": words,
            # [a, b, type] or [a, b, type, form] for phrases/compounds
            "solution": [[a, b, g.link_type(a, b)] + ([f] if (f := g.form.get(frozenset((a, b)))) else [])
                         for a, b in zip(chain, chain[1:])],
        }
    raise RuntimeError(f"no {lv.name} puzzle found in {tries} tries")


def week_id(day: dt.date) -> str:
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"


def generate_week(g: Graph, week: str) -> dict:
    rng = random.Random(f"bullseye:{week}")
    puzzles = [make_puzzle(g, lv, rng) for lv in LEVELS]
    from .themes import make_specials, themes_for_week
    for t in themes_for_week(week):  # extra tabs, on top of the regular three
        puzzles += make_specials(g, t, week)
    return {"week": week, "puzzles": puzzles}


def show(p: dict, g: Graph) -> None:
    sol = p["solution"]
    label = p.get('tab') or p['level'].upper()
    print(f"\n=== {label}  {p['start']}  ->  {p['end']}  ({len(p['words'])} words)")
    print("   board:", "  ".join(p["words"]))
    print("   chain:", p["start"], " ".join(f"-{x[2]}{'(' + x[3] + ')' if len(x) > 3 else ''}-> {x[1]}" for x in sol))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", default=week_id(dt.date.today()))
    ap.add_argument("--out", type=Path, help="directory to write <week>.json into")
    args = ap.parse_args()

    g = Graph(load_vocab())
    week = generate_week(g, args.week)
    for p in week["puzzles"]:
        show(p, g)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        f = args.out / f"{args.week}.json"
        f.write_text(json.dumps(week, indent=1))
        weeks = sorted((p.stem for p in args.out.glob("*-W*.json")), reverse=True)
        (args.out / "index.json").write_text(json.dumps({"weeks": weeks}))
        print(f"\nwrote {f} (+ index.json, {len(weeks)} weeks)")


if __name__ == "__main__":
    main()
