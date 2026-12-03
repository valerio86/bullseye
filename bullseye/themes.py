"""Themed specials ("Pi Day", ...): an extra, very hard puzzle in weeks whose
ISO week contains the theme's date. Specials come on top of easy/medium/hard.

A theme file (data/themes/<id>.json, written by hand / by Claude in-session)
holds the theme vocabulary, proper nouns included, plus:
  links   - meaning links between theme words that no dataset has
            (Fibonacci - rabbit, Zeno - tortoise). Strong: usable in chains.
  groups  - sets of words a player would link to each other ("both Greek
            letters"). Every pair is a weak link, so two of them never sit on
            a board unless they're neighbours.
  display - how proper nouns are shown ("mobius" -> "Möbius"); the keys are
            the theme's people/places, weighted up and required (min_people)
  terms   - core vocabulary. Core = terms + groups + display. Words that only
            appear in links (pie, rabbit, minister) are bridges, not core.
  deep    - core words only allowed in variants with "deep": true (the hard
            version), e.g. Fliess, cathexis, Schreber.
  variants- optional list of versions shown as separate tabs, each with its
            own size, theme share, people/deep minimums, general-word
            familiarity and max run of off-theme words.

The theme overlays the normal graph:
  * theme words get spelling links (change/anagram/addrem) to the whole vocab,
    so wordplay bridges in and out of the theme (ruler - Euler, pi - pie)
  * ConceptNet edges and Numberbatch similarity >= 0.35 for theme words
    become weak links, as for regular words
Between two CORE theme words, only specific relations count as links: strong
links and groups, not broad similarity ("both are maths" is a given on a
themed board). Everything else uses the normal strong+weak rule.
Chains then mix theme words (at least `min_theme_share`) with general words
known by ~80% of people, under the same strict all-words rule.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np

from .graph import DATA, SPELLING_TYPES, Graph

THEMES = DATA / "themes"
CN_EDGES = DATA / "raw" / "conceptnet" / "en_single.tsv"
VECTORS = DATA / "raw" / "conceptnet" / "numberbatch-en-19.08.txt.gz"
WEAK_EMBED = 0.35
GENERAL_MAX_RANK = 15_000
GENERAL_MIN_KNOWN = 0.84   # probit: known by ~80%
MAX_TYPE_SHARE = 0.45
MAX_RUN = 3
MAX_OFF_THEME_RUN = 2      # at most 2 non-core words in a row


def load_themes() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(THEMES.glob("*.json"))
            if not p.name.endswith(".cache.json")]


# --- calendar -------------------------------------------------------------
# A theme's "date" is one spec, or a list of them:
#   "03-14"                fixed day
#   "4th Thu Nov"          nth weekday of a month ("last Mon May" too)
#   "easter", "easter-47"  Western Easter, plus/minus days (Shrove Tuesday)
#   "lunar-new-year"       from the table below
# "weeks": ["2027-W33", ...] also places a theme (dated or not) in given ISO weeks.
# Several themes may share a week: each gets its own tabs, ordered by date.

DOW = {d: i for i, d in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])}
MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun",
                                       "jul", "aug", "sep", "oct", "nov", "dec"])}
LUNAR_NEW_YEAR = {2025: "01-29", 2026: "02-17", 2027: "02-06", 2028: "01-26", 2029: "02-13",
                  2030: "02-03", 2031: "01-23", 2032: "02-11", 2033: "01-31", 2034: "02-19",
                  2035: "02-08"}


def easter(y: int) -> dt.date:
    """Western (Gregorian) Easter Sunday, anonymous Gregorian algorithm."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(y, month, day + 1)


def date_in_year(spec: str, y: int) -> dt.date | None:
    """The date `spec` falls on in calendar year y (None if unknown)."""
    s = spec.strip().lower()
    if s.startswith("easter"):
        return easter(y) + dt.timedelta(days=int(s[6:] or 0))
    if s == "lunar-new-year":
        md = LUNAR_NEW_YEAR.get(y)
        return date_in_year(md, y) if md else None
    parts = s.split()
    if len(parts) == 3:                       # "4th thu nov", "last mon may"
        nth, dow, mon = parts[0], DOW[parts[1][:3]], MON[parts[2][:3]]
        if nth == "last":
            last = dt.date(y + (mon == 12), mon % 12 + 1, 1) - dt.timedelta(days=1)
            return last - dt.timedelta(days=(last.weekday() - dow) % 7)
        first = dt.date(y, mon, 1)
        first += dt.timedelta(days=(dow - first.weekday()) % 7)
        day = first + dt.timedelta(weeks=int(nth.rstrip("stndrh")) - 1)
        if day.month != mon:
            raise ValueError(f"no {spec} in {y}")
        return day
    m, d = map(int, s.split("-"))
    return dt.date(y, m, d)


def theme_dates(t: dict, year: int) -> list[dt.date]:
    """The theme's dates that fall in ISO year `year` (ISO years straddle Jan 1)."""
    specs = t.get("date", [])
    out = []
    for spec in [specs] if isinstance(specs, str) else specs:
        for y in (year - 1, year, year + 1):
            day = date_in_year(spec, y)
            if day and day.isocalendar()[0] == year:
                out.append(day)
    return sorted(out)


def week_of(day: dt.date) -> str:
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"


def schedule(year: int, themes: list[dict] | None = None) -> dict[str, list[tuple[str, dict]]]:
    """ISO week -> [(when, theme)], by date; `when` is MM-DD, or "placed" for
    a `weeks` entry."""
    out: dict[str, list] = defaultdict(list)
    for t in load_themes() if themes is None else themes:
        dated = [(week_of(day), day.strftime("%m-%d")) for day in theme_dates(t, year)]
        placed = [(w, "placed") for w in t.get("weeks", []) if w.startswith(f"{year}-W")]
        for w, when in dated + placed:
            if t["id"] not in (x["id"] for _, x in out[w]):   # once per week
                out[w].append((when, t))
    for v in out.values():
        v.sort(key=lambda x: (x[0] == "placed", x[0]))
    return dict(out)


def themes_for_week(week: str) -> list[dict]:
    """Every theme in this ISO week, in date order; each becomes its own tabs."""
    return [t for _, t in schedule(int(week[:4])).get(week, [])]


def _spelling(a: str, b: str) -> str | None:
    if a == b:
        return None
    if len(a) == len(b):
        diff = sum(x != y for x, y in zip(a, b))
        if diff == 1:
            return "change"
        if sorted(a) == sorted(b):
            return "anagram"
        return None
    if abs(len(a) - len(b)) == 1:
        s, l = (a, b) if len(a) < len(b) else (b, a)
        return "addrem" if any(l[:i] + l[i + 1:] == s for i in range(len(l))) else None
    return None


class ThemeGraph:
    """The normal graph plus a theme's extra strong and weak links."""

    def __init__(self, g: Graph, theme: dict):
        self.g, self.theme = g, theme
        self.people = set(theme.get("display", {}))
        self.core = self.people | set(theme.get("terms", []))
        for grp in theme.get("groups", {}).values():
            self.core |= set(grp)
        self.deep = set(theme.get("deep", []))   # hard-variant-only words
        self.core |= self.deep
        self.words = set(self.core)          # every word the theme mentions
        for a, b in theme["links"]:
            self.words |= {a, b}
        self.adj = defaultdict(dict)   # extra strong
        self.weak = defaultdict(dict)  # extra weak
        self._build()

    def _add(self, table, a, b, t):
        if a != b and b not in table[a]:
            table[a][b] = t
            table[b][a] = t

    def _build(self):
        cache = THEMES / f"{self.theme['id']}.cache.json"
        if cache.exists():
            data = json.loads(cache.read_text())
        else:
            data = self._compute()
            cache.write_text(json.dumps(data))
        for a, b, t in data["strong"]:
            self._add(self.adj, a, b, t)
        for a, b, t in data["weak"]:
            if not self.linked(a, b):
                self._add(self.weak, a, b, t)

    def _compute(self) -> dict:
        g, T = self.g, self.words
        vocab = set(g.vocab)
        strong, weak = [], []
        # curated links first, then spelling links for theme words
        for a, b in self.theme["links"]:
            strong.append([a, b, g.link_type(a, b) or "theme"])
        everything = sorted(vocab | T)
        for a in sorted(T):
            for b in everything:
                if a < b or b not in T:
                    t = _spelling(a, b)
                    if t:
                        strong.append([a, b, t])
        # groups: every pair weak
        for grp in self.theme.get("groups", {}).values():
            for i, a in enumerate(grp):
                for b in grp[i + 1:]:
                    weak.append([a, b, "theme"])
        # ConceptNet edges touching theme words
        with open(CN_EDGES) as f:
            for line in f:
                _r, a, b, _w, _d = line.split("\t")
                if a != b and (a in T or b in T) and (a in vocab or a in T) and (b in vocab or b in T):
                    weak.append([a, b, "assoc"])
        # embedding neighbours of theme words
        names = sorted(vocab | T)
        idx = {w: i for i, w in enumerate(names)}
        m = np.zeros((len(names), 300), dtype=np.float32)
        with gzip.open(VECTORS, "rt") as f:
            next(f)
            for line in f:
                w, rest = line.split(" ", 1)
                if w in idx:
                    m[idx[w]] = np.array(rest.split(), dtype=np.float32)
        m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-9
        tl = [w for w in sorted(T) if w in idx]
        sims = m[[idx[w] for w in tl]] @ m.T
        for i, j in zip(*np.nonzero(sims >= WEAK_EMBED)):
            a, b = tl[i], names[j]
            if a != b:
                weak.append([a, b, "assoc"])
        return {"strong": strong, "weak": weak}

    # --- graph interface ---
    def neighbours(self, w: str) -> dict[str, str]:
        out = dict(self.g.adj.get(w, {}))
        out.update(self.adj.get(w, {}))
        return out

    def link_type(self, a: str, b: str) -> str | None:
        return self.adj.get(a, {}).get(b) or self.g.link_type(a, b)

    def linked(self, a: str, b: str) -> bool:
        if b in self.adj.get(a, {}) or self.g.link_type(a, b):
            return True  # any strong link, curated or from the graph
        if a in self.core and b in self.core:
            # On a themed board "both are maths" is not a link anyone expects;
            # only specific relations count: strong links (above) and groups.
            return self.weak.get(a, {}).get(b) == "theme"
        return b in self.weak.get(a, {}) or self.g.linked(a, b)

    def playable(self, w: str, v: dict) -> bool:
        """May w appear in variant v? Deep-tier words only in deep variants."""
        if w in self.words:
            if w in self.deep and not v.get("deep", True):
                return False
            return w not in self.g.sensitive
        return w in self.g.rank and self.g.playable(
            w, GENERAL_MAX_RANK, v.get("general_min_known", GENERAL_MIN_KNOWN))


def variants(theme: dict) -> list[dict]:
    """A theme may define several versions (easy / hard); else one, from its
    top-level settings."""
    if "variants" in theme:
        return theme["variants"]
    return [{"id": "", "tab": theme["title"], "words": theme.get("words", 22),
             "min_theme_share": theme.get("min_theme_share", 0.6),
             "min_people": theme.get("min_people", 2), "min_deep": 0, "deep": True,
             "general_min_known": GENERAL_MIN_KNOWN, "max_off_run": MAX_OFF_THEME_RUN}]


def _search(tg: ThemeGraph, v: dict, rng: random.Random, budget: int = 40_000) -> list[str] | None:
    """Randomised depth-first search with backtracking (theme words have few
    neighbours, so plain random walks dead-end after a few steps)."""
    n, off_run = v["words"], v.get("max_off_run", MAX_OFF_THEME_RUN)
    cap = max(MAX_RUN, round(MAX_TYPE_SHARE * (n - 1)))
    need_core = v["min_theme_share"] * n
    steps = 0
    path: list[str] = []
    types: list[str] = []
    counts: dict[str, int] = {}
    ok = lambda w: tg.playable(w, v)

    def options(cur):
        out = []
        for nb, t in tg.neighbours(cur).items():
            if nb in path or not ok(nb) or counts.get(t, 0) >= cap:
                continue
            if len(types) >= MAX_RUN and all(x == t for x in types[-MAX_RUN:]):
                continue
            if nb not in tg.core and all(p not in tg.core for p in path[-off_run:]):
                continue
            if len(path) == n - 1 and nb not in tg.core:
                continue
            if any(tg.linked(nb, p) for p in path[:-1]):
                continue
            out.append((nb, t))
        rng.shuffle(out)
        rank = lambda w: 4 if w in tg.people else 3 if w in tg.deep else 2 if w in tg.core else 1
        out.sort(key=lambda x: -rank(x[0]) + rng.random() * 1.5)
        return out

    def dfs() -> bool:
        nonlocal steps
        steps += 1
        if steps > budget:
            return False
        if len(path) == n:
            return (sum(w in tg.core for w in path) >= need_core
                    and sum(w in tg.people for w in path) >= v["min_people"]
                    and sum(w in tg.deep for w in path) >= v.get("min_deep", 0)
                    and "theme" in types)
        if sum(w in tg.core for w in path) + (n - len(path)) < need_core:
            return False
        for nb, t in options(path[-1]):
            path.append(nb); types.append(t); counts[t] = counts.get(t, 0) + 1
            if dfs():
                return True
            path.pop(); types.pop(); counts[t] -= 1
        return False

    starts = [w for w in sorted(tg.core) if ok(w) and tg.neighbours(w)]
    path.append(rng.choice(starts))
    return path if dfs() else None


def make_specials(g: Graph, theme: dict, week: str, tries: int = 400) -> list[dict]:
    """One puzzle per variant of the theme."""
    tg = ThemeGraph(g, theme)
    show = lambda w: theme.get("display", {}).get(w, w)
    out = []
    for v in variants(theme):
        rng = random.Random(f"bullseye:{week}:{theme['id']}:{v['id']}")
        for _ in range(tries):
            chain = _search(tg, v, rng)
            if chain:
                break
        else:
            raise RuntimeError(f"no {theme['id']}/{v['id']} special found in {tries} tries")
        # strict rule, re-checked over every pair on the board
        pairs = {frozenset((a, b)) for i, a in enumerate(chain) for b in chain[i + 1:] if tg.linked(a, b)}
        assert pairs == {frozenset(p) for p in zip(chain, chain[1:])}, "strict rule broken"
        words = chain[:]
        rng.shuffle(words)
        solution = []
        for a, b in zip(chain, chain[1:]):
            t = tg.link_type(a, b)
            f = g.form.get(frozenset((a, b)))
            solution.append([show(a), show(b), t] + ([f] if f else []))
        out.append({
            "level": "special:" + theme["id"] + (":" + v["id"] if v["id"] else ""),
            "theme": theme["id"],
            "tab": v["tab"],
            "title": theme["title"],
            "subtitle": theme.get("subtitle", ""),
            "start": show(chain[0]),
            "end": show(chain[-1]),
            "words": [show(w) for w in words],
            "solution": solution,
        })
    return out


# --- tooling ----------------------------------------------------------------

def _calendar(year: int) -> None:
    sched = schedule(year)
    n_weeks = dt.date(year, 12, 28).isocalendar()[1]   # 52 or 53
    weeks = [f"{year}-W{n:02d}" for n in range(1, n_weeks + 1)]
    gaps = []
    for w in weeks:
        monday = dt.date.fromisocalendar(year, int(w[-2:]), 1)
        items = sched.get(w, [])
        label = "  +  ".join(f"{t['title']} ({when})" for when, t in items)
        if not items:
            gaps.append(w)
        print(f"{w}  {monday:%d %b}  {label or '·'}")
    shared = sum(len(v) > 1 for v in sched.values())
    print(f"\n{len(weeks) - len(gaps)}/{len(weeks)} weeks have a special"
          f" ({shared} with more than one); {len(gaps)} gaps")


def _check(theme_id: str, samples: int) -> bool:
    from .graph import load_vocab
    theme = next((t for t in load_themes() if t["id"] == theme_id), None)
    if theme is None:
        raise SystemExit(f"no theme {theme_id!r} in {THEMES}")
    g = Graph(load_vocab())
    tg = ThemeGraph(g, theme)
    # seeds: the theme's real weeks over the coming years, topped up with extras
    seeds = []
    for y in range(dt.date.today().year, dt.date.today().year + 10):
        seeds += list(schedule(y, [theme]))
    seeds = (seeds + [f"check-{i}" for i in range(samples)])[:samples]
    fails, used = [], defaultdict(lambda: defaultdict(int))
    for s in seeds:
        try:
            for p in make_specials(g, theme, s):
                for w in p["words"]:
                    used[p["tab"]][w] += 1
        except (RuntimeError, AssertionError) as e:
            fails.append(f"{s}: {e}")
    show = lambda w: theme.get("display", {}).get(w, w)
    ok = True
    print(f"{theme['title']}: {len(seeds)} samples, {len(fails)} failures")
    for f in fails:
        print("  FAIL", f); ok = False
    # words unusable in any chain: not in the graph, sensitive, or no playable neighbour
    for v in variants(theme):
        dead = sorted(show(w) for w in tg.core
                      if tg.playable(w, v) and not any(tg.playable(n, v) for n in tg.neighbours(w)))
        never = sorted(show(w) for w in tg.core if tg.playable(w, v) and show(w) not in used[v["tab"]])
        unplayable = sorted(show(w) for w in tg.core if not tg.playable(w, v))
        top = sorted(used[v["tab"]].items(), key=lambda x: -x[1])[:10]
        print(f"\n[{v['tab']}]  {len(used[v['tab']])} distinct words used")
        print("  most used:", ", ".join(f"{w} {n}" for w, n in top))
        people = [show(w) for w in tg.people if tg.playable(w, v)]
        print(f"  people used: {sum(p in used[v['tab']] for p in people)}/{len(people)}")
        if dead:
            print(f"  orphans ({len(dead)}): " + ", ".join(dead))
        if unplayable and v.get("deep", True):
            print(f"  not playable ({len(unplayable)}): " + ", ".join(unplayable))
        print(f"  never used ({len(never)}): " + ", ".join(never))
    return ok and not fails


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m bullseye.themes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calendar", help="which weeks of a year have specials, and the gaps")
    c.add_argument("year", type=int)
    k = sub.add_parser("check", help="generate a theme many times and report problems")
    k.add_argument("theme")
    k.add_argument("-n", "--samples", type=int, default=50)
    args = ap.parse_args()
    if args.cmd == "calendar":
        _calendar(args.year)
    else:
        raise SystemExit(0 if _check(args.theme, args.samples) else 1)


if __name__ == "__main__":
    main()
