# Testing and execution evidence

Run from this version's root with its own `.venv`. Pytest fixtures and the
evaluation harness use isolated seeded databases, preserving interactive data.

```bash
bash scripts/verify.sh
```

This runs pytest with coverage/JUnit output, the scenario and latency evaluation,
and a dependency consistency check. Shell pipefail preserves failure exit codes.

| Requirement | Main tests | Expected behaviour |
|---|---|---|
| Seeded C1-C5 | `test_engine.py` | Exact eight identities, clean scenes and scoped results |
| C1-C4 boundaries | `test_continuity_boundaries.py` | Version tie-break, reset 4/5/6 min, quick change 2/3/4 min, consumed versus replacement |
| C5 custody | `test_handoff_chains.py` | Ordered chains accepted; wrong giver/transfer-away detected; rejected write rolled back |
| Conversation memory | `test_dialogue.py` | Scope/filter reuse, clarification, explicit override, reset, session isolation and no write replay |
| Terminal integration | `test_cli.py` | Real parser/engine, clarification answers, failure recovery, help/exit |
| Language regression | `test_nlu_regressions.py` | Sentence punctuation and casting/overlapping-role phrasing |
| Permissions and statuses | `test_governance.py` | Approval, refusal, valid fixes, simulated/failed notifications and audit |
| Data and contracts | `test_data.py`, `test_contracts.py`, `test_ground_truth.py` | Seed integrity, payload rules, 30 SQL references, planted-conflict doc matches seed, and a pandas re-computation of Q08/Q12/Q19 from the CSVs |

## Expected and actual output

`docs/use-cases.md` defines six functional and four negative scenarios. Every
turn's expected fields, actual result and pass/fail are in
`evidence/evaluation.json`; readable actual conversations are in
`evidence/scenario_transcripts.txt`. Tests also compare database state for
rollback/non-execution. Counts assume a fresh seed for each scenario.

`evidence/test_results.txt`, `pytest.xml` and `coverage.json` describe the final
test run. Check the evaluation timestamp and source fingerprint before pairing
evidence with another code version. Old evidence from the original folder was
not copied into this version.

## Manual demonstration

Run `python -m src.app`. Ask `Any conflicts in Act 3?`, `Only for the crown.`,
then `What about Act 2?`. Use `/reset`, ask `Which props are needed?`, and answer
`Act 2 Scene 2`. For C5 on a fresh practice database, check S-3-1, record
`Duncan passes the crown to Macbeth in 2.4`, then recheck the scene/production.
The global count becomes seven. Rebuild only a dedicated practice DB to reset.

## Known limitations

Dialogue supports recognised English entities and follow-up forms, with no
cross-session memory or arbitrary pronoun resolution. C2/C3 use consecutive
scene transitions. C5 uses handoff row IDs for within-scene order and cannot
verify history before the first known holder. Authorised overrides may accept
listed conflicts. Demo role selection is not authentication. Notifications are
simulated. Finite synthetic tests and coverage do not prove universal correctness.
