"""Audit log: one row for every request that reaches the engine (including refusals)."""
import json
from datetime import datetime, timezone

from sqlalchemy import text


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def next_request_id(conn) -> str:
    n = conn.execute(text("SELECT COALESCE(MAX(id),0)+1 FROM audit_log")).scalar_one()
    return f"rq_{n:04d}"


def write_audit(engine, request_id, actor, intent, status, reason_code, detail: dict) -> str:
    with engine.begin() as conn:
        res = conn.execute(text(
            "INSERT INTO audit_log(ts,request_id,actor_id,role,intent,status,reason_code,detail_json) "
            "VALUES (:ts,:rq,:a,:r,:i,:s,:c,:d)"),
            dict(ts=now(), rq=request_id, a=actor.user_id, r=actor.role, i=intent,
                 s=status, c=reason_code, d=json.dumps(detail, default=str)))
        return f"au_{res.lastrowid:04d}"
