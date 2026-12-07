"""Build (or rebuild) the SQLite database from scratch (steps 5 and 6).

    python -m src.data.build_db

Deletes the old file, applies schema.sql, loads the scene structure and the synthetic
layer, then exports the synthetic tables to src/data/synthetic/*.csv so the build is
reproducible without committing the .db file.
"""
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src import config
from src.data.db import get_engine
from src.data.seed import seed

SCHEMA = Path(__file__).with_name("schema.sql")
SYNTHETIC_DIR = Path(__file__).with_name("synthetic")
EXPORT_TABLES = ["scene", "character", "performer", "casting", "scene_cast", "prop", "prop_version",
                 "prop_timeline", "scene_prop", "prop_handoff", "app_user", "role_permission", "business_rule"]


def build(db_path=None, export_csv: bool = True) -> dict:
    path = Path(db_path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    engine = get_engine(path)
    with engine.begin() as conn:
        raw = conn.connection.dbapi_connection
        raw.executescript(SCHEMA.read_text())
        seed(conn)
    counts = {}
    with engine.connect() as conn:
        for t in EXPORT_TABLES + ["script_line", "approval_request", "audit_log", "notification_outbox"]:
            counts[t] = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()  # fixed table names, no user input
        if export_csv:
            SYNTHETIC_DIR.mkdir(exist_ok=True)
            for t in EXPORT_TABLES:
                df = pd.read_sql_query(text(f"SELECT * FROM {t}"), conn)
                df.to_csv(SYNTHETIC_DIR / f"{t}.csv", index=False, lineterminator="\n")
    return counts


if __name__ == "__main__":
    counts = build(sys.argv[1] if len(sys.argv) > 1 else None)
    for table, n in counts.items():
        print(f"{table:20s} {n}")
