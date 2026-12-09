"""Step 7: the SQL ground truth must reproduce the hand-written expected answers."""
import json
import re
from pathlib import Path

import pytest
from sqlalchemy import text

from src.data.db import get_engine

HERE = Path(__file__).parent
EXPECTED = json.loads((HERE / "expected.json").read_text())


def _queries():
    out, name, buf = {}, None, []
    for line in (HERE / "ground_truth.sql").read_text().splitlines():
        m = re.match(r"-- name: (Q\d+)", line)
        if m:
            if name:
                out[name] = "\n".join(buf)
            name, buf = m.group(1), []
        elif name and not line.startswith("--"):
            buf.append(line)
    out[name] = "\n".join(buf)
    return out


QUERIES = _queries()


def test_every_query_has_an_expected_answer():
    assert set(QUERIES) == set(EXPECTED)
    assert 25 <= len(QUERIES) <= 30


@pytest.mark.parametrize("qid", sorted(QUERIES))
def test_ground_truth(qid, db):
    with get_engine(db).connect() as conn:
        first = [list(r) for r in conn.execute(text(QUERIES[qid]))]
        second = [list(r) for r in conn.execute(text(QUERIES[qid]))]
    assert first == second, "query is not deterministic"
    assert first == EXPECTED[qid]
