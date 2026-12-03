# Bullseye: handoff

An original English weekly word-chain puzzle, inspired by La Settimana Enigmistica's "Il Bersaglio".
Players link **every** word on the board into one chain, from the start word to the bullseye.
Each week has Easy / Medium / Hard puzzles, plus themed specials (Easy + Hard) in some weeks.

- **Live (invite-only):** https://valerio86.github.io/bullseye/
- **Repo (public):** https://github.com/valerio86/bullseye. It holds code, theme files and the page shell. **Never puzzles, datasets or keys.**
- **Private playtest copy:** https://claude.ai/artifact/WsoJUtzrCytY2TnR1wruSv (reads local `web/puzzles/*.json`).
- Last updated 2026-12-03.

---

## Start here (a new session)

```bash
cd ~/Development/bullseye
.venv/bin/python -m bullseye.generate --week 2027-W18                   # print a week (incl. specials) to the terminal
.venv/bin/python -m bullseye.generate --week 2027-W18 --out web/puzzles # write JSON for the playtest copy
.venv/bin/python -m bullseye.cloud upload 2028-W01 2028-W52             # generate + upload weeks to Firebase
.venv/bin/python -m bullseye.cloud members add friend@example.com       # invite (also: remove, list)
.venv/bin/python -m bullseye.themes calendar 2027                       # which weeks have specials, and the gaps
.venv/bin/python -m bullseye.themes check freud                         # generate a theme 50x: failures, orphans, coverage
```

- Python venv is `.venv/` (Python 3.15). It vanished once (2026-12-03); rebuild with `python3.15 -m venv .venv && .venv/bin/pip install -r requirements.txt`, then `nltk.download('wordnet')`. `requirements.txt` covers wordfreq, nltk (+ WordNet data), numpy, openpyxl, firebase-admin.
- Local-only data (gitignored, needed to generate): `data/raw/conceptnet/` (ConceptNet assertions → `en_single.tsv`, Numberbatch), `data/raw/prevalence/` (Brysbaert norms → `prevalence.tsv`).
- Caches, rebuilt automatically when deleted: `data/vocab.json`, `data/meaning.json`, `data/assoc.json`, `data/themes/*.cache.json`. **Delete the relevant cache after changing filters or a theme file.** Theme caches must be deleted after editing the theme's JSON.
- Admin key for uploads: `~/.config/bullseye/service-account.json` (outside the repo; Firebase project `bullseye-33a2c`).
- Git identity is set per-repo to the GitHub noreply address. Pushing changes under `web/**` to `main` redeploys Pages.
- Publishing the playtest artifact: map `web/playtest/firebase-config.js` → `firebase-config.js` (the real config would make the sandboxed artifact try Firebase), plus the `puzzles/*.json` files.

---

## Rules of the game

- From the original (https://www.konradnews.com/archives/il-bersaglio/): "collegare tutte le parole presenti con una catena". Its 30-word example mixes letter changes, anagrams, puns on double meanings (Trapani → drills → holes) and general knowledge (Mario → Silla). A fewest-steps variant exists there too (possible v2 mode).
- **Ours:** link all words into one chain from START to END. **Strict:** each word links *only* to its two chain neighbours, so no other pair on the board may be a valid link, and the order is unique.
- **Link types:**
  - **Spelling (exact):** change a letter, add/remove a letter, anagram.
  - **Meaning:** synonym, opposite, phrase ("fire station"), compound ("firefly"), related (ConceptNet), plus curated theme links.
- **UI:**
  - Words snap together into pieces; only the ends of a piece can join (this enforces the two-links rule without error messages). Tap a connector to split.
  - **Check** is enabled when everything is one piece. Wrong links turn red; score = number of checks. "Show answer" gives up.
  - After solving, the chain is listed with each link's type and wording ("go together: *fire station*").

---

## How it works

**Vocabulary and graph** (`bullseye/graph.py`)
- ~15.8k words: wordfreq ∩ exact lowercase WordNet lemmas, minus inflections, spelling variants, abbreviations, blocklist.
- Familiarity: `g.known[w]` = probit of the share of people who know the word, the **lower of US and UK** (Brysbaert norms).
- `g.playable(w, max_rank, min_known)` also excludes `data/sensitive.txt`. Sensitive words stay in the graph, so their links still count for the strict check.
- **Two confidence tiers:**
  - **strong** (`g.adj`): allowed in chains.
  - **weak** (`g.weak`): never in chains, but forbid two words from sharing a board unless they're neighbours.
  - `g.linked(a, b)` = strong or weak.

**Meaning layers**
- `meaning.py` (WordNet):
  - Synonyms are strong when the shared sense is a top-2 sense of both words across all parts of speech.
  - Opposites.
  - Two-word phrases.
  - Compounds: strong when the word's definition mentions a part.
- `assoc.py`:
  - Synonyms with embedding score < 0.20 → weak.
  - Phrases/compounds listed in `data/phrase_rejects.txt` → weak.
  - ConceptNet links: strong with a meaningful relation, Numberbatch score ≥ 0.40, and not word forms of each other.
  - Weak = any ConceptNet edge, or embedding score ≥ 0.35 (all pairs).
- `data/phrase_rejects.txt`: 2,982 phrases/compounds **judged by Claude in-session** as obscure, technical, false splits (restore = rest + ore) or sensitive. When the vocabulary or filters change, new unreviewed strong phrases can appear: list `g.form` entries with both words playable on Hard, minus already-reviewed ones, and review them the same way.

**Regular puzzles** (`generate.py`)
- Levels: Easy 10 words (known ≥ ~98%), Medium 20 (≥ ~95%), Hard 30 (≥ ~90%).
- Minimum meaning links: 3 / 7 / 10.
- No link type above ~35% of a chain, at most 3 in a row.
- Seeded per ISO week, so it's deterministic.
- Mix ≈ assoc 32%, change 29%, phrase 16%, addrem 11%, synonym 5%, others small.

**Themed specials** (`themes.py`, `data/themes/<id>.json`)
- Extra tabs **on top of** the regular three, in the ISO week containing the theme's date. The page shows them in gold.
- **Calendar** (`schedule()` in `themes.py`). `date` is one spec or a list of them:
  - `"03-14"`: a fixed day.
  - `"4th Thu Nov"` or `"last Mon May"`: the nth or last weekday of a month.
  - `"easter"`, `"easter-47"`: Western Easter, plus or minus days.
  - `"lunar-new-year"`: from a table covering 2025–2035, **to be extended after that**.
  - `"weeks": ["2027-W33"]` also places a theme (dated or not) in given ISO weeks.
- **Several themes in one week: all of them are shown** (the user's call, 2026-12-03). Each gets its own Easy + Hard tabs, ordered by date; no priority field. Seven tabs fit on one row on desktop and wrap to two on a phone (checked).
- A theme file is **written by Claude in-session**, as a compact spec in `data/themes/src/<id>.py` built with `python -m bullseye.themespec data/themes/src/<id>.py` (writes `<id>.json`, deletes its cache). Then `python -m bullseye.themes check <id>`. Links may use general words as bridges, but **only words in the vocabulary**: others would show lowercased (check `load_vocab()`). The JSON fields:
  - `terms`: core vocabulary.
  - `display`: people/places, with capitalisation; weighted up, and `min_people` of them are required.
  - `deep`: hard-only words.
  - `groups`: tight categories, every pair weak, e.g. Greek letters or id/ego/superego. **Never broad ones like "mathematicians"**: on a themed board those are a given, and they make multi-person chains impossible.
  - `links`: curated meaning links, e.g. Fibonacci–rabbit or Leonardo–vulture.
  - `variants`: separate tabs, each with its own size, theme share, people/deep minimums, familiarity bar and off-theme run.
- **Between two core theme words only strong links and groups count** (broad "both are maths" similarity doesn't). Theme words get spelling links to the whole vocabulary (ruler–Euler).
- Search is a randomised backtracking DFS, because theme words have few neighbours and random walks dead-end.
- Puzzle level ids are `special:<theme>:<variant>`, with a `tab` label.
- **Done (8 themes):** all of January (Tolkien, Sherlock, Franklin, Pooh, Burns Night, Mozart) added 2026-12-03, uploaded, passing 50/50. `themespec` now warns about link-only words outside the vocabulary and skips duplicate links. Older two:
  - `math`: Pi Day, 03-14. Easy is 12 words, school maths and famous names. Hard is 22 words, with deep cuts like Galois, Noether's ring, Hilbert's hotel, Gödel and Erdős.
  - `freud`: Freud's Birthday, 05-06. **Specifically Freudian**, at the user's request: ideas, cases, circle, myths, Vienna. Sexual and drug material left out. Easy is 12 words; Hard is 24, with Fliess, Gradiva, Schreber, Leonardo's vulture/kite, the talking cure.

**Invite-only delivery** (Firebase project `bullseye-33a2c`)
- GitHub Pages serves only the page shell (`web/`).
- `web/firebase-config.js` holds the public web config; `null` means local playtest mode.
- `web/cloud.js` (Firebase JS SDK 10.12.2 from gstatic, same as Iron Ledger) handles sign-in and reads puzzles from Firestore.
- **Sign-in:** Google, or **email + password for any address**. Password accounts must click a verification email, then "I've verified, continue". Forgot-password works. Passwordless email links were dropped: the console wanted extra setup and the user skipped it.
- **`firestore.rules`** (pasted manually in the console, so re-paste after editing):
  - `members/{email}` is the invite list.
  - Only invited, *verified* emails can read `meta/index` and `weeks/{week}`, and a week only from its `opens` time (Monday 00:00 New York).
  - `results/{week_level}/players/{uid}` stores `{name, checks, solved, gaveUp, at}`. It's written by players on solve/give-up and readable by members, ready for a leaderboard.
- **Uploaded:** weeks 2026-W46 … 2027-W52 (60 weeks).
- **Members:** the user's own Google account so far.

---

## Licenses and data

- **ConceptNet 5.7 and Numberbatch 19.08:** CC BY-SA 4.0. Credit them (done in the page footer). Raw files stay local.
- **Brysbaert et al. 2019 word prevalence norms** (Behavior Research Methods 51:467–479): no explicit license. The user decided to **use them internally only**: filter words, credit the paper, never commit or publish.
- **SWOW (Small World of Words): not used.** The user's call: research-only terms.
- **WordNet and wordfreq:** credited.
- **Name "Bullseye":** fine for friends. Before any public launch: a crowded name (ITV's *Bullseye* show and its board game, a 2026 party word game called *Bullseye*, Target's mascot). No blocking US game registration was found in a first pass. A proper USPTO/UKIPO/EUIPO search, or a more distinctive name, is needed first.

---

## User preferences learned

- Deterministic data first. Where judgment is needed, **Claude rates or writes in-session** (phrase rejects, theme files) rather than a script calling an LLM API.
- Specials come *in addition* to the regular levels, as **Easy + Hard pairs**, and specialised: one person or tradition, not a whole field (e.g. Freud rather than psychology).
- The user likes to play before big design changes, so ship previews (future weeks show as "(preview)" in the local copy).

---

## To do (in priority order)

### 1. NEW FEATURE: a special pair (Easy + Hard) in as many weeks as possible
Goal: most weeks of 2027 (ideally all 52) get a themed Easy/Hard pair, like Pi Day and Freud. Today only 2 of 52 weeks have one.

**Steps**
1. ~~Calendar support~~ **done 2026-12-03**: variable dates, `weeks` placement, several themes per week (see "Themed specials" above).
2. ~~Tooling~~ **done 2026-12-03**: `themes calendar <year>` and `themes check <id> [-n 50]` (failures, orphans, unplayable words, people used, never-used words). Both existing themes pass 50/50.
3. **Write themes** (next). The full plan (64 themes, all 52 weeks of 2027 covered; the user approved filling gaps with these 2026-12-03). ✓ = written:
   | Month | Themes (date rule) |
   |---|---|
   | Jan | Tolkien ✓ 01-03 · Sherlock Holmes ✓ 01-06 · Benjamin Franklin ✓ 01-17 · Winnie-the-Pooh / A. A. Milne ✓ 01-18 (books only, nothing Disney) · Burns Night ✓ 01-25 · Mozart ✓ 01-27 |
   | Feb | Groundhog Day 02-02 · Lunar New Year · Dickens 02-07 · Darwin 02-12 · Super Bowl 2nd Sun Feb · Valentine's 02-14 · Galileo 02-15 · Hollywood & the Oscars 02-25 |
   | Mar | Dr. Seuss 03-02 · Pi Day ✓ · St Patrick's 03-17 · Easter · Van Gogh 03-30 |
   | Apr | Golf / the Masters 2nd Sun Apr · da Vinci 04-15 · Earth Day 04-22 · Shakespeare 04-23 |
   | Apr–May | Jazz (International Jazz Day) 04-30 · Star Wars Day 05-04 · Freud ✓ · Nursing / Nightingale 05-12 · Gardening / Chelsea 3rd Tue May · Towel Day 05-25 |
   | Jun | Spelling bee 1st Thu Jun · Wizard of Oz / Garland 06-10 · Bloomsday 06-16 · Turing 06-23 |
   | Jul | Independence Day 07-04 · Tesla 07-10 · Bastille Day 07-14 · Moon landing 07-20 · The Olympics 07-27 |
   | Aug | Sharks & the ocean 08-05 · Hitchcock 08-13 · The Beatles (Hamburg debut) 08-17 · Pompeii & Vesuvius 08-24 |
   | Sep | Back to school 09-01 · Chefs (Labor Day) 1st Mon Sep · Agatha Christie 09-15 · Talk Like a Pirate 09-19 · Autumn & harvest 09-23 |
   | Oct | Coffee 10-01 · Edgar Allan Poe 10-07 · Programmers / Ada Lovelace Day 2nd Tue Oct · Mole Day 10-23 · Picasso 10-25 · Halloween 10-31 |
   | Nov | Guy Fawkes 11-05 · Marie Curie 11-07 · Chess 11-10 · Law & the courtroom 11-17 · Thanksgiving 4th Thu Nov |
   | Dec | Baking 12-01 · The Nobel Prizes 12-10 · Beethoven 12-16 · Jane Austen 12-16 · Christmas 12-25 · New Year's Eve 12-31 |
   - Max 3 themes in a week (W05, W06 in 2027). In 2028 fixed dates drift and 7 weeks go empty (W02, W10, W12, W17, W26, W42, W51): top up with `weeks` before uploading 2028.
   - Upload each new theme's week right after writing it, while the week is still unopened.
   - **Hard settings changed 2026-12-03:** theme share 0.75 → 0.6 and off-theme runs 1 → 2 (all four themes and the `themespec` default). Under the strict rule the old settings left so few valid boards that Freud hard was the same two chains every year (63 distinct words in 50 samples, now 279). A hub-degree penalty in the search was tried and didn't help (reverted). Some favourites remain (Beren/beret ~35/50, Bell ~37/50); acceptable for a once-a-year puzzle.
   - Horse racing was dropped from the plan (the user finds it controversial); Jazz Day took its week. (Claude, in-session, ~150–250 entries each, with `deep` and the two variants), checking each with `check`. Candidate list, by date (keep it specialised and US+UK-fair):
   - **Jan:** Tolkien (01-03), Sherlock Holmes (01-06), Mozart (01-27), Burns Night (01-25).
   - **Feb:** Groundhog Day (02-02), Dickens (02-07), Darwin (02-12), Valentine's (02-14), Galileo (02-15).
   - **Mar:** Pi Day ✓ (03-14), St Patrick's (03-17), Van Gogh (03-30).
   - **Apr:** da Vinci (04-15), Earth Day (04-22), Shakespeare (04-23).
   - **May:** Star Wars Day (05-04), Freud ✓ (05-06), Towel Day / Douglas Adams (05-25).
   - **Jun:** Bloomsday / Joyce (06-16), Turing (06-23).
   - **Jul:** Independence Day (07-04), Tesla (07-10), Bastille Day (07-14), Moon landing (07-20).
   - **Aug:** Hitchcock (08-13).
   - **Sep:** Agatha Christie (09-15), Talk Like a Pirate Day (09-19).
   - **Oct:** Coffee Day (10-01), Mole Day / chemistry (10-23), Picasso (10-25), Halloween (10-31).
   - **Nov:** Guy Fawkes (11-05), Marie Curie (11-07), Thanksgiving (variable).
   - **Dec:** Beethoven / Jane Austen (12-16), Christmas (12-25).
   - **Undated, to fill gaps:** job themes (nursing, law, chefs, programmers), the Beatles, chess, the Olympics, the Oscars, Eurovision.
4. **Same content rules as the existing themes:** no sexual or drug material (respect `data/sensitive.txt`); tight groups only; display names for proper nouns; the Easy variant keeps general words known by ≥95%.
5. **Re-upload only weeks that haven't opened yet** (`bullseye.cloud upload <first future week> 2027-W52`). Changing an open week would reset players' progress for it.

### 2. Confirm sign-in end to end, then invite friends
- The user should test both Google and email/password (with an iCloud or work address: create account → verify → land on puzzles). Claude has never seen the sign-in screens; they're untested visually.
- Optional: Firebase console → Authentication → Templates: sender name "Bullseye" and friendlier email text.
- Then: `bullseye.cloud members add …` for each friend (the exact email they'll sign in with).

### 3. Social features
- **Share button:** spoiler-free result text, e.g. `Bullseye · Week 49 · Hard 🎯 2 checks`.
- **Friends leaderboard** per week/level, from `results/…/players` (already being written). Members can read it under the current rules.

### 4. Content quality and tuning (from playtests)
- **Prune odd WordNet opposites,** the same way as the phrase review (~500 opposites, review in-session). Seen so far: late–middle, forget–mind.
- **Is Hard (30 words) fun or a slog?** Adjust lengths or familiarity bars.
- **Remaining weak spots:** loose synonyms (par–equality), occasional stiff phrases, bland near-identical spelling steps (hilly → chilly).
- **Puns:** favour links where a word switches meaning (seal: animal / envelope) using WordNet senses.

### 5. Operations
- Puzzles are uploaded through **2027-W52**. Upload 2028 before then.
- Answers are readable by members (in Firestore and devtools). That's fine among friends; obscure them if that ever matters.

### 6. Later / v2
- Fewest-steps variant (from the original magazine).
- A "hardest" level with obscure people and words.
- Rename before any public launch (see Licenses).
