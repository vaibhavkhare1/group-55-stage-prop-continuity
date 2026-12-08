"""Check that evaluation exposes errors rather than counting them as success."""
import pytest

from src import evaluate
from tests.conftest import SM


def test_set_metrics_count_false_positives_and_missed_items():
    score = evaluate.score_sets({"expected-only", "shared"}, {"extra", "shared"})
    assert score == dict(tp=1, fp=1, fn=1, precision=.5, recall=.5, f1=.5)


def test_scenario_failure_keeps_actual_refusal_and_marks_failure(db, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "SCENARIOS", [
        ("deliberately-wrong-expectation", "Invalid scene", SM, [
            ("Any conflicts in Act 9 Scene 9?", dict(status="success")),
        ]),
    ])
    report = evaluate.evaluate_scenarios(db, tmp_path)
    assert report["passed"] == 0
    assert report["results"][0]["turns"][0]["actual"]["status"] == "refused"


def test_latency_requires_enough_samples_for_a_repeated_measurement():
    with pytest.raises(SystemExit) as exc:
        evaluate.main(["--repeats", "1"])
    assert exc.value.code == 2
