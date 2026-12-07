"""Step 8: the engine finds exactly the planted conflicts and answers lookups correctly."""
from src.continuity.rules import detect_all
from src.contracts import ResolvedRequest, Status
from src.data import seed_data as sd
from src.data.db import get_engine
from src.engine import handle
from tests.conftest import SM


def _req(**kw):
    kw.setdefault("actor", SM)
    return ResolvedRequest(**kw)


def test_detector_finds_exactly_the_planted_conflicts(db):
    with get_engine(db).connect() as conn:
        found = {(f.code, f.scene, f.prop, f.performer) for f in detect_all(conn, "R3")}
    planted = {(c, s, p, perf) for c, s, p, perf, _ in sd.PLANTED_CONFLICTS}
    assert found == planted


def test_production_wide_check_via_handle(db):
    env = handle(_req(intent="check_continuity", scope=dict(level="production", id="P-01")), db)
    assert env.status == Status.SUCCESS and len(env.findings) == 8
    assert env.provenance.script_revision == "R3" and env.provenance.rule_set == "rules-v1"
    assert env.provenance.scene_range == "S-1-1..S-5-8"


def test_clean_scene_reports_no_conflicts(db):
    env = handle(_req(intent="check_continuity", scope=dict(level="scene", id="S-4-2")), db)
    assert env.status == Status.SUCCESS and env.findings == []


def test_act_scope_only_returns_that_act(db):
    env = handle(_req(intent="check_continuity", scope=dict(level="act", id="A-3")), db)
    assert {f.scene for f in env.findings} == {"S-3-1", "S-3-4"} and len(env.findings) == 4


def test_scene_lookup(db):
    env = handle(_req(intent="lookup_scene_props", scope=dict(level="scene", id="S-2-2")), db)
    assert env.status == Status.SUCCESS
    assert [p["name"] for p in env.data["props"]] == ["Macbeth's dagger", "Grooms' daggers", "Banquet goblet", "Basin of water"]
    assert env.data["props"][0]["live_version"] == "V2"


def test_scene_without_props_says_so_instead_of_inventing(db):
    env = handle(_req(intent="lookup_scene_props", scope=dict(level="scene", id="S-4-2")), db)
    assert env.status == Status.SUCCESS and env.data["props"] == []
    assert "no prop requirements are recorded" in env.message


def test_performer_check_by_character(db):
    env = handle(_req(intent="check_performer", character="C-07"), db)
    assert env.status == Status.SUCCESS and len(env.findings) == 1 and env.findings[0].scene == "S-2-4"
    clean = handle(_req(intent="check_performer", character="C-02", scope=dict(level="scene", id="S-5-1")), db)
    assert clean.findings == []


def test_prop_filter_on_continuity_check(db):
    env = handle(_req(intent="check_continuity", scope=dict(level="production", id="P-01"), prop=dict(prop_id="PR-005")), db)
    assert [(f.code, f.scene) for f in env.findings] == [("C5", "S-3-1")]
