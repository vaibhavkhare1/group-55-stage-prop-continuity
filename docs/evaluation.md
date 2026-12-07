# Evaluation and reproduction

The harness measures intent/slot extraction, continuity, conversational scenarios
and local read latency on disposable seeded databases. Model fallback is off.
Notification webhooks are removed during the run and restored afterwards.

## Environment and commands

The delivered local `.venv` is configured. For a fresh setup, select Python 3.12
and run from the root:

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
cp .env.example .env
.venv/bin/python -m src.data.build_db
bash scripts/verify.sh
```

Confirm the interpreter version before creating the environment. The lock records
exact tested versions; `requirements.txt` records broad dependency intent. JSON
records Python, OS, architecture, library versions, source hashes and table
counts. No model is invoked, so model ID, quantization and inference framework
are not applicable. Batch size is one sequential request.

## Metrics and methods

| Metric | Definition and workload | Purpose |
|---|---|---|
| Intent accuracy | Correct labels / 18 fixed utterances; clarification is a label | Select the expected operation |
| Slot precision/recall/F1 | Micro exact `(case, slot, value)` pairs | Measure spurious and missing slot values |
| Conflict precision/recall | Exact `(rule, scene, prop, performer)` sets against eight manual seed references | Detect missing/extra findings; duplicates recorded separately |
| C5 regression success | Exact scene/holder results in seven chain cases | Check direct, multi-hop, wrong-giver and transfer-away behaviour |
| Scenario success | Every expected field matches on every turn in six functional/four negative cases | Check actual execution, context and recovery |
| Context carry-over | Six designated follow-up/clarification turns pass their scope/entity and outcome checks | Verify reuse without repeated information |
| False success rate | Incorrect success or nonzero applied changes / five turns expected to be refused, pending or simulated | Target zero misleading claims on this workload |
| Clarification precision/recall | Expected versus actual clarification labels in the 18 utterances | Check asking when necessary and avoiding unnecessary questions |
| Read latency | Mean, median, p95, stdev and raw samples | Measure repeatable local response time |

Latency uses two warm-ups and 20 measured requests per workload: production
continuity and scene prop lookup. `perf_counter` includes dialogue resolution,
engine execution and audit writes; startup, database build and terminal rendering
are excluded. Requests are sequential. p95 uses inclusive quantile interpolation.
Each workload starts on a fresh seed copy; audit rows accumulate during sampling.
The seed has 28 scenes, 68 prop requirements, 30 props and 36 versions.

```bash
.venv/bin/python -m src.evaluate --output evidence/evaluation.json --repeats 20
```

## Targets and interpretation

Targets are exact seeded detection, all seven C5 and ten scenario cases passing,
intent accuracy/slot F1 at least 0.90, and local read p95 below 500 ms. Each gate
is explicit in `acceptance_checks`; the harness exits nonzero if a target fails
and still saves results for diagnosis. Timing applies to the recorded local
environment and dataset rather than a production SLA.

The additional language set exposed failures in punctuation and performer
phrasing and was used to repair them. Final scores are development/regression
results, not held-out generalisation estimates. A separate member should collect
new utterances before any broader accuracy claim. Coverage measures executed
lines rather than domain correctness. A real-model test is outside this measured
deterministic configuration.

## Sources

The [assignment brief](reference/assignment-brief.pdf), pages 1-4, requires
application-appropriate metrics, reproducible measurements and actual outputs.
The seed references are in `tests/expected.json` and `seed_data.PLANTED_CONFLICTS`.
The extra labelled utterances are in `tests/evaluation_utterances.json`.
