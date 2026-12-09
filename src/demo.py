"""Scripted end-to-end demo of steps 1-10 (no interface needed).

    python -m src.demo

Works on a throw-away copy of the database, so running it never changes your real one.
Each line shows: what the user typed -> what NLU resolved -> the envelope status and message.
"""
import shutil
import tempfile
from pathlib import Path

from src import config
from src.contracts import Actor, Clarification
from src.data.build_db import build
from src.data.db import get_engine
from src.engine import handle
from src.nlu import parse

SM = Actor(user_id="U-01", role="stage_manager")
PM = Actor(user_id="U-02", role="prop_master")
MG = Actor(user_id="U-03", role="production_manager")

SCRIPT = [
    ("UC1 lookup", SM, "Which props are in Act 2 Scene 2?"),
    ("UC2 continuity", SM, "Any prop conflicts in Act 3?"),
    ("UC4 performer", SM, "Is Ross double-booked in act 2?"),
    ("UC3 change, stage manager (no authority)", SM, "Replace the cracked goblet with V1 from 3.4"),
    ("UC3 change, prop master, blocked by G3", PM, "Switch Macbeth's dagger to V2 from 1.5"),
    ("approve the pending request (production manager)", MG, "approve AR-0001"),
    ("handoff fixes the broken chain on the crown", SM, "Duncan passes the crown to Macbeth in 2.4"),
    ("UC5 notify", SM, "Tell the prop master about the 3.4 conflict"),
    ("clarification: ambiguous prop", SM, "change the dagger to v2 from 1.5"),
    ("negative: scene that does not exist", SM, "show props in act 9 scene 9"),
    ("re-check the whole production (8 planted, 2 now fixed)", SM, "conflicts in the whole production"),
]


def main() -> None:
    if not Path(config.DB_PATH).exists():
        build()
    tmp = Path(tempfile.mkdtemp()) / "demo.db"
    shutil.copy(config.DB_PATH, tmp)
    with get_engine(tmp).connect() as conn:
        for title, actor, text_ in SCRIPT:
            print(f"\n=== {title} [{actor.role}]\n> {text_}")
            r = parse(text_, actor, conn)
            if isinstance(r, Clarification):
                print(f"  CLARIFY: {r.question}" + (f"  candidates={r.candidates}" if r.candidates else ""))
                continue
            env = handle(r, tmp)
            print(f"  [{env.status.value}{'/' + env.reason_code if env.reason_code else ''}] {env.message}")
            for f in env.findings:
                print(f"     {f.code} {f.scene}: {f.detail}")
            if env.approval_id:
                print(f"     approval id: {env.approval_id}")
            print(f"     changes_applied={env.changes_applied} audit={env.audit_id}")


if __name__ == "__main__":
    main()
