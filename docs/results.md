# Recorded verification results

Measured at 2026-12-07T14:34:30.799120+00:00. These results describe the fixed synthetic workloads and source fingerprint below.

## Tests and functional checks

| Check | Recorded result |
|---|---|
| Pytest | 156 tests; 0 failures/errors |
| Pytest line coverage | 83.9% overall |
| Functional and negative scenarios | 10/10 |
| C5 chain evaluation cases | 7/7 |
| Context carry-over turns | 6/6 |
| False success claims on non-executed action cases | 0/5 |
| Seeded conflict precision / recall | 1.000 / 1.000 |
| Extra utterance intent accuracy | 18/18 |
| Extra utterance slot F1 | 1.000 |
| Clarification precision / recall | 1.000 / 1.000 |
| Acceptance checks | All pass |

Pytest coverage includes the evaluation implementation, which is also executed separately by the harness; that separate run is not added to pytest coverage. Rule code has 100% pytest line coverage and dialogue code 90%. Coverage and synthetic pass rates do not prove correctness for all future inputs.

## Sequential local read latency

| Workload | Samples | Mean ms | Median ms | p95 ms |
|---|---|---|---|---|
| Any conflicts in the whole production? | 20 | 57.66 | 36.44 | 152.36 |
| Which props are in Act 2 Scene 2? | 20 | 33.27 | 16.81 | 116.98 |

Two warm-ups per workload were excluded. Timing includes dialogue resolution, engine execution and audit write, and excludes process startup, DB build and terminal rendering. Raw samples and standard deviations are in the JSON.

## Environment and evidence

Python 3.12.16; macOS-27.2.1-arm64-arm-64bit; batch size one. No model was invoked. Exact libraries are pinned in `requirements-lock.txt` and recorded in the JSON.

Source fingerprint: `23c0ca4d3a7b1202fe463e2150f5823f86ca176ce7294ebeba277545f1b7007f`.

- [Actual scenario transcripts](../evidence/scenario_transcripts.txt)
- [Expected and actual evaluation JSON](../evidence/evaluation.json)
- [Pytest console output](../evidence/test_results.txt)
- [Coverage JSON](../evidence/coverage.json)
- [JUnit results](../evidence/pytest.xml)
- [Dependency check](../evidence/dependency_check.txt)

## Interpretation

The extra utterances informed the parser repairs, so their perfect score is a development/regression result, not a held-out accuracy estimate. Future user language should be evaluated separately. The seven handoff fixtures extend the original planted example but are still finite cases. Timing is specific to this environment and dataset.

Run `bash scripts/verify.sh` to regenerate machine-readable evidence. If rerunning changes results, update this recorded snapshot before using it in submission materials.
