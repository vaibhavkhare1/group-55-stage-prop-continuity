"""The three gates (step 9).

Order used in code: G2 (resolvable) -> G1 (authorised) -> G3 (continuity-safe).
G2 runs first so that an approval request is never raised for something that does not exist.
G3 lives in src/engine.py because it needs to apply the change inside a transaction.
"""
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import text

from src.continuity import queries as q
from src.contracts import Intent, ResolvedRequest

ACTION_FOR_INTENT = {
    Intent.LOOKUP_SCENE_PROPS: "read",
    Intent.CHECK_CONTINUITY: "read",
    Intent.CHECK_PERFORMER: "read",
    Intent.LOG_PROP_CHANGE: "log_prop_change",
    Intent.LOG_HANDOFF: "log_handoff",
    Intent.NOTIFY_TEAM: "send_notification",
    Intent.APPROVE_REQUEST: "approve_request",
}


@dataclass
class GateResult:
    ok: bool
    reason_code: Optional[str] = None
    message: str = ""


def _fail(code: str, msg: str) -> GateResult:
    return GateResult(False, code, msg)


def g1_authorised(conn, req: ResolvedRequest) -> bool:
    return q.permission(conn, req.actor.role, ACTION_FOR_INTENT[req.intent])


def g2_resolvable(conn, req: ResolvedRequest, current_rev: Optional[str]) -> GateResult:
    """Do all referenced things exist, exactly once, in the current script revision?"""
    if conn.execute(text("SELECT 1 FROM production WHERE id=:i"), dict(i=req.production_id)).first() is None:
        return _fail("NOT_FOUND", f"Production {req.production_id} does not exist.")
    if req.script_revision != current_rev:
        return _fail("STALE_REVISION",
                     f"Script revision {req.script_revision} is not the current revision ({current_rev}). "
                     f"Checks and changes apply to the current revision only.")

    sc = req.scope
    if sc is not None:
        if sc.level == "scene" and q.get_scene(conn, sc.id) is None:
            return _fail("NOT_FOUND", f"Scene {sc.id} does not exist in the running order.")
        if sc.level == "act" and not q.scenes_in_scope(conn, sc):
            return _fail("NOT_FOUND", f"Act {sc.id.split('-')[1]} does not exist in the running order.")
        if sc.level == "production" and sc.id != req.production_id:
            return _fail("NOT_FOUND", f"Production {sc.id} does not match request production {req.production_id}.")

    if req.prop is not None:
        if not q.prop_exists(conn, req.prop.prop_id):
            return _fail("NOT_FOUND", f"Prop {req.prop.prop_id} does not exist.")
        for label, ver in (("from_version", req.prop.from_version), ("to_version", req.prop.to_version)):
            if ver and not q.version_exists(conn, req.prop.prop_id, ver):
                return _fail("NOT_FOUND", f"Prop {req.prop.prop_id} has no version {ver} ({label}).")

    for cid in (req.character, req.to_character):
        if cid and q.character_name(conn, cid) is None:
            return _fail("NOT_FOUND", f"Character {cid} does not exist.")
    if req.performer and not q.performer_exists(conn, req.performer):
        return _fail("NOT_FOUND", f"Performer {req.performer} does not exist.")

    if req.intent == Intent.LOG_PROP_CHANGE:
        seq = q.scene_seq(conn, sc.id)
        live = q.current_version(conn, req.prop.prop_id, seq, req.script_revision)
        if req.prop.from_version and req.prop.from_version != live:
            return _fail("VERSION_MISMATCH",
                         f"{req.prop.prop_id} is {live} at {sc.id}, not {req.prop.from_version}. Nothing was changed.")
        if req.prop.to_version == live:
            return _fail("NO_CHANGE", f"{req.prop.prop_id} is already {live} at {sc.id}. Nothing to change.")

    if req.intent == Intent.LOG_HANDOFF and req.character == req.to_character:
        return _fail("INVALID_REQUEST", "A handoff needs two different characters.")

    if req.intent == Intent.NOTIFY_TEAM and req.notify.recipient_role not in q.roles(conn):
        return _fail("NOT_FOUND", f"Unknown recipient role '{req.notify.recipient_role}'.")

    if req.intent == Intent.APPROVE_REQUEST:
        row = conn.execute(text("SELECT status FROM approval_request WHERE id=:i"),
                           dict(i=req.request_ref)).first()
        if row is None:
            return _fail("NOT_FOUND", f"Approval request {req.request_ref} does not exist.")
        if row[0] != "pending":
            return _fail("ALREADY_DECIDED", f"Approval request {req.request_ref} is already {row[0]}.")

    return GateResult(True)
