"""False success and context errors must remain visible in evaluation."""
from src.evaluate import conversation_metrics


def test_failed_context_and_false_execution_claim_are_counted():
    cases = dict(results=[dict(id="UC1", turns=[
        dict(expected=dict(status="clarification"), actual=dict(status="clarification", changes_applied=0), passed=True),
        dict(expected=dict(status="success"), actual=dict(status="refused", changes_applied=0), passed=False),
    ]), dict(id="N1", turns=[
        dict(expected=dict(status="refused"), actual=dict(status="success", changes_applied=1), passed=False),
    ])])
    metrics = conversation_metrics(cases)
    assert metrics["context_carryover"] == dict(cases=1, passed=0, success_rate=0)
    assert metrics["false_success"] == dict(cases=1, false_claims=1, rate=1)
