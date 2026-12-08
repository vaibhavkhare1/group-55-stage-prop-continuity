# Decisions (step 1: lock scope)

## Scope
* Production: Macbeth (public-domain play), one production `P-01`, 28 scenes in 5 acts, one current script revision `R3` (R1, R2 exist as superseded).
* 27 characters, 14 synthetic performers (9 of them double or triple cast), 30 props, 36 prop versions, 68 scene-prop requirements, 3 handoffs.
* Roles: stage manager, prop master, production manager (4 synthetic users).
* Conflict types in scope: C1-C5 (see README). Thresholds are rows in `business_rule` (`rules-v1`).
* All names of performers are synthetic placeholders ("Performer 01"...). No personal data.

## Source and licence
Scene structure follows the public-domain play. Scene titles are short descriptive labels written for this project.
The script text is NOT in the repository. If you load it (Phase II hook, `src/data/load_script_lines.py`),
record the edition and its licence here before committing anything derived from it.

## Decisions and deviations from the developer guide
| # | Decision | Reason |
|---|---|---|
| 1 | Gate order in code is G2 -> G1 -> G3 (guide lists G1 first) | An approval request must never be raised for a scene/prop that does not exist |
| 2 | spaCy is not used; entities are matched against names loaded from the database; an optional local model picks the intent label only | Fewer dependencies, deterministic, no model download needed to run the tests |
| 3 | Writes are applied inside a transaction, conflicts are recomputed, and the transaction is rolled back if a NEW conflict appears | G3 means "no new conflict", so pre-existing planted conflicts do not block unrelated changes |
| 4 | `refused`, `pending_approval`, `failed` envelopes cannot carry `data` or `changes_applied` (enforced by the Pydantic model) | Structural guarantee, not just a test |
| 5 | Phase I notifications are always `simulated`; if `NOTIFY_WEBHOOK_URL` is set the code only probes reachability and never posts | Handout requires simulated vs real execution to be labelled; delivery is Phase II |
| 6 | The ground-truth answers in `tests/expected.json` were worked out by hand from `seed_data.py` | Independent reference for the engine |
| 7 | Generated DB is not committed; CSV exports of the synthetic tables are | Reproducible build without carrying binaries |
| 8 | `src/engine.py` and `src/demo.py` were added at the top of `src/` | Single importable entry point; scripted demo |

## Known gaps to close before submission
* Independently collect NLU utterances before claiming generalisation. The extra V2
  evaluation set informed fixes, so its scores are development/regression results.
* The measured configuration is deterministic with Ollama disabled. A real-model
  benchmark is needed only before making claims about the optional model path.

## Version 2 decisions

* `src/dialogue/manager.py` adds session-local read context and pending clarification.
  Failed reads retain the last successful scope; completed writes cannot be replayed.
* C5 replays scene sequence then handoff ID, checks the giver and final holder,
  and treats scene endpoints as reference points after reporting a mismatch.
* `src/evaluate.py` runs all scenarios on disposable databases, records actual
  outputs, environment/source fingerprints and repeated local latency samples.
* Architecture, use cases, tests and reproduction methods are in the corresponding
  `docs/` files. Final submission/report/video work remains outside this version's changes.
