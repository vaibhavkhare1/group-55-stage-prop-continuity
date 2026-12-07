"""Boundary and clean controls for rules C1-C4, independent of the planted data."""
import pytest

from src.continuity.rules import (Snapshot, c1_version_mismatch, c2_prop_two_places,
                                  c3_performer_double_booked, c4_consumed_reappears)


def base():
    s = Snapshot()
    s.order = [dict(id=f"S-1-{i}", seq=i, transition_min_after=5) for i in (1, 2)]
    s.scenes = {scene["id"]: scene for scene in s.order}
    s.rules = dict(min_reset_min="5", min_quick_change_min="3", consumed_state="consumed")
    s.char_name = dict(A="Alice", B="Bob")
    s.scene_props = [dict(scene_id=f"S-1-{i}", prop_id="PR-X", required_version="V1",
                          state_out="intact", placed_at=position)
                     for i, position in ((1, "left"), (2, "right"))]
    return s


def test_c1_effective_scene_and_latest_update_win():
    s = base()
    s.timeline["PR-X"] = [(1, 1, "V1"), (2, 2, "V2"), (2, 3, "V3")]
    s.scene_props[1]["required_version"] = "V3"
    assert c1_version_mismatch(s) == []
    s.scene_props[1]["required_version"] = "V2"
    assert [(f.scene, f.found) for f in c1_version_mismatch(s)] == [("S-1-2", "V3")]


def test_c1_missing_timeline_is_a_finding():
    assert len(c1_version_mismatch(base())) == 2


@pytest.mark.parametrize("minutes,count", [(4, 1), (5, 0), (6, 0)])
def test_c2_reset_time_boundary(minutes, count):
    s = base()
    s.order[0]["transition_min_after"] = minutes
    assert len(c2_prop_two_places(s)) == count


def test_c2_same_position_does_not_require_a_move():
    s = base()
    s.order[0]["transition_min_after"] = 0
    s.scene_props[1]["placed_at"] = "left"
    assert c2_prop_two_places(s) == []


@pytest.mark.parametrize("minutes,count", [(2, 1), (3, 0), (4, 0)])
def test_c3_quick_change_boundary(minutes, count):
    s = base()
    s.order[0]["transition_min_after"] = minutes
    s.cast["S-1-1"] = ["A"]
    s.cast["S-1-2"] = ["B"]
    s.performer_of = dict(A="P-X", B="P-X")
    assert len(c3_performer_double_booked(s)) == count


def test_c3_same_character_does_not_require_a_quick_change():
    s = base()
    s.order[0]["transition_min_after"] = 0
    s.cast["S-1-1"] = s.cast["S-1-2"] = ["A"]
    s.performer_of = dict(A="P-X")
    assert c3_performer_double_booked(s) == []


@pytest.mark.parametrize("later_version,count", [("V1", 1), ("V2", 0)])
def test_c4_consumed_version_and_replacement(later_version, count):
    s = base()
    s.scene_props[0]["state_out"] = "consumed"
    s.scene_props[1]["required_version"] = later_version
    assert len(c4_consumed_reappears(s)) == count


def test_c4_later_consumption_does_not_invalidate_an_earlier_use():
    s = base()
    s.scene_props[1]["state_out"] = "consumed"
    assert c4_consumed_reappears(s) == []
