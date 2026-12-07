"""Notification outbox (Phase I: always a dry run).

Every notification is stored with status 'simulated'. Nothing is ever delivered in Phase I.
If NOTIFY_WEBHOOK_URL is set, the code only probes whether the endpoint is reachable
(no message is posted). An unreachable endpoint gives status 'failed' and the row is kept.
"""
import urllib.error
import urllib.request

from sqlalchemy import text

from src import config
from src.governance.audit import now


def probe(url: str, timeout: float = 2.0) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=timeout):
            return True, "reachable"
    except urllib.error.HTTPError:
        return True, "reachable (HTTP error status)"   # server answered, so the endpoint exists
    except Exception as exc:                            # refused, DNS, timeout, bad URL ...
        return False, f"{type(exc).__name__}"


def queue(engine, recipient_role: str, topic: str, body: str, request_id: str) -> tuple[int, str, str]:
    """Return (outbox_id, status, note). Status is 'simulated' or 'failed'."""
    url = config.notify_webhook_url()
    status, note = "simulated", "Dry run: stored in the outbox, not delivered."
    if url:
        ok, why = probe(url)
        if not ok:
            status, note = "failed", f"Notification channel unreachable ({why}). Message kept in the outbox, not delivered."
    with engine.begin() as conn:
        res = conn.execute(text(
            "INSERT INTO notification_outbox(ts,recipient_role,topic,body,status,request_id) "
            "VALUES (:t,:r,:tp,:b,:s,:rq)"),
            dict(t=now(), r=recipient_role, tp=topic, b=body, s=status, rq=request_id))
        return res.lastrowid, status, note
