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


def test_planted_conflicts_doc_matches_seed_data():
    """Verify docs/planted_conflicts.md table agrees with seed_data.PLANTED_CONFLICTS."""
    import re
    from pathlib import Path

    doc = Path(__file__).resolve().parents[1] / "docs" / "planted_conflicts.md"
    rows = []
    for line in doc.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*\d+\s*\|\s*(C\d)\s*\|\s*(S-\d+-\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            code, scene, prop, perf = m.groups()
            rows.append((code, scene, None if prop == "-" else prop, None if perf == "-" else perf))
    expected = [(c, s, p, perf) for c, s, p, perf, _ in sd.PLANTED_CONFLICTS]
    assert rows == expected


def test_pandas_independent_cross_check_against_expected_json():
    """Independently recompute 3 ground-truth answers (Q08, Q12, Q19) from synthetic CSVs in pandas."""
    import json
    from pathlib import Path

    import pandas as pd

    root = Path(__file__).resolve().parents[1]
    csv_dir = root / "src" / "data" / "synthetic"
    expected = json.loads((root / "tests" / "expected.json").read_text(encoding="utf-8"))

    # Q08: props required in S-2-2, ordered by prop.id
    sp = pd.read_csv(csv_dir / "scene_prop.csv")
    prop = pd.read_csv(csv_dir / "prop.csv")
    q08_df = sp[sp["scene_id"] == "S-2-2"].merge(prop, left_on="prop_id", right_on="id").sort_values("id")
    assert [[name] for name in q08_df["name"].tolist()] == expected["Q08"]

    # Q12: performers with more than one character, ordered by performer_id
    casting = pd.read_csv(csv_dir / "casting.csv")
    counts = casting.groupby("performer_id").size()
    q12 = [[pid, int(cnt)] for pid, cnt in counts[counts > 1].sort_index().items()]
    assert q12 == expected["Q12"]

    # Q19: C1 version mismatches (required_version != live version at scene seq)
    scene = pd.read_csv(csv_dir / "scene.csv")
    tl = pd.read_csv(csv_dir / "prop_timeline.csv")
    merged = sp.merge(scene[["id", "seq"]], left_on="scene_id", right_on="id").sort_values("seq")
    q19 = []
    for row in merged.itertuples():
        live_rows = tl[(tl["prop_id"] == row.prop_id) & (tl["effective_from_seq"] <= row.seq)]
        live = live_rows.sort_values(["effective_from_seq", "id"]).iloc[-1]["version"]
        if row.required_version != live:
            q19.append([row.scene_id, row.prop_id, row.required_version, live])
    assert q19 == expected["Q19"]

