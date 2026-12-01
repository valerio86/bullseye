"""Association layer: ConceptNet links + Numberbatch embeddings.

Builds on the WordNet links (meaning.py) and returns the final meaning-link
list in the same [a, b, type, strength] shape, cached in data/assoc.json.

Embedding score = cosine similarity of ConceptNet Numberbatch vectors. For
reference, random word pairs: median 0.01, 99th pct 0.23, 99.9th pct 0.41.

  assoc (new type)  strong: ConceptNet has a meaningful relation AND score >= 0.40
                            AND the words aren't word forms of each other
                    weak:   ConceptNet has any relation, OR score >= 0.35 with
                            no ConceptNet edge (catches associations ConceptNet
                            doesn't list; only used to forbid board pairings)
  synonym           demoted to weak when score < 0.20 (WordNet's obscure senses:
                    "gin - noose", "mug - patsy")
  compound/opposite unchanged by the score (similarity doesn't measure
                    "goes together")
  phrase/compound   demoted to weak when listed in data/phrase_rejects.txt
                    (judged by Claude in-session: "aerial ladder" is real but
                    obscure; also false compound splits like "restore")

Data (never commit or publish; see .gitignore):
  data/raw/conceptnet/en_single.tsv        English single-word ConceptNet edges
  data/raw/conceptnet/numberbatch-en-19.08.txt.gz
ConceptNet and Numberbatch are CC BY-SA 4.0: credit them on the site.
"""

from __future__ import annotations

import gzip
import json
from collections import defaultdict

import numpy as np

from .graph import DATA
from .meaning import HUBS, load_meaning_links

RAW = DATA / "raw" / "conceptnet"
EDGES = RAW / "en_single.tsv"
VECTORS = RAW / "numberbatch-en-19.08.txt.gz"
CACHE = DATA / "assoc.json"

GOOD_RELATIONS = {
    "RelatedTo", "Synonym", "Antonym", "IsA", "AtLocation", "PartOf", "UsedFor",
    "SimilarTo", "HasA", "MadeOf", "CapableOf", "HasProperty", "Causes",
    "Entails", "MannerOf", "HasSubevent", "HasPrerequisite", "CausesDesire",
}
IGNORED_RELATIONS = {"HasContext", "ExternalURL", "dbpedia/genus"}

REJECTS = DATA / "phrase_rejects.txt"  # curated: obscure/technical phrases & compounds

STRONG_ASSOC = 0.40
WEAK_EMBED = 0.35
SYNONYM_MIN = 0.20


def _same_stem(a: str, b: str) -> bool:
    """Word-form pairs (thin/thinness, light/lighten, pretend/pretense) are
    morphology, not association: they stay weak."""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= min(len(a), len(b)) - 1 or n >= 5


def load_rejects() -> set[str]:
    if not REJECTS.exists():
        return set()
    return {l.strip() for l in REJECTS.read_text().splitlines()
            if l.strip() and not l.startswith("#")}


def available() -> bool:
    return EDGES.exists() and VECTORS.exists()


def _vectors(vocab: list[str]) -> np.ndarray:
    idx = {w: i for i, w in enumerate(vocab)}
    m = np.zeros((len(vocab), 300), dtype=np.float32)
    with gzip.open(VECTORS, "rt") as f:
        next(f)
        for line in f:
            w, rest = line.split(" ", 1)
            if w in idx:
                m[idx[w]] = np.array(rest.split(), dtype=np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-9
    return m


def _conceptnet(vocab: list[str]) -> dict[frozenset, set[str]]:
    words = set(vocab)
    rels: dict[frozenset, set[str]] = defaultdict(set)
    with open(EDGES) as f:
        for line in f:
            r, a, b, _w, _d = line.rstrip("\n").split("\t")
            if a != b and a in words and b in words and r not in IGNORED_RELATIONS:
                rels[frozenset((a, b))].add(r)
    return rels


def _build(vocab: list[str]) -> list[list]:
    idx = {w: i for i, w in enumerate(vocab)}
    hubs = set(vocab[:HUBS])
    m = _vectors(vocab)
    cos = lambda a, b: float(m[idx[a]] @ m[idx[b]])
    cn = _conceptnet(vocab)

    links: dict[frozenset, tuple[str, str]] = {}

    def add(a, b, t, strength, form=""):
        key = frozenset((a, b))
        old = links.get(key)
        if old is None or (old[1] == "weak" and strength == "strong"):
            links[key] = (t, strength, form)

    rejects = load_rejects()

    # 1. WordNet links, re-graded with the embedding score / ConceptNet.
    for a, b, t, s, form in load_meaning_links(vocab):
        if s == "strong" and t == "synonym" and cos(a, b) < SYNONYM_MIN:
            s = "weak"
        if s == "strong" and t in ("phrase", "compound") and form in rejects:
            s = "weak"
        add(a, b, t, s, form)

    # 2. ConceptNet associations.
    for key, rels in cn.items():
        a, b = sorted(key)
        if a in hubs or b in hubs:
            continue
        strong = (bool(rels & GOOD_RELATIONS) and cos(a, b) >= STRONG_ASSOC
                  and not _same_stem(a, b))
        add(a, b, "assoc", "strong" if strong else "weak")

    # 3. Embedding-only near neighbours: weak (forbid-only).
    ok = np.array([w not in hubs for w in vocab])
    for start in range(0, len(vocab), 2000):
        block = m[start:start + 2000] @ m.T
        for i, j in zip(*np.nonzero(block >= WEAK_EMBED)):
            i += start
            if i < j and ok[i] and ok[j]:
                add(vocab[i], vocab[j], "assoc", "weak")

    return sorted([*sorted(k), t, s, f] for k, (t, s, f) in links.items())


def load_assoc_links(vocab: list[str]) -> list[list]:
    """Final meaning links (WordNet + ConceptNet + embeddings). Cached."""
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    links = _build(vocab)
    CACHE.write_text(json.dumps(links))
    return links
