# Bullseye: handoff

An original English word-chain puzzle inspired by La Settimana Enigmistica's "Il Bersaglio".
Players link words from START to END; each link must be one of the allowed link types.
3 puzzles per week (easy/medium/hard), generated automatically.

## Rules (confirmed 2026-12-01 from https://www.konradnews.com/archives/il-bersaglio/)
Original rule: "collegare tutte le parole presenti con una catena" (link ALL the words on the board into one chain).
Links are spelling-based (remove, add or change one letter; anagrams are also used in practice) or meaning-based
(Reazione a Catena-style associations, including double-meaning puns like Trapani (city) -> trapani (drills) -> buchi (holes) and general knowledge like Mario -> Silla).
The magazine's 30-word example is in that article. A fewest-steps variant is mentioned there: candidate v2 mode.

## Design decisions
- English-native puzzles, not translations. Own name/branding; don't use the magazine's name, layout or puzzles.
- **All words used, strict on every level:** each word links only to its chain neighbours. No other pair on the board may form a valid link under any link type, so the order is unique.
- Difficulty = chain length (easy 10 / medium 20 / hard 30 words), word rarity, and the mix of link types.
- Proper nouns: hard only, chosen with regional/cultural knowledge in mind. A later "hardest" level allows obscure people and words.
- Layout: START left (top on mobile), END right (bottom on mobile), other words placed randomly without overlaps. Players draw links freely and press **Check** when the chain is complete. Each Check counts toward the score.
- Showing link types to players: parked (maybe reveal them after the solve).
- Aim for fully automatic generation; the user spot-checks the first weeks.

## Meaning-link plan (revised 2026-12-01: deterministic first, LLM last)
1. Spelling graph: done.
2. WordNet layer: done (`bullseye/meaning.py`), with synonym, opposite, phrase and compound links.
3. Association layer: ConceptNet + Numberbatch done (`bullseye/assoc.py`). **SWOW: not used.** The user decided its terms (scientific/non-commercial research use) don't fit. If phrase/compound strength is needed later, try Wiktionary etymology data (CC BY-SA; e.g. kaikki.org extracts, where compounds are marked explicitly) or Google Books n-grams (CC BY).
4. LLM: optional final judge per puzzle, or drop it if the gap holds up.

**Confidence tiers.** Every meaning link is *strong* (allowed in a chain) or *weak* (noisy; only forbids two words from sharing a board unless they're neighbours). A false weak link just costs a word pairing. Rule of thumb: links in a chain should be strong, and all other pairs on a board well below the cutoff.

Puns should come for free when a word links out through two meanings (seal: ocean / envelope). Later we could favour them explicitly using WordNet sense tags.

## Licenses / data (never commit or publish data/raw or derived data/*.json)
- SWOW-EN18: not used (the user's call: research-use-only terms).
- Word prevalence norms (Brysbaert, Mandera, McCormick & Keuleers 2019, Behavior Research Methods 51:467-479, doi 10.3758/s13428-018-1077-9): Springer supplementary file ESM2, no explicit license. The user decided to **use it internally only**: filter words, credit the paper, never commit or publish the data. Stored at data/raw/prevalence/ (xlsx + converted prevalence.tsv).
- ConceptNet 5.7 assertions and Numberbatch 19.08: CC BY-SA 4.0. Credit them on the site. Raw files are in data/raw/conceptnet/. `en_single.tsv` is extracted from the assertions (English single-word edges, ~2.2M; the extraction is an awk one-liner, ~2.5 min).
- WordNet (Princeton license) and wordfreq (MIT/CC BY-SA): credit them.

## Status
- `bullseye/graph.py`: vocabulary (~15.8k words) and spelling links. Loads meaning links into `adj` (strong) / `weak`, using assoc.py when the ConceptNet data is present and falling back to WordNet only. `g.linked(a, b)` = strong or weak.
- `bullseye/meaning.py`: WordNet synonym/opposite/phrase/compound links, cached in data/meaning.json.
- `bullseye/assoc.py`: re-grades the WordNet links with the Numberbatch score (synonym < 0.20 → weak; phrase needs a ConceptNet edge or score ≥ 0.20) and adds `assoc` links. Strong = a meaningful ConceptNet relation + score ≥ 0.40 + not word forms of each other. Weak = any ConceptNet edge, or score ≥ 0.35 from all pairs (one blocked matrix multiply). Cached in data/assoc.json; **delete the cache files after changing filters**.
- Graph: ~57.6k strong links, ~397k weak.
- Embeddings don't measure "goes together" (bookmark, ashtray, redwood all score ~0), so compounds and phrases need SWOW or collocation data.
- `bullseye/generate.py`: strict all-words chain. Levels 10/20/30 words with a minimum of 3/7/10 meaning links. No type above ~35%, at most 3 in a row.
- 52 weeks verified (1.5s). Mix: assoc 31%, change 29%, addrem 13%, phrase 13%, synonym 6%, anagram 4%, compound 2%, opposite 1%.
- Good examples: believe→conceive→womb (pun), heat→coldness→winter→winner→wiener→frank, port→wine→sauce→dish→meal→lunch→launch.
- Familiarity: `g.known[w]` = probit of the share of people who know the word, the lower of the US and UK scores (needs both). Levels require 2.05 (~98%) / 1.645 (~95%) / 1.28 (~90%). This drops marcel, gam, mot, dyad, insofar and names (matt, oreo, ira, brit aren't in the norms).
- Sensitive topics: data/sensitive.txt (starter list, edit freely). The words are kept off boards but stay in the graph, so their links still count for the strict check. `g.playable(w, max_rank, min_known)` combines all of this.
- 52 weeks verified (3.8s). Mix: assoc 32%, change 29%, phrase 14%, addrem 12%, synonym 5%, anagram/compound/opposite 2-3%.

## Web (first playable, 2026-12-01)
- `web/index.html`: one static page that loads `web/puzzles/index.json` + `<week>.json` (the generator writes both with `--out web/puzzles`). Ready for GitHub Pages.
- Private playtest copy: https://claude.ai/artifact/WsoJUtzrCytY2TnR1wruSv. Republish by publishing web/index.html with the puzzles/*.json files.
- v3 interaction (the user's idea, 2026-12-01): no free-floating lines. Words snap together into **pieces** (rows of chips joined by short connectors). The board has a start lane at the top, then pieces, loose words, and the target lane at the bottom (right-aligned, the end chip drawn as a bullseye). Tap a word, then another, to join them. Only the ends of a piece can join, which enforces the two-links rule without errors. Tap a connector to split. Joining start to end while words are left over is blocked. Chips glide into place (FLIP animation, off for reduced motion).
- Check is enabled when everything is one piece; wrong connectors turn red and dashed; score = number of checks. Undo keeps a history of piece states. "Show answer" gives up.
- v1 (random scatter + SVG lines) was dropped: lines crossed everywhere (see the user's screenshot 2026-12-01).
- Progress is saved in localStorage (`bullseye-v2` key) and the hot snapshot.
- Not visually verified by Claude. The user is playtesting.

## Themed specials (started 2026-12-01)
- Extra 4th tab, **on top of** easy/medium/hard (the user's call), only in weeks whose ISO week contains the theme's date. The tab shows the theme title (gold when selected).
- `data/themes/<id>.json`, written by Claude in-session: `terms` (core vocabulary), `display` (people/places with capitalisation, weighted up; `min_people` required), `groups` (all pairs weak: two Greek letters never share a board unless neighbours), and `links` (curated meaning links: Fibonacci–rabbit, Zeno–tortoise).
- `bullseye/themes.py`: ThemeGraph overlays the graph. Theme words get spelling links to the whole vocabulary (ruler–Euler, pi–pie). ConceptNet and embedding similarity give weak links to general words. **Between two core theme words only strong links and groups count** ("both are maths" is a given on a themed board), otherwise no dense theme board is possible. The search is a randomised backtracking DFS (random walks dead-end because theme words have few neighbours): 22 words, ≥60% core, ≥2 people, ≤2 off-theme words in a row, general words known by ~80%.
- Variants: a theme can define `variants` (separate tabs). `freud` has **Freud** (12 words, famous material only, general words known by 95%) and **Freud (hard)** (24 words, ≥75% Freudian, ≥4 people, ≥6 `deep` words such as Fliess, Gradiva, cathexis or Leonardo's vulture/kite, ≤1 off-theme word in a row). The `deep` list marks hard-only words. Puzzle level ids are `special:<theme>[:<variant>]` with a `tab` label.
- Groups must be *tight* categories (Greek letters, id/ego/superego). Broad ones like "mathematicians" or "analysts" were removed: on a themed board they're a given, and they made ≥3 people impossible.
- `math` also has easy/hard variants: Pi Day (12) and Pi Day (hard): 22 words, ≥65% theme, ≥3 people, ≥5 deep, ≤2 off-theme in a row. Deep cuts added: Hilbert's hotel, Riemann, Gödel, Erdős and coffee, Noether's ring.
- Done: `math` (Pi Day, 03-14) and `freud` (Freud's Birthday, 05-06: specifically Freudian (ideas, cases, circle, myths, Vienna) per the user; sexual and drug material left out). Preview weeks 2027-W10 (Pi Day) and 2027-W18 (Freud) are published (the page marks future weeks "preview" and defaults to the current week).
- Next themes discussed: psychology (May 6, Freud), Christmas, Halloween, Valentine's, Darwin Day, and job themes (nursing, law, chefs, programmers).

## Sharing: invite-only via Firebase (the user chose this over unlisted Pages or Cloudflare Access, 2026-12-01)
- The page shell is on GitHub Pages (`.github/workflows/pages.yml` deploys `web/`). **Puzzles are never in the repo** (`web/puzzles/` is gitignored); they live in Firestore.
- `web/firebase-config.js` sets `window.BULLSEYE_CLOUD` (public web config; `null` = local playtest mode). When set, the page shows a Google sign-in gate (`web/cloud.js`, Firebase JS SDK 10.12.2 from gstatic, same as Iron Ledger) and reads puzzles from Firestore.
- Sign-in: Google, or **email + password** for any address (Email/Password provider on). Password accounts get a verification email and must click it ("I've verified, continue" refreshes the token), because the rules require email_verified. Forgot-password sends a reset email. The passwordless email-link option was dropped: the console asked for extra setup and the user skipped it.
- `firestore.rules`: `members/{email}` is the invite list. Only invited, verified emails can read `meta/index` and `weeks/{week}`, and a week only from its `opens` time (Monday 00:00 New York). `results/{week_level}/players/{uid}` is written by players on solve or give-up (name, checks, solved, gaveUp) for a future leaderboard.
- `python -m bullseye.cloud upload FIRST [LAST]` generates and uploads weeks plus `meta/index`. `python -m bullseye.cloud members add|remove|list`. Needs a service-account key at ~/.config/bullseye/service-account.json (outside the repo).
- **Live 2026-12-01:** https://valerio86.github.io/bullseye/ (public repo github.com/valerio86/bullseye, Pages via Actions). First member: the user's own Google account. Friends are added with `python -m bullseye.cloud members add <email>`.
- The playtest artifact must be published with `web/playtest/firebase-config.js` mapped to `firebase-config.js` (the real config would make the sandboxed artifact try Firebase).
- Done 2026-12-01: project `bullseye-33a2c`, web config in `web/firebase-config.js`, admin key at ~/.config/bullseye/service-account.json, weeks 2026-W46..2027-W52 uploaded. The setup steps were: create the Firebase project, enable Google sign-in, create Firestore, paste the rules, add authorized domain `valerio86.github.io`, copy the web config, and generate the service-account key.

## Next
0. Phrase/compound familiarity: done 2026-12-01 by **Claude rating in-session** (the user preferred "AI rates the script's output" over a script calling an API). `data/phrase_rejects.txt` holds 2,982 rejected phrases/compounds (obscure/technical, false compound splits like restore = rest+ore, and sensitive ones). assoc.py demotes those to weak. The embedding-score filter on phrases was removed: it hid good ones like "fire station". **When the vocabulary or filters change, new strong phrases/compounds appear unreviewed.** List them (forms in `g.form` with both words playable on Hard, minus already-reviewed ones) and review them the same way.
   Phrase/compound links keep their written form (5th field). The puzzle solution carries it as a 4th element, and the answer list shows it ("go together: aerial ladder").
1. Playtest and tune: phrase quality (stiff WordNet phrases), weak synonyms (par–equality), and whether 30 words is fun on Hard.
1b. Proper nouns for Hard/"hardest" (ConceptNet dbpedia relations + Wikipedia pageviews?), and puns favoured explicitly.
2. Optional LLM judge per puzzle (words seen so far that need catching: oreo, matt, auld, lea, are, grey/gray, litre/liter, brit, dong, lah).
3. Web UI: first version done (see above). Next: playtest feedback, then a GitHub repo + Pages + a weekly generation job. Note: shipping `links`/`solution` in the JSON exposes answers in devtools. Hash them later if anyone cares.
4. Tune difficulty by playtesting (decoy counts, rank caps).
5. v2 ideas: fewest-steps variant, "hardest" level.
6. Before a public launch: trademark search on the name "Bullseye".
