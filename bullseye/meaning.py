"""Meaning-based links from WordNet, in two confidence tiers.

  strong - clean enough to appear in a chain
  weak   - noisy candidates; never used in a chain, but two words joined by a
           weak link may not sit on the same board unless they're neighbours
           (so a link a player might reasonably see never contradicts the rule)

Types:
  synonym  - share a WordNet sense. strong: that sense is among the top 2
             senses of both words, across all parts of speech (drops
             "git - skunk", "cat - sick"); weak: any shared sense
  opposite - WordNet antonyms (strong)
  phrase   - two-word WordNet entries ("fire station"). strong: both parts
             common and not a technical category; weak: the rest
  (phrase and compound links keep their written form, e.g. "aerial ladder",
  so the game can show it after a solve)
  compound - word = part + part ("meatball"). strong: the word's definition
             mentions a part ("a small ball of chopped meat"); weak: any split
             into two vocabulary words (catches "firefly", and also junk like
             "pleasure = plea + sure", which only costs a forbidden pairing)
"""

from __future__ import annotations

import json
import re

from .graph import DATA

CACHE = DATA / "meaning.json"
MEANING_TYPES = ("synonym", "opposite", "phrase", "compound")

HUBS = 150  # the most frequent words ("out", "back", ...) link to everything
TECHNICAL = {
    "noun.plant", "noun.animal", "noun.body", "noun.substance", "noun.state",
    "noun.process", "noun.location", "noun.person", "noun.attribute",
    "noun.quantity", "noun.phenomenon", "noun.relation", "noun.cognition",
}
SUFFIXES = {
    "less", "ness", "ship", "hood", "like", "wise", "ward", "able", "ism", "ate",
    "ion", "age", "ing", "est", "ant", "ent", "ive", "ous", "ite", "ade", "ary",
    "ery", "ory", "ally",
}
PREFIXES = {"con", "pro", "sub", "rep", "ref", "comp", "sup", "per", "pre", "dis"}


def _build(vocab: list[str]) -> list[list]:
    from nltk.corpus import wordnet as wn

    rank = {w: i for i, w in enumerate(vocab)}
    hubs = set(vocab[:HUBS])
    ok = lambda w: w in rank and w not in hubs
    links: dict[frozenset, tuple[str, str]] = {}

    def add(a, b, t, strength, form=""):
        if a == b:
            return
        key = frozenset((a, b))
        if key not in links or (links[key][1] == "weak" and strength == "strong"):
            links[key] = (t, strength, form)

    def top_sense(name, s, k=2):
        # Among ALL the word's senses, not just this part of speech
        # (otherwise "cat" = "to vomit" counts as a main sense of the verb).
        return s in wn.synsets(name)[:k]

    for s in wn.all_synsets():
        lemmas = [l for l in s.lemmas() if ok(l.name())]
        for i, a in enumerate(lemmas):
            for b in lemmas[i + 1:]:
                strong = top_sense(a.name(), s) and top_sense(b.name(), s)
                add(a.name(), b.name(), "synonym", "strong" if strong else "weak")
            for o in a.antonyms():
                if ok(o.name()):
                    add(a.name(), o.name(), "opposite", "strong")
        for l in s.lemmas():
            parts = l.name().lower().split("_")
            if len(parts) == 2 and all(ok(p) for p in parts):
                strong = s.lexname() not in TECHNICAL and all(rank[p] < 5000 for p in parts)
                add(*parts, "phrase", "strong" if strong else "weak", " ".join(parts))

    def gloss_words(w):
        text = " ".join(s.definition() + " " + " ".join(s.examples()) for s in wn.synsets(w))
        return set(re.findall("[a-z]+", text.lower()))

    def mentions(words, part):
        stem = part[: max(4, len(part) - 1)]
        return any(x == part or (len(part) >= 4 and x.startswith(stem)) for x in words)

    for w in vocab:
        for i in range(3, len(w) - 2):
            a, b = w[:i], w[i:]
            if not (ok(a) and ok(b)):
                continue
            g = gloss_words(w)
            strong = (b not in SUFFIXES and a not in PREFIXES
                      and rank[a] < 8000 and rank[b] < 8000
                      and (mentions(g, a) or mentions(g, b)))
            add(a, b, "compound", "strong" if strong else "weak", w)

    return sorted([*sorted(k), t, s, f] for k, (t, s, f) in links.items())


def load_meaning_links(vocab: list[str]) -> list[list]:
    """[[a, b, type, "strong"|"weak", form], ...] where form is the phrase or
    compound as written ("aerial ladder", "firefly"), else "". Cached in
    data/meaning.json."""
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    links = _build(vocab)
    CACHE.write_text(json.dumps(links))
    return links
