"""Engine entry point (steps 8-9): handle(ResolvedRequest) -> ResponseEnvelope.

A plain importable function. The CLI, the tests and any future API all call this and
nothing else, so no business logic can leak into the interface.

Flow for every request:
    G2 resolvable -> (reads: run the query)
                  -> (writes) G1 authorised -> G3 continuity-safe -> apply
    then: write the audit row, return a ResponseEnvelope.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import text

from src import config
from src.continuity import queries as q
from src.continuity import rules
from src.contracts import (Finding, Intent, Provenance, ResolvedRequest, ResponseEnvelope,
                           Scope, Status, WRITE_INTENTS)
from src.data.db import get_engine
from src.governance import approvals, audit, gates, outbox


@dataclass
class Outcome:
    status: Status
    reason_code: Optional[str]
    message: str
    findings: list = field(default_factory=list)
    data: dict = field(default_factory=dict)
    changes_applied: int = 0
    approval_id: Optional[str] = None
    scene_range: Optional[str] = None


# ----------------------------------------------------------------------------- reads
def _range_for_scope(conn, scope: Optional[Scope]) -> Optional[str]:
    if scope is None:
        return None
    ids = q.scenes_in_scope(conn, scope)
    return f"{ids[0]}..{ids[-1]}" if ids else None


def _lookup_scene_props(conn, req, rev) -> Outcome:
    scene = q.get_scene(conn, req.scope.id)
    props = q.scene_props(conn, scene["id"])
    seq = scene["seq"]
    for p in props:
        p["live_version"] = q.current_version(conn, p["prop_id"], seq, rev)
    cast = [{"character": c["name"], "performer": c["performer_id"]} for c in q.scene_cast(conn, scene["id"])]
    msg = (f"{scene['id']} ({scene['title']}): {len(props)} prop requirement(s) recorded."
           if props else f"{scene['id']} ({scene['title']}): no prop requirements are recorded for this scene.")
    return Outcome(Status.SUCCESS, None, msg,
                   data=dict(scene=scene["id"], title=scene["title"], location=scene["location"],
                             props=props, cast=cast),
                   scene_range=f"{scene['id']}..{scene['id']}")


def _check_continuity(conn, req, rev) -> Outcome:
    scene_ids = set(q.scenes_in_scope(conn, req.scope))
    found = [f for f in rules.detect_all(conn, rev) if f.scene in scene_ids]
    if req.prop:
        found = [f for f in found if f.prop == req.prop.prop_id]
    rng = _range_for_scope(conn, req.scope)
    msg = (f"{len(found)} continuity conflict(s) found in {rng}." if found
           else f"No continuity conflicts found in {rng} under {config.RULE_SET}.")
    return Outcome(Status.SUCCESS, None, msg, findings=found, data=dict(conflict_count=len(found)),
                   scene_range=rng)


def _check_performer(conn, req, rev) -> Outcome:
    perf = req.performer or q.performer_of(conn, req.character)
    chars = q.characters_of(conn, perf)
    scope = req.scope or Scope(level="production", id=req.production_id)
    scene_ids = set(q.scenes_in_scope(conn, scope))
    found = [f for f in rules.detect_all(conn, rev)
             if f.code == "C3" and f.performer == perf and f.scene in scene_ids]
    rng = _range_for_scope(conn, scope)
    names = ", ".join(c["name"] for c in chars)
    msg = (f"{perf} ({names}): {len(found)} casting conflict(s) in {rng}." if found
           else f"{perf} ({names}): no casting conflicts in {rng}.")
    return Outcome(Status.SUCCESS, None, msg, findings=found,
                   data=dict(performer=perf, characters=[c["name"] for c in chars], conflict_count=len(found)),
                   scene_range=rng)


# ----------------------------------------------------------------------------- writes
def _insert_change(conn, req: ResolvedRequest, rev: str, logged_by: str) -> None:
    if req.intent == Intent.LOG_PROP_CHANGE:
        seq = q.scene_seq(conn, req.scope.id)
        conn.execute(text(
            "INSERT INTO prop_timeline(prop_id,version,effective_from_seq,script_revision,logged_by,logged_at) "
            "VALUES (:p,:v,:s,:r,:u,:t)"),
            dict(p=req.prop.prop_id, v=req.prop.to_version, s=seq, r=rev, u=logged_by, t=audit.now()))
    elif req.intent == Intent.LOG_HANDOFF:
        conn.execute(text(
            "INSERT INTO prop_handoff(prop_id,from_character,to_character,scene_id,script_revision,logged_by) "
            "VALUES (:p,:f,:t,:s,:r,:u)"),
            dict(p=req.prop.prop_id, f=req.character, t=req.to_character, s=req.scope.id, r=rev, u=logged_by))


def _describe(conn, req) -> str:
    pname = conn.execute(text("SELECT name FROM prop WHERE id=:i"), dict(i=req.prop.prop_id)).scalar()
    if req.intent == Intent.LOG_PROP_CHANGE:
        return f"{pname} set to {req.prop.to_version} from {req.scope.id} onward"
    return (f"{pname} handed from {q.character_name(conn, req.character)} "
            f"to {q.character_name(conn, req.to_character)} in {req.scope.id}")


def _apply_write(engine, req: ResolvedRequest, rev: str, logged_by: str, can_override: bool):
    """G3 + apply. Returns (Outcome, needs_approval).

    The change is applied inside a transaction, the conflict set is recomputed, and the
    transaction is rolled back if the change introduces a conflict that did not exist before.
    """
    with engine.connect() as conn:
        last = q.last_scene_id(conn)
    rng = f"{req.scope.id}..{last}"
    conn = engine.connect()
    try:
        trans = conn.begin()
        before = {f.key() for f in rules.detect_all(conn, rev)}
        _insert_change(conn, req, rev, logged_by)
        after = rules.detect_all(conn, rev)
        new = [f for f in after if f.key() not in before]
        what = _describe(conn, req)
        if not new:
            trans.commit()
            return Outcome(Status.SUCCESS, None, f"Done: {what}. No new continuity conflicts.",
                           data=dict(applied=what), changes_applied=1, scene_range=rng), False
        if req.override and can_override:
            trans.commit()
            return Outcome(Status.SUCCESS, "OVERRIDE_APPLIED",
                           f"Done with override: {what}. {len(new)} new conflict(s) accepted and listed.",
                           findings=new, data=dict(applied=what, overridden_conflicts=len(new)),
                           changes_applied=1, scene_range=rng), False
        trans.rollback()
        if req.override and not can_override:
            return Outcome(Status.PENDING_APPROVAL, "OVERRIDE_NEEDS_APPROVAL",
                           f"Not applied. {what} would create {len(new)} new conflict(s); overriding needs approval.",
                           findings=new, scene_range=rng), True
        return Outcome(Status.REFUSED, "CONTINUITY_CONFLICT",
                       f"Not applied. {what} would create {len(new)} new conflict(s).",
                       findings=new, scene_range=rng), False
    finally:
        conn.close()


# ----------------------------------------------------------------------------- notify
def _notify(engine, req, rev, request_id) -> Outcome:
    with engine.connect() as conn:
        body = f"[{req.notify.topic}]"
        rng = None
        if req.scope:
            ids = set(q.scenes_in_scope(conn, req.scope))
            n = len([f for f in rules.detect_all(conn, rev) if f.scene in ids])
            rng = _range_for_scope(conn, req.scope)
            body += f" {rng}: {n} open continuity conflict(s)."
        body += f" Raised by {req.actor.user_id} ({req.actor.role})."
    outbox_id, status, note = outbox.queue(engine, req.notify.recipient_role, req.notify.topic, body, request_id)
    if status == "failed":
        return Outcome(Status.FAILED, "CHANNEL_UNREACHABLE", note, scene_range=rng)
    return Outcome(Status.SIMULATED, "NOT_DELIVERED",
                   f"Simulated: message for {req.notify.recipient_role} stored (outbox #{outbox_id}). It was NOT sent.",
                   data=dict(outbox_id=outbox_id, recipient_role=req.notify.recipient_role, body=body, note=note),
                   scene_range=rng)


# ----------------------------------------------------------------------------- approvals
def _decide_approval(engine, req, rev) -> Outcome:
    with engine.connect() as conn:
        row = approvals.get(conn, req.request_ref)
    if req.decision == "reject":
        approvals.decide(engine, req.request_ref, "rejected", req.actor.user_id)
        return Outcome(Status.SUCCESS, "REQUEST_REJECTED",
                       f"{req.request_ref} rejected. Nothing was changed.", data=dict(approval=req.request_ref))
    original = ResolvedRequest.model_validate_json(row["payload_json"])
    with engine.connect() as conn:
        g2 = gates.g2_resolvable(conn, original, q.current_revision(conn, original.production_id))
    if not g2.ok:
        return Outcome(Status.REFUSED, g2.reason_code, f"{req.request_ref} cannot be applied now: {g2.message}")
    outcome, _ = _apply_write(engine, original, rev, logged_by=row["requester_id"], can_override=original.override)
    if outcome.status == Status.SUCCESS:
        approvals.decide(engine, req.request_ref, "approved", req.actor.user_id)
        outcome.message = f"{req.request_ref} approved. " + outcome.message
        outcome.data["approval"] = req.request_ref
    else:
        outcome.message = f"{req.request_ref} stays pending. " + outcome.message
        outcome.status, outcome.approval_id = Status.REFUSED, None
        outcome.reason_code = "CONTINUITY_CONFLICT"
    return outcome


# ----------------------------------------------------------------------------- main
def _run(engine, req: ResolvedRequest, request_id: str) -> Outcome:
    with engine.connect() as conn:
        rev = q.current_revision(conn, req.production_id)
        g2 = gates.g2_resolvable(conn, req, rev)
        authorised = gates.g1_authorised(conn, req)
        can_override = q.permission(conn, req.actor.role, "override_conflict")
    if not g2.ok:
        return Outcome(Status.REFUSED, g2.reason_code, g2.message)

    if req.intent == Intent.LOOKUP_SCENE_PROPS:
        with engine.connect() as conn:
            return _lookup_scene_props(conn, req, rev)
    if req.intent == Intent.CHECK_CONTINUITY:
        with engine.connect() as conn:
            return _check_continuity(conn, req, rev)
    if req.intent == Intent.CHECK_PERFORMER:
        with engine.connect() as conn:
            return _check_performer(conn, req, rev)

    # everything below needs authority (G1)
    if not authorised:
        if req.intent == Intent.APPROVE_REQUEST:
            return Outcome(Status.REFUSED, "NOT_AUTHORISED", f"Role '{req.actor.role}' cannot approve requests.")
        if req.intent in WRITE_INTENTS:
            ar = approvals.create(engine, req.actor.user_id, gates.ACTION_FOR_INTENT[req.intent],
                                  req.model_dump_json(),
                                  f"role '{req.actor.role}' lacks permission '{gates.ACTION_FOR_INTENT[req.intent]}'")
            return Outcome(Status.PENDING_APPROVAL, "AUTHORITY_REQUIRED",
                           f"Not applied. Role '{req.actor.role}' cannot do this directly; "
                           f"approval request {ar} was raised for a production manager.",
                           approval_id=ar)
        return Outcome(Status.REFUSED, "NOT_AUTHORISED", f"Role '{req.actor.role}' may not do this.")

    if req.intent in WRITE_INTENTS:
        outcome, needs_approval = _apply_write(engine, req, rev, req.actor.user_id, can_override)
        if needs_approval:
            ar = approvals.create(engine, req.actor.user_id, "override_conflict", req.model_dump_json(),
                                  "override requested without override permission")
            outcome.approval_id = ar
            outcome.message += f" Approval request {ar} was raised."
        return outcome
    if req.intent == Intent.NOTIFY_TEAM:
        return _notify(engine, req, rev, request_id)
    if req.intent == Intent.APPROVE_REQUEST:
        return _decide_approval(engine, req, rev)
    return Outcome(Status.REFUSED, "UNSUPPORTED_INTENT", f"Intent {req.intent} is not supported.")


def _envelope(out: Outcome, request_id: str, audit_id: Optional[str], revision: str) -> ResponseEnvelope:
    empty = out.status in (Status.REFUSED, Status.PENDING_APPROVAL, Status.FAILED)
    return ResponseEnvelope(
        status=out.status, reason_code=out.reason_code, message=out.message,
        findings=out.findings, data={} if empty else out.data,
        changes_applied=0 if empty else out.changes_applied, approval_id=out.approval_id,
        provenance=Provenance(script_revision=revision, scene_range=out.scene_range, rule_set=config.RULE_SET),
        request_id=request_id, audit_id=audit_id)


def handle(req: ResolvedRequest, db_path=None) -> ResponseEnvelope:
    """Run one request. Never raises: every problem comes back as a ResponseEnvelope."""
    path = Path(db_path or config.DB_PATH)
    if not path.exists():
        return ResponseEnvelope(status=Status.FAILED, reason_code="DB_UNAVAILABLE",
                                message=f"The database file was not found ({path.name}). "
                                        f"Build it with: python -m src.data.build_db",
                                request_id="rq_0000")
    request_id = "rq_0000"
    try:
        engine = get_engine(path)
        with engine.connect() as conn:
            request_id = audit.next_request_id(conn)
        out = _run(engine, req, request_id)
        audit_id = audit.write_audit(engine, request_id, req.actor, req.intent.value, out.status.value,
                                     out.reason_code, dict(request=json.loads(req.model_dump_json()),
                                                           message=out.message,
                                                           findings=len(out.findings),
                                                           changes_applied=out.changes_applied,
                                                           approval_id=out.approval_id))
        return _envelope(out, request_id, audit_id, req.script_revision)
    except Exception as exc:  # defined behaviour instead of a crash
        return ResponseEnvelope(status=Status.FAILED, reason_code="INTERNAL_ERROR",
                                message=f"The request could not be completed ({type(exc).__name__}). "
                                        f"Nothing was reported as done.",
                                request_id=request_id)
