"""Regression cases beyond the planted direct-handoff example."""
import pytest
from sqlalchemy import text

from src.continuity.rules import Snapshot, c5_broken_handoff, load_snapshot
from src.contracts import ResolvedRequest, Status
from src.data.db import get_engine
from src.engine import handle
from tests.conftest import SM


def snapshot(start="A", end="C"):
    s = Snapshot()
    s.order = [dict(id=f"S-1-{i}", seq=i) for i in range(1, 5)]
    s.scenes = {scene["id"]: scene for scene in s.order}
    s.char_name = {"A": "Alice", "B": "Bob", "C": "Carol"}
    s.scene_props = [dict(scene_id="S-1-1", prop_id="PR-X", holder_start=start, holder_end=start),
                     dict(scene_id="S-1-4", prop_id="PR-X", holder_start=end, holder_end=end)]
    return s


def transfer(seq, giver, receiver, row_id=1):
    return dict(id=row_id, scene_id=f"S-1-{seq}", seq=seq, prop_id="PR-X",
                from_character=giver, to_character=receiver)


@pytest.mark.parametrize("handoffs", [
    [transfer(2, "A", "C")],
    [transfer(2, "A", "B"), transfer(3, "B", "C")],
    [transfer(3, "B", "C"), transfer(2, "A", "B")],
    [transfer(2, "B", "C", 2), transfer(2, "A", "B", 1)],
])
def test_valid_direct_and_ordered_multihop_transfers(handoffs):
    s = snapshot()
    s.handoffs = handoffs
    assert c5_broken_handoff(s) == []


def test_transfer_away_after_a_direct_match_is_detected():
    s = snapshot()
    s.handoffs = [transfer(2, "A", "C"), transfer(3, "C", "B")]
    findings = c5_broken_handoff(s)
    assert len(findings) == 1 and findings[0].scene == "S-1-4"
    assert findings[0].expected == "Bob" and findings[0].found == "Carol"


def test_wrong_giver_is_detected_even_if_endpoints_do_not_change():
    s = snapshot(end="A")
    s.handoffs = [transfer(2, "B", "C")]
    findings = c5_broken_handoff(s)
    assert len(findings) == 1 and findings[0].scene == "S-1-2"
    assert findings[0].expected == "Alice" and findings[0].found == "Bob"


def test_return_trip_with_matching_endpoints_is_valid():
    s = snapshot(end="A")
    s.handoffs = [transfer(2, "A", "B"), transfer(3, "B", "A")]
    assert c5_broken_handoff(s) == []


def test_same_scene_chain_is_replayed_between_start_and_end():
    s = snapshot()
    s.scene_props = [dict(scene_id="S-1-2", prop_id="PR-X", holder_start="A", holder_end="C")]
    s.handoffs = [transfer(2, "A", "B", 1), transfer(2, "B", "C", 2)]
    assert c5_broken_handoff(s) == []
    s.handoffs.reverse()  # row id, rather than container order, defines within-scene order
    assert c5_broken_handoff(s) == []


def test_missing_within_scene_transfer_is_detected():
    s = snapshot()
    s.scene_props = [dict(scene_id="S-1-2", prop_id="PR-X", holder_start="A", holder_end="C")]
    assert len(c5_broken_handoff(s)) == 1


def test_wrong_same_scene_order_and_duplicate_transfer_are_detected():
    s = snapshot()
    s.handoffs = [transfer(2, "B", "C", 1), transfer(2, "A", "B", 2)]
    assert c5_broken_handoff(s)
    s.handoffs = [transfer(2, "A", "C", 1), transfer(2, "A", "C", 2)]
    assert any("giver" in f.detail for f in c5_broken_handoff(s))


def test_engine_rejects_wrong_giver_and_rolls_back(db):
    with get_engine(db).connect() as conn:
        before = conn.execute(text("SELECT COUNT(*) FROM prop_handoff")).scalar_one()
    req = ResolvedRequest(intent="log_handoff", actor=SM, scope=dict(level="scene", id="S-2-4"),
                          prop=dict(prop_id="PR-005"), character="C-01", to_character="C-05")
    result = handle(req, db)
    assert result.status == Status.REFUSED and result.reason_code == "CONTINUITY_CONFLICT"
    assert result.changes_applied == 0
    assert any(f.code == "C5" and f.scene == "S-2-4" for f in result.findings)
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM prop_handoff")).scalar_one() == before


def test_database_snapshot_orders_handoffs_by_scene_then_id(db):
    with get_engine(db).begin() as conn:
        conn.execute(text("INSERT INTO prop_handoff(prop_id,from_character,to_character,scene_id,script_revision) "
                          "VALUES ('PR-005','C-03','C-01','S-2-4','R3')"))
        conn.execute(text("INSERT INTO prop_handoff(prop_id,from_character,to_character,scene_id,script_revision) "
                          "VALUES ('PR-005','C-05','C-03','S-2-3','R3')"))
    with get_engine(db).connect() as conn:
        s = load_snapshot(conn, "R3")
    assert not [f for f in c5_broken_handoff(s) if f.prop == "PR-005"]
