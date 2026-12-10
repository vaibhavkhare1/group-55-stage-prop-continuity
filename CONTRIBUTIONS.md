# Contributions

Fill this in as the work is actually done. Commit IDs must come from each member's own commits;
do not fill them in before they exist. Each member must be able to run and explain their module.

| Member | Reg. No. | Module (proposed) | Main files | Challenge and resolution | Commit IDs |
|---|---|---|---|---|---|
| 1 Arun Singh Shah | 2025aa05340 | Data and seed | Wrote: `src/data/*` (schema, seed data, build, DB helper, 13 synthetic CSVs), `docs/er_diagram.md`, `docs/data_dictionary.md`, two cross-check tests in `tests/test_data.py`. Own and explain: `tests/ground_truth.sql`, `tests/expected.json`, `tests/test_ground_truth.py`, `tests/test_contracts.py` (committed in the team's initial push, `b33e26b`). | Keeping the seed deterministic while planting exactly 8 conflicts (C1-C5) next to clean control scenes, and proving the SQL ground truth is right without trusting SQL alone. Resolved with a rebuild-digest test, a test that `docs/planted_conflicts.md` matches `seed_data.PLANTED_CONFLICTS`, and a pandas re-computation of Q08, Q12 and Q19 straight from the CSVs. | `568272b`, `41021f1`, `dd1b832`, `818ee03` |
| 2 | [Reg] | Continuity engine | `src/continuity/*`, `src/engine.py` (write path), `tests/test_engine.py` | [fill] | [fill] |
| 3 | [Reg] | Governance | `src/governance/*`, gates in `src/engine.py`, `tests/test_governance.py` | [fill] | [fill] |
| 4 | [Reg] | NLU, dialogue, CLI | `src/nlu/*`, `src/dialogue/*`, `src/app/*`, `tests/test_nlu.py` | [fill] | [fill] |

`src/contracts.py` and `src/config.py` are shared; change them only by team agreement.

## AI assistance disclosure (for the technical report)

Parts of this code base (structure, seed data, rules, tests, documentation) were generated with an AI assistant
and then run and tested. Each member must read, run and be able to defend their own module. Record here the tools
used, what was generated, and what each member changed or verified.
