"""Approval requests. A raised request is pending_approval: nothing has been executed."""
from sqlalchemy import text

from src.governance.audit import now


def create(engine, requester_id: str, action: str, payload_json: str, reason: str) -> str:
    with engine.begin() as conn:
        n = conn.execute(text("SELECT COUNT(*)+1 FROM approval_request")).scalar_one()
        ar = f"AR-{n:04d}"
        conn.execute(text(
            "INSERT INTO approval_request(id,created_at,requester_id,action,payload_json,status,reason) "
            "VALUES (:i,:t,:r,:a,:p,'pending',:why)"),
            dict(i=ar, t=now(), r=requester_id, a=action, p=payload_json, why=reason))
    return ar


def get(conn, approval_id: str):
    row = conn.execute(text("SELECT * FROM approval_request WHERE id=:i"), dict(i=approval_id)).mappings().first()
    return dict(row) if row else None


def decide(engine, approval_id: str, status: str, decided_by: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE approval_request SET status=:s, decided_by=:d, decided_at=:t WHERE id=:i"),
                     dict(s=status, d=decided_by, t=now(), i=approval_id))
