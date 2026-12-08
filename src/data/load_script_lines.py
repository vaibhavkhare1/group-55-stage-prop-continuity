"""Optional loader for the script text (Phase II hook for semantic search).

Phase I does not search the script. If you have a public-domain text, prepare a CSV with
columns scene_id,seq,character,text and run:

    python -m src.data.load_script_lines path/to/lines.csv

The CSV is never committed (see .gitignore); record the source and licence in docs/decisions.md.
"""
import sys

import pandas as pd
from sqlalchemy import text

from src.data.db import get_engine


def load(csv_path: str, db_path=None) -> int:
    df = pd.read_csv(csv_path)
    missing = {"scene_id", "seq", "character", "text"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing columns: {sorted(missing)}")
    rows = [dict(l=f"L-{r.scene_id}-{int(r.seq):04d}", s=r.scene_id, q=int(r.seq),
                 c=None if pd.isna(r.character) else r.character, t=r.text)
            for r in df.itertuples()]
    with get_engine(db_path).begin() as conn:
        conn.execute(text("DELETE FROM script_line"))
        conn.execute(text("INSERT INTO script_line(line_id,scene_id,seq,character,text) VALUES (:l,:s,:q,:c,:t)"), rows)
    return len(rows)


if __name__ == "__main__":
    print(f"loaded {load(sys.argv[1])} lines")
