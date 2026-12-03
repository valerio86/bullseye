"""Build data/themes/<id>.json from a compact spec in data/themes/src/<id>.py.

    python -m bullseye.themespec data/themes/src/tolkien.py [...]

Spec: ID TITLE SUBTITLE TAB, DATE and/or WEEKS, PEOPLE ("Key" or "key=Display",
underscores become spaces), TERMS, DEEP, GROUPS {name: "a b c"}, LINKS ("a: b c" lines
meaning a-b and a-c), optional EASY/HARD variant overrides. Deletes the theme cache."""
import json, runpy, sys
from pathlib import Path
REPO = Path(__file__).resolve().parent.parent
EASY = dict(id="easy", words=12, min_theme_share=0.5, min_people=2, min_deep=0, deep=False,
            general_min_known=1.645, max_off_run=2)
# Hard: 0.6 share and runs of 2 general words. Stricter (0.75, runs of 1) left so few
# valid boards that Freud hard repeated the same two chains every year.
HARD = dict(id="hard", words=24, min_theme_share=0.6, min_people=4, min_deep=6, deep=True,
            general_min_known=0.84, max_off_run=2)

def words(s):
    return s.split()

for spec_file in sys.argv[1:]:
    s = runpy.run_path(spec_file)
    display = dict(x.split("=") if "=" in x else (x.lower(), x) for x in s["PEOPLE"].split())
    display = {k.lower(): v.replace("_", " ") for k, v in display.items()}
    links = []
    for line in filter(str.strip, s["LINKS"].splitlines()):   # "a: b c d" -> a-b, a-c, a-d
        a, rest = line.split(":")
        links += [[a.strip(), b] for b in rest.split()]
    seen, uniq = set(), []
    for a, b in links:
        k = frozenset((a, b))
        assert a != b, f"self-link {a}"
        if k not in seen:
            seen.add(k); uniq.append([a, b])
    theme = {
        "id": s["ID"], "title": s["TITLE"], "subtitle": s["SUBTITLE"],
        **({"date": s["DATE"]} if s.get("DATE") else {}),
        **({"weeks": s["WEEKS"]} if s.get("WEEKS") else {}),
        "variants": [dict(EASY, tab=s["TAB"], **s.get("EASY", {})),
                     dict(HARD, tab=s["TAB"] + " (hard)", **s.get("HARD", {}))],
        "display": display,
        "terms": sorted(set(words(s["TERMS"]))),
        "deep": sorted(set(words(s["DEEP"]))),
        "groups": {k: words(v) for k, v in s["GROUPS"].items()},
        "links": uniq,
    }
    core = set(display) | set(theme["terms"]) | {w for g in theme["groups"].values() for w in g}
    missing = set(theme["deep"]) - core
    assert not missing, f"deep words not in core: {missing}"
    from .graph import load_vocab
    stray = {w for l in uniq for w in l} - core - set(load_vocab())
    if stray:   # would appear lowercased as general words
        print(f"  WARNING link-only words not in the vocabulary: {' '.join(sorted(stray))}")
    out = REPO / "data/themes" / f"{s['ID']}.json"
    out.write_text(json.dumps(theme, indent=1, ensure_ascii=False) + "\n")
    (REPO / "data/themes" / f"{s['ID']}.cache.json").unlink(missing_ok=True)
    print(f"{out.name}: {len(display)} people/places, {len(theme['terms'])} terms, "
          f"{len(theme['deep'])} deep, {len(uniq)} links")
