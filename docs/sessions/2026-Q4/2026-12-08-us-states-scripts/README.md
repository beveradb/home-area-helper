# The scripts behind the 2026-12-08 US states session

A record, not maintained tools: they are as they ran that night, with that session's scratch
paths in them (`/private/tmp/claude-502/…/scratchpad`, the worktree's path). Kept because rows in
the repo were generated from them and a later session may want to regenerate or extend them.

- `facts.json`: per state, the cities, university, ZIP code, street and over-the-line town behind
  `pipeline/hah/known_places.json`, `app/src/search.states.ts` and `STATE_EXAMPLES` in
  `app/src/examples.ts`. `apply.py` writes those three from it; `setfact.py` changes one fact.
- `floors.py`: sets a state's floors in `app/corpus/search/thresholds.json` from its scored corpus.
- `docs.py`, `table.py`: the tables in `docs/DATA.md` and `docs/ACCURACY.md`. `oa_doc.py`:
  `docs/OPENADDRESSES-US.md`.
- `build_queue.sh` (build, draw the corpus, free the merged extract), `verify.sh` (score the corpus,
  named searches, example picture), `ship.sh` and `driver.sh` (verify, then publish when clean),
  `publish.sh`, `regeo.sh` (rebuild only the search index), `fixed.sh` (after correcting a fact).
- `admin_check.py`: the check that became `validate.check_neighbours`.
