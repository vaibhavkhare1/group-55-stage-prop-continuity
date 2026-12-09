"""Step 4: a valid payload constructs, an invalid one raises."""
import pytest
from pydantic import ValidationError

from src.contracts import (Actor, Intent, Provenance, ResolvedRequest, ResponseEnvelope, Scope, Status)

ACTOR = dict(user_id="U-01", role="stage_manager")


def test_valid_request_constructs():
    r = ResolvedRequest(intent="lookup_scene_props", actor=ACTOR, scope=dict(level="scene", id="S-2-2"))
    assert r.intent == Intent.LOOKUP_SCENE_PROPS and r.script_revision == "R3"


@pytest.mark.parametrize("payload", [
    dict(intent="lookup_scene_props", actor=ACTOR),                                          # no scope
    dict(intent="lookup_scene_props", actor=ACTOR, scope=dict(level="act", id="A-2")),        # wrong level
    dict(intent="log_prop_change", actor=ACTOR, scope=dict(level="scene", id="S-1-1"), prop=dict(prop_id="PR-001")),
    dict(intent="log_handoff", actor=ACTOR, scope=dict(level="scene", id="S-1-1"), prop=dict(prop_id="PR-001")),
    dict(intent="approve_request", actor=ACTOR, request_ref="AR-0001"),                       # no decision
    dict(intent="delete_everything", actor=ACTOR),                                            # unknown intent
    dict(intent="lookup_scene_props", actor=dict(user_id="U-01", role="intern"), scope=dict(level="scene", id="S-1-1")),
])
def test_invalid_requests_raise(payload):
    with pytest.raises(ValidationError):
        ResolvedRequest(**payload)


@pytest.mark.parametrize("level,bad", [("scene", "Act 2"), ("scene", "S-2"), ("act", "S-2-2"), ("production", "X")])
def test_malformed_ids_raise(level, bad):
    with pytest.raises(ValidationError):
        Scope(level=level, id=bad)


@pytest.mark.parametrize("status", [Status.REFUSED, Status.PENDING_APPROVAL, Status.FAILED])
def test_non_executed_envelope_cannot_carry_data_or_changes(status):
    with pytest.raises(ValidationError):
        ResponseEnvelope(status=status, message="x", request_id="rq_1", data={"secret": 1})
    with pytest.raises(ValidationError):
        ResponseEnvelope(status=status, message="x", request_id="rq_1", changes_applied=1)


def test_simulated_cannot_claim_applied_changes():
    with pytest.raises(ValidationError):
        ResponseEnvelope(status=Status.SIMULATED, message="x", request_id="rq_1", changes_applied=1)
