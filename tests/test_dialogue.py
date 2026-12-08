"""Multi-turn requirements: scope reuse, clarification, reset and write isolation."""
from sqlalchemy import text

from src.contracts import Clarification, ResolvedRequest, Status
from src.data.db import get_engine
from src.dialogue.manager import DialogueManager
from src.engine import handle
from tests.conftest import PM, SM


def turn(session, text_, db):
    with get_engine(db).connect() as conn:
        result = session.resolve(text_, conn)
    if isinstance(result, Clarification):
        return result
    response = handle(result, db)
    session.remember(result, response)
    return response


def test_followup_reuses_intent_and_act(db):
    session = DialogueManager(SM)
    assert len(turn(session, "Any conflicts in Act 3?", db).findings) == 4
    result = turn(session, "Only for the crown.", db)
    assert [(f.code, f.scene, f.prop) for f in result.findings] == [("C5", "S-3-1", "PR-005")]
    assert session.last_read.scope.id == "A-3"
    assert session.last_read.prop.prop_id == "PR-005"


def test_new_scope_overrides_old_scope_and_retains_followup_filter(db):
    session = DialogueManager(SM)
    turn(session, "Any conflicts in Act 3?", db)
    turn(session, "Only for the crown.", db)
    result = turn(session, "What about Act 2?", db)
    assert result.status == Status.SUCCESS and result.findings == []
    assert session.last_read.scope.id == "A-2"
    assert session.last_read.prop.prop_id == "PR-005"
    result = turn(session, "all props", db)
    assert session.last_read.prop is None and len(result.findings) == 1


def test_scene_clarification_reuses_original_lookup(db):
    session = DialogueManager(SM)
    assert isinstance(turn(session, "Which props are needed?", db), Clarification)
    result = turn(session, "Act 2 Scene 2", db)
    assert result.status == Status.SUCCESS and len(result.data["props"]) == 4
    result = turn(session, "What about Act 4 Scene 2?", db)
    assert result.data["props"] == []


def test_ambiguous_read_prop_can_be_clarified(db):
    session = DialogueManager(SM)
    turn(session, "Any conflicts in the whole production?", db)
    clarification = turn(session, "Only for the dagger", db)
    assert isinstance(clarification, Clarification) and len(clarification.candidates) == 2
    result = turn(session, "Macbeth's dagger", db)
    assert result.status == Status.SUCCESS
    assert session.last_read.prop.prop_id == "PR-001"


def test_write_clarification_keeps_prop_version_and_scene(db):
    session = DialogueManager(PM)
    assert isinstance(turn(session, "Change the goblet", db), Clarification)
    assert isinstance(turn(session, "V1", db), Clarification)
    result = turn(session, "from 3.4", db)
    assert result.status == Status.SUCCESS and result.changes_applied == 1
    with get_engine(db).connect() as conn:
        before = conn.execute(text("SELECT COUNT(*) FROM prop_timeline")).scalar_one()
    assert isinstance(turn(session, "again", db), Clarification)
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM prop_timeline")).scalar_one() == before


def test_ambiguous_write_is_completed_without_repeating_the_request(db):
    session = DialogueManager(PM)
    question = turn(session, "change the dagger to V2 from 1.5", db)
    assert isinstance(question, Clarification)
    result = turn(session, "Macbeth's dagger", db)
    assert result.status == Status.REFUSED and result.reason_code == "CONTINUITY_CONFLICT"


def test_reset_and_separate_sessions_do_not_reuse_context(db):
    session = DialogueManager(SM)
    turn(session, "Any conflicts in Act 3?", db)
    assert isinstance(turn(DialogueManager(SM), "Only for the crown", db), Clarification)
    session.reset()
    assert isinstance(turn(session, "Only for the crown", db), Clarification)


def test_invalid_scope_does_not_poison_successful_context(db):
    session = DialogueManager(SM)
    turn(session, "Any conflicts in Act 3?", db)
    assert turn(session, "What about Act 9 Scene 9?", db).status == Status.REFUSED
    assert len(turn(session, "Only for the crown", db).findings) == 1
    assert session.last_read.scope.id == "A-3"


def test_unknown_followup_does_not_repeat_an_action(db):
    session = DialogueManager(SM)
    turn(session, "Any conflicts in Act 3?", db)
    assert isinstance(turn(session, "banana", db), Clarification)
    assert isinstance(turn(session, "Only for the spaceship", db), Clarification)


def test_complete_new_operation_replaces_pending_request(db):
    session = DialogueManager(SM)
    assert isinstance(turn(session, "change the dagger to V2 from 1.5", db), Clarification)
    result = turn(session, "Which props are in Act 2 Scene 2?", db)
    assert result.status == Status.SUCCESS and len(result.data["props"]) == 4
    assert session.pending is None


def test_prop_cannot_silently_change_during_write_clarification(db):
    session = DialogueManager(PM)
    assert isinstance(turn(session, "Change the goblet", db), Clarification)
    assert isinstance(turn(session, "crown V2 from 3.4", db), Clarification)
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one() == 0
