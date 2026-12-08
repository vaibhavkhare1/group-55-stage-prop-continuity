"""Step 9: gates, audit log, approvals, simulated notifications, and 'nothing changed when blocked'."""
import hashlib

import pytest
from sqlalchemy import text

from src.contracts import ResolvedRequest, Status
from src.data.db import get_engine
from src.engine import handle
from tests.conftest import MG, PM, SM

STATE_TABLES = ["prop_timeline", "prop_handoff", "scene_prop", "scene_cast", "casting"]


def state_hash(db) -> str:
    h = hashlib.sha256()
    with get_engine(db).connect() as conn:
        for t in STATE_TABLES:
            for row in sorted(tuple(r) for r in conn.execute(text(f"SELECT * FROM {t}"))):
                h.update(repr(row).encode())
    return h.hexdigest()


def count(db, table, where="1=1") -> int:
    with get_engine(db).connect() as conn:
        return conn.execute(text(f"SELECT COUNT(*) FROM {table} WHERE {where}")).scalar()


def change(actor, scene, prop, to, **kw):
    return ResolvedRequest(intent="log_prop_change", actor=actor, scope=dict(level="scene", id=scene),
                           prop=dict(prop_id=prop, to_version=to), **kw)


def handoff(actor, prop, frm, to, scene):
    return ResolvedRequest(intent="log_handoff", actor=actor, scope=dict(level="scene", id=scene),
                           prop=dict(prop_id=prop), character=frm, to_character=to)


def test_g1_unauthorised_change_is_pending_and_changes_nothing(db):
    before = state_hash(db)
    env = handle(change(SM, "S-3-4", "PR-006", "V1"), db)
    assert env.status == Status.PENDING_APPROVAL and env.reason_code == "AUTHORITY_REQUIRED"
    assert env.changes_applied == 0 and env.data == {} and env.approval_id == "AR-0001"
    assert state_hash(db) == before
    assert count(db, "approval_request", "status='pending'") == 1
    assert count(db, "audit_log", f"request_id='{env.request_id}' AND status='pending_approval'") == 1


def test_g2_unknown_scene_prop_version_are_refused(db):
    before = state_hash(db)
    for req, code in [(change(PM, "S-9-9", "PR-006", "V1"), "NOT_FOUND"),
                      (change(PM, "S-3-4", "PR-999", "V1"), "NOT_FOUND"),
                      (change(PM, "S-3-4", "PR-006", "V9"), "NOT_FOUND"),
                      (change(PM, "S-3-4", "PR-006", "V2"), "NO_CHANGE")]:
        env = handle(req, db)
        assert env.status == Status.REFUSED and env.reason_code == code and env.data == {}
    assert state_hash(db) == before
    assert count(db, "approval_request") == 0, "no approval may be raised for something that does not exist"


def test_stale_revision_is_refused(db):
    env = handle(change(PM, "S-3-4", "PR-006", "V1", script_revision="R2"), db)
    assert env.status == Status.REFUSED and env.reason_code == "STALE_REVISION"


def test_g3_conflict_blocks_change_and_lists_findings(db):
    before = state_hash(db)
    env = handle(change(PM, "S-1-5", "PR-001", "V2"), db)
    assert env.status == Status.REFUSED and env.reason_code == "CONTINUITY_CONFLICT"
    assert [(f.code, f.scene) for f in env.findings] == [("C1", "S-2-1")]
    assert env.changes_applied == 0 and state_hash(db) == before


def test_change_that_fixes_a_planted_conflict_succeeds(db):
    env = handle(change(PM, "S-3-4", "PR-006", "V1"), db)
    assert env.status == Status.SUCCESS and env.changes_applied == 1
    after = handle(ResolvedRequest(intent="check_continuity", actor=SM, scope=dict(level="scene", id="S-3-4"),
                                   prop=dict(prop_id="PR-006")), db)
    assert after.findings == []


def test_override_needs_permission_then_approval_applies_it(db):
    env = handle(change(PM, "S-1-5", "PR-001", "V2", override=True), db)
    assert env.status == Status.PENDING_APPROVAL and env.reason_code == "OVERRIDE_NEEDS_APPROVAL"
    ar = env.approval_id
    sm_try = handle(ResolvedRequest(intent="approve_request", actor=SM, request_ref=ar, decision="approve"), db)
    assert sm_try.status == Status.REFUSED and sm_try.reason_code == "NOT_AUTHORISED"
    done = handle(ResolvedRequest(intent="approve_request", actor=MG, request_ref=ar, decision="approve"), db)
    assert done.status == Status.SUCCESS and done.changes_applied == 1
    assert count(db, "approval_request", "status='approved'") == 1
    again = handle(ResolvedRequest(intent="approve_request", actor=MG, request_ref=ar, decision="approve"), db)
    assert again.status == Status.REFUSED and again.reason_code == "ALREADY_DECIDED"


def test_production_manager_can_override_directly(db):
    env = handle(change(MG, "S-1-5", "PR-001", "V2", override=True), db)
    assert env.status == Status.SUCCESS and env.reason_code == "OVERRIDE_APPLIED" and len(env.findings) == 1


def test_reject_changes_nothing(db):
    before = state_hash(db)
    ar = handle(change(SM, "S-3-4", "PR-006", "V1"), db).approval_id
    env = handle(ResolvedRequest(intent="approve_request", actor=MG, request_ref=ar, decision="reject"), db)
    assert env.status == Status.SUCCESS and env.changes_applied == 0
    assert count(db, "approval_request", "status='rejected'") == 1 and state_hash(db) == before


def test_handoff_fixes_planted_c5(db):
    env = handle(handoff(SM, "PR-005", "C-05", "C-01", "S-2-4"), db)     # Duncan -> Macbeth recorded in 2.4
    assert env.status == Status.SUCCESS and env.changes_applied == 1
    chk = handle(ResolvedRequest(intent="check_continuity", actor=SM, scope=dict(level="scene", id="S-3-1")), db)
    assert chk.findings == []


def test_handoff_between_same_character_is_refused(db):
    env = handle(handoff(SM, "PR-005", "C-01", "C-01", "S-2-4"), db)
    assert env.status == Status.REFUSED and env.reason_code == "INVALID_REQUEST"


def notify(actor=SM, role="prop_master", scope=None):
    return ResolvedRequest(intent="notify_team", actor=actor, scope=scope,
                           notify=dict(recipient_role=role, topic="continuity conflict"))


def test_notification_is_simulated_never_sent(db, monkeypatch):
    monkeypatch.delenv("NOTIFY_WEBHOOK_URL", raising=False)
    env = handle(notify(scope=dict(level="scene", id="S-3-4")), db)
    assert env.status == Status.SIMULATED and "NOT sent" in env.message and env.changes_applied == 0
    with get_engine(db).connect() as conn:
        rows = conn.execute(text("SELECT status, body FROM notification_outbox")).fetchall()
    assert [r[0] for r in rows] == ["simulated"] and "open continuity conflict" in rows[0][1]


def test_unreachable_channel_is_failed_not_success(db, monkeypatch):
    monkeypatch.setenv("NOTIFY_WEBHOOK_URL", "http://127.0.0.1:9/hook")
    env = handle(notify(), db)
    assert env.status == Status.FAILED and env.reason_code == "CHANNEL_UNREACHABLE" and env.data == {}
    assert count(db, "notification_outbox", "status='failed'") == 1


def test_every_request_writes_an_audit_row(db):
    reqs = [change(SM, "S-3-4", "PR-006", "V1"), change(PM, "S-9-9", "PR-006", "V1"), notify(),
            ResolvedRequest(intent="check_continuity", actor=SM, scope=dict(level="production", id="P-01"))]
    for r in reqs:
        handle(r, db)
    assert count(db, "audit_log") == len(reqs)


def test_missing_database_fails_without_crashing(tmp_path):
    env = handle(ResolvedRequest(intent="check_continuity", actor=SM, scope=dict(level="production", id="P-01")),
                 tmp_path / "nope.db")
    assert env.status == Status.FAILED and env.reason_code == "DB_UNAVAILABLE"


def test_broken_database_fails_without_crashing(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a sqlite file")
    env = handle(ResolvedRequest(intent="check_continuity", actor=SM, scope=dict(level="production", id="P-01")), bad)
    assert env.status == Status.FAILED and env.reason_code == "INTERNAL_ERROR"


@pytest.mark.parametrize("req_factory", [lambda: change(SM, "S-3-4", "PR-006", "V1"),
                                          lambda: change(PM, "S-9-9", "PR-006", "V1"),
                                          lambda: change(PM, "S-1-5", "PR-001", "V2")])
def test_blocked_payload_contains_no_applied_data(db, req_factory):
    env = handle(req_factory(), db)
    dumped = env.model_dump_json()
    assert env.status in (Status.PENDING_APPROVAL, Status.REFUSED)
    assert env.data == {} and env.changes_applied == 0 and '"applied"' not in dumped
