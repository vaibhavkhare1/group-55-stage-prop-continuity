"""Steps 5-6: schema, counts, determinism, referential integrity, planted conflicts recorded."""
import hashlib

from sqlalchemy import text

from src.data import seed_data as sd
from src.data.build_db import build
from src.data.db import get_engine


def _digest(path):
    with get_engine(path).connect() as conn:
        h = hashlib.sha256()
        for t in ["scene", "character", "casting", "scene_cast", "prop_version", "prop_timeline",
                  "scene_prop", "prop_handoff", "role_permission", "business_rule"]:
            for row in sorted(tuple(r) for r in conn.execute(text(f"SELECT * FROM {t}"))):
                h.update(repr(row).encode())
    return h.hexdigest()


def test_rebuild_is_identical(tmp_path):
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    build(a, export_csv=False)
    build(b, export_csv=False)
    assert _digest(a) == _digest(b)


def test_scene_order_is_gapless_and_28(db):
    with get_engine(db).connect() as conn:
        seqs = [r[0] for r in conn.execute(text("SELECT seq FROM scene ORDER BY seq"))]
    assert seqs == list(range(1, 29))


def test_foreign_keys_hold(db):
    with get_engine(db).connect() as conn:
        assert conn.execute(text("PRAGMA foreign_key_check")).fetchall() == []


def test_every_character_has_one_performer_and_every_holder_is_on_stage(db):
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM character c LEFT JOIN casting k ON k.character_id=c.id "
                                 "WHERE k.performer_id IS NULL")).scalar() == 0
        off_stage = conn.execute(text(
            "SELECT sp.scene_id, sp.prop_id FROM scene_prop sp WHERE "
            "(sp.holder_start IS NOT NULL AND NOT EXISTS (SELECT 1 FROM scene_cast c WHERE c.scene_id=sp.scene_id AND c.character_id=sp.holder_start)) "
            "OR (sp.holder_end IS NOT NULL AND NOT EXISTS (SELECT 1 FROM scene_cast c WHERE c.scene_id=sp.scene_id AND c.character_id=sp.holder_end))")).fetchall()
    assert off_stage == [], "a prop is held by a character who is not in the scene"


def test_exactly_one_current_revision_and_rules_in_table(db):
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM script_revision WHERE is_current=1")).scalar() == 1
        keys = {r[0] for r in conn.execute(text("SELECT key FROM business_rule"))}
    assert {"min_quick_change_min", "min_reset_min", "consumed_state"} <= keys


def test_planted_conflict_list_has_eight_entries():
    assert len(sd.PLANTED_CONFLICTS) == 8
    assert {c[0] for c in sd.PLANTED_CONFLICTS} == {"C1", "C2", "C3", "C4", "C5"}
