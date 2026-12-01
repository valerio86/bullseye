# Bullseye

A weekly word-chain puzzle, inspired by the Italian puzzle magazine classic "Il Bersaglio": link every word on the board into one chain, from the start word to the bullseye. Links are spelling changes (change, add or remove a letter, anagram) or connections in meaning (synonyms, opposites, phrases, compounds, associations). Each week has easy, medium and hard puzzles, plus occasional themed specials (Pi Day, Freud's birthday).

The site is invite-only: the page in `web/` is public, but puzzles are served from Firebase only to invited players (`firestore.rules`). Puzzles are never committed.

- `bullseye/`: the generator (word graph, meaning links, themes) and `cloud.py`, the admin uploader.
- `data/themes/`: hand-written theme vocabularies and links. `data/phrase_rejects.txt`: phrases judged too obscure for chains.
- `HANDOFF.md`: design decisions and current state.

Built with WordNet, ConceptNet and Numberbatch (CC BY-SA 4.0), wordfreq, and word prevalence norms by Brysbaert, Mandera, McCormick & Keuleers (2019). Third-party datasets are used locally and not redistributed.
