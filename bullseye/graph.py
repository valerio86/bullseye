"""Vocabulary and word graph.

Vocabulary: wordfreq's frequency-ranked English list, kept only if the word is
an exact lowercase WordNet lemma (drops proper nouns, abbreviations and
inflected forms like "cats"/"ran"), 3-8 letters, and not blocklisted.

Spelling links (exact, always strong; mutually exclusive):
  change  - same length, exactly one letter differs        (cat - cot)
  anagram - same letters rearranged                          (lion - loin)
  addrem  - one letter added/removed anywhere                (see - seed)

Meaning links (synonym/opposite/phrase/compound from meaning.py; assoc from
assoc.py when the ConceptNet data is present) come in two
tiers: `adj` holds strong links (usable in chains); `weak` holds noisy ones
that only forbid two words from sharing a board as non-neighbours.
A pair may have both a spelling and a meaning link; the spelling one is kept.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CACHE = DATA / "vocab.json"
BLOCK_ROOTS = ("fuck", "shit", "cunt", "nigg", "piss", "wank", "bitch")
SPELLING_TYPES = ("change", "anagram", "addrem")


def _build_vocab(top_n: int = 80_000) -> list[str]:
    from nltk.corpus import wordnet as wn
    from wordfreq import top_n_list

    lemmas = {
        l.name() for s in wn.all_synsets() for l in s.lemmas() if l.name().isalpha()
    }
    blocklist = set((DATA / "blocklist.txt").read_text().split())
    blocked = lambda w: w in blocklist or any(r in w for r in BLOCK_ROOTS)
    ranked = [
        w for w in top_n_list("en", top_n)
        if 3 <= len(w) <= 8 and w.isascii() and w.isalpha() and w.islower()
        and re.search("[aeiouy]", w) and w in lemmas and not blocked(w)
    ]
    rank = {w: i for i, w in enumerate(ranked)}

    out = []
    kept_by_meaning: dict[frozenset, list[str]] = defaultdict(list)
    for w in ranked:
        # Inflections: "bars" -> "bar", "dying" -> "die", "eyes" -> "eye".
        bases = {b for p in "nvar" for b in wn._morphy(w, p)} - {w}
        if any(b in rank for b in bases):
            continue
        # Spelling variants: same WordNet senses and a near-identical spelling
        # as a more common word ("tumour"/"tumor", "theatre"/"theater").
        meaning = frozenset(s.name() for s in wn.synsets(w))
        if any(_edit_distance(w, k) <= 2 for k in kept_by_meaning[meaning]):
            continue
        kept_by_meaning[meaning].append(w)
        out.append(w)
    return out


def _edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def load_vocab() -> list[str]:
    """Frequency-ordered vocabulary (index = rank). Cached in data/vocab.json."""
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    vocab = _build_vocab()
    CACHE.write_text(json.dumps(vocab))
    return vocab


PREVALENCE = DATA / "raw" / "prevalence" / "prevalence.tsv"


def load_known() -> dict[str, float]:
    """Word familiarity: probit of the share of people who know the word
    (Brysbaert et al. 2019), the LOWER of the US and UK scores, so a word must be
    known on both sides of the Atlantic. 2.05 ~ 98%, 1.645 ~ 95%, 1.28 ~ 90%.
    Words missing from the norms (mostly names: matt, oreo, ira) are absent."""
    known = {}
    if not PREVALENCE.exists():
        return known
    with open(PREVALENCE) as f:
        next(f)
        for line in f:
            w, _pk, prev, uk, us = line.rstrip("\n").split("\t")
            vals = [float(x) for x in (uk, us) if x not in ("None", "")]
            known[w] = min(vals) if vals else float(prev)
    return known


def load_sensitive() -> set[str]:
    lines = (DATA / "sensitive.txt").read_text().splitlines()
    return {w for l in lines if not l.startswith("#") for w in l.split()}


@dataclass
class Graph:
    vocab: list[str]
    rank: dict[str, int] = field(init=False)
    meaning: bool = True
    rank: dict[str, int] = field(init=False)
    adj: dict[str, dict[str, str]] = field(init=False)   # strong: word -> {neighbour: type}
    weak: dict[str, dict[str, str]] = field(init=False)  # weak: same shape
    known: dict[str, float] = field(init=False)          # familiarity (probit)
    sensitive: set[str] = field(init=False)              # never on a board
    form: dict[frozenset, str] = field(init=False)       # "aerial ladder", "firefly"

    def __post_init__(self):
        self.rank = {w: i for i, w in enumerate(self.vocab)}
        self.known = load_known()
        self.sensitive = load_sensitive()
        self.form = {}
        self.adj = defaultdict(dict)
        self.weak = defaultdict(dict)
        words = set(self.vocab)

        def link(a, b, t, table=None):
            table = self.adj if table is None else table
            if b in self.adj[a]:
                return  # keep the first (spelling) type for a pair
            table[a][b] = t
            table[b][a] = t

        # change: bucket by wildcard pattern
        buckets = defaultdict(list)
        for w in self.vocab:
            for i in range(len(w)):
                buckets[w[:i] + "_" + w[i + 1:]].append(w)
        for group in buckets.values():
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    link(a, b, "change")

        # anagram: bucket by sorted letters
        anas = defaultdict(list)
        for w in self.vocab:
            anas["".join(sorted(w))].append(w)
        for group in anas.values():
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    link(a, b, "anagram")

        # addrem: delete each letter, look the result up
        for w in self.vocab:
            for i in range(len(w)):
                s = w[:i] + w[i + 1:]
                if s in words:
                    link(w, s, "addrem")

        if self.meaning:
            from . import assoc
            from .meaning import load_meaning_links
            loader = assoc.load_assoc_links if assoc.available() else load_meaning_links
            for a, b, t, strength, form in loader(self.vocab):
                if strength == "strong":
                    link(a, b, t)
                    if form:
                        self.form[frozenset((a, b))] = form
                elif b not in self.weak[a]:
                    link(a, b, t, self.weak)

    def playable(self, w: str, max_rank: int, min_known: float) -> bool:
        """May `w` appear on a board at this difficulty?"""
        return (self.rank[w] < max_rank and w not in self.sensitive
                and self.known.get(w, float("-inf")) >= min_known)

    def link_type(self, a: str, b: str) -> str | None:
        """Type of the strong link between a and b, if any."""
        return self.adj.get(a, {}).get(b)

    def linked(self, a: str, b: str) -> bool:
        """True if a player could reasonably see a link (strong or weak)."""
        return b in self.adj.get(a, {}) or b in self.weak.get(a, {})

    def edge_count(self, table=None) -> int:
        table = self.adj if table is None else table
        return sum(len(n) for n in table.values()) // 2
