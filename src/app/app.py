"""Streamlit chat interface for the Stage-Production Prop-Continuity Coordinator.

Run from the project root with:  streamlit run app.py

This file is presentation only. Every turn follows the same path as the terminal
(src/app/cli.py):

    text -> DialogueManager.resolve()  (rule/gazetteer NLU, no LLM, never executes)
         -> Clarification  : shown to the user, the dialogue manager keeps it pending
         -> ResolvedRequest: engine.handle()  (gates G2 -> G1 -> G3, SQL, audit row)
         -> ResponseEnvelope rendered here, then DialogueManager.remember()

No SQL, continuity rule, permission check or approval logic lives in this file.
"""
from __future__ import annotations

import sys
from pathlib import Path


def _add_project_root_to_path() -> None:
    """Make `import src...` work whichever folder Streamlit was started from.

    Streamlit only puts the script's own folder on sys.path. The project root is
    the nearest folder (this one or a parent) that contains src/engine.py.
    """
    here = Path(__file__).resolve().parent
    for folder in (here, *here.parents):
        if (folder / "src" / "engine.py").is_file():
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
            return
    raise RuntimeError("Could not find the project root (a folder containing src/engine.py). "
                       "Put app.py in the stage-prop-continuity-v2 folder.")


_add_project_root_to_path()

import pandas as pd  # noqa: E402  (imports below need the project root on sys.path)
import streamlit as st  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError

from src import config
from src.app.cli import DEMO_USERS  # synthetic demo users U-01..U-03, shared with the terminal
from src.contracts import Actor, Clarification
from src.data.build_db import build
from src.data.db import get_engine
from src.dialogue.manager import DialogueManager
from src.engine import handle
from src.governance import audit

ROLE_LABELS = {
    "stage_manager": "Stage manager (U-01)",
    "prop_master": "Prop master (U-02)",
    "production_manager": "Production manager (U-03)",
}

STATUS_STYLE = {  # status -> (badge colour, plain-language meaning)
    "success": ("gray", "Done. Results come from the database."),
    "simulated": ("blue", "Simulated only. Nothing was sent."),
    "pending_approval": ("orange", "Not applied. Waiting for a production manager's approval."),
    "refused": ("red", "Not applied. A gate or continuity check refused it."),
    "failed": ("gray", "The request could not be completed."),
}

READ_EXAMPLES = [
    "Any prop conflicts in Act 3?",
    "Only for the crown.",
    "What about Act 2?",
    "Which props are in Act 2 Scene 2?",
    "Is Ross double-booked in act 2?",
    "Any conflicts in the whole production?",
    "Which props are needed?",
]
ROLE_EXAMPLES = {  # writes still pass through G1/G2/G3 in engine.handle()
    "stage_manager": ["Replace the cracked goblet with V1 from 3.4",   # pending_approval
                      "Notify the prop master about conflicts in act 3",  # simulated
                      "approve AR-0001"],                                 # refused (not authorised)
    "prop_master": ["Replace the cracked goblet with V1 from 3.4",     # success on a fresh seed
                    "change the dagger to V2 from 1.5"],               # clarification -> refused C-conflict
    "production_manager": ["approve AR-0001", "reject AR-0001"],
}

FINDING_COLUMNS = {"code": "Rule", "scene": "Scene", "prop": "Prop", "performer": "Performer",
                   "expected": "Expected", "found": "Found", "detail": "Detail"}
PROP_COLUMNS = {"prop_id": "Prop ID", "name": "Prop", "required_version": "Required",
                "live_version": "Live", "placed_at": "Position", "state_in": "State in",
                "state_out": "State out", "holder_start": "Held at start", "holder_end": "Held at end"}
CAST_COLUMNS = {"character": "Character", "performer": "Performer"}

# Sky blue look, built in so it works even without .streamlit/config.toml.
SKY_BLUE_CSS = """
<style>
  .stApp, [data-testid="stHeader"], [data-testid="stBottom"] > div { background-color: #87CEEB; }
  [data-testid="stSidebar"] { background-color: #D4EEF9; }
  .stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3 { color: #0B2545; }
  [data-testid="stChatInput"] textarea, [data-testid="stChatInput"] > div { background-color: #EAF6FC; }
  [data-testid="stChatMessage"] { background-color: rgba(255, 255, 255, 0.35); border-radius: 0.75rem; }
  /* Gray buttons (also when the computer is in dark mode) */
  .stButton > button {
    background-color: #D9D9D9; color: #1F1F1F; border: 1px solid #A6A6A6;
  }
  .stButton > button p { color: #1F1F1F; }
  .stButton > button:hover { background-color: #C4C4C4; border-color: #8C8C8C; color: #000000; }
  .stButton > button:active, .stButton > button:focus { background-color: #B3B3B3; color: #000000; }
  /* Gray radio circles for the role selector; the selected one keeps its accent dot */
  [data-testid="stRadioOption"]:not([data-selected="true"]) > div > div:first-child {
    background-color: #D9D9D9 !important; border: 1px solid #8C8C8C !important;
  }
  /* Readable chat input text */
  [data-testid="stChatInput"] textarea { color: #0B2545; -webkit-text-fill-color: #0B2545; }
  [data-testid="stChatInput"] textarea::placeholder { color: #5A6B80; -webkit-text-fill-color: #5A6B80; }
</style>
"""

HELP_TEXT = ("Type a complete question, or use a suggested one in the sidebar. "
             "Follow-ups such as *Only for the crown.* or *What about Act 2?* reuse the last "
             "successful read. Answer a clarification with the missing detail. "
             "Type `/reset` (or use the sidebar button) to clear conversation memory.")


# --------------------------------------------------------------------------- database
@st.cache_resource
def _build_lock():
    """One lock per server process, so two browser tabs cannot build at the same time."""
    import threading
    return threading.Lock()


def ensure_database() -> Path:
    """Use the configured database; build it only if the file does not exist yet.

    build() deletes an existing file before rebuilding, so it is only ever called
    when the path is absent. An existing database (with approvals and audit rows)
    is never erased by the UI.
    """
    path = Path(config.DB_PATH)
    if path.is_file():
        return path
    with _build_lock():
        if not path.exists():  # re-check inside the lock
            build(path, export_csv=False)  # do not rewrite the committed synthetic CSVs
            st.session_state.built_db_notice = True
    if not path.is_file():
        raise FileNotFoundError(f"{path} exists but is not a database file")
    return path


@st.cache_resource
def _engine(db_path: str):
    return get_engine(db_path)


def display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(config.ROOT))
    except ValueError:
        return path.name  # outside the project: avoid showing private directory names


# --------------------------------------------------------------------------- session
def start_conversation(role: str) -> None:
    """A new DialogueManager and empty history. Used on first load and on role change."""
    actor = Actor(user_id=DEMO_USERS[role], role=role)
    st.session_state.active_role = role
    st.session_state.dialogue = DialogueManager(actor)
    st.session_state.messages = []


def reset_memory() -> None:
    st.session_state.dialogue.reset()
    st.session_state.messages = [{"role": "assistant", "kind": "notice",
                                  "text": "Conversation memory cleared. Saved database records are unchanged."}]


def run_turn(question: str, db_path: Path) -> dict:
    """One user turn through the existing dialogue manager and engine."""
    dialogue: DialogueManager = st.session_state.dialogue
    try:
        with _engine(str(db_path)).connect() as conn:
            request = dialogue.resolve(question, conn)
    except (SQLAlchemyError, ValueError) as exc:  # same handling as the terminal
        return {"role": "assistant", "kind": "error",
                "text": f"Could not interpret the question ({type(exc).__name__}). "
                        "Check the database or rephrase. No request was sent to the engine."}

    if isinstance(request, Clarification):
        return {"role": "assistant", "kind": "clarification", "text": request.question,
                "candidates": list(request.candidates)}

    response = handle(request, db_path)  # single execution entry point; never raises
    dialogue.remember(request, response)
    return {"role": "assistant", "kind": "response",
            "intent": request.intent.value, "response": response.model_dump(mode="json")}


# --------------------------------------------------------------------------- rendering
def table(rows: list[dict], columns: dict[str, str]) -> None:
    frame = pd.DataFrame(rows)
    keep = [c for c in columns if c in frame.columns]
    frame = frame[keep].rename(columns=columns).fillna("—")
    st.dataframe(frame, hide_index=True, width="stretch")


def render_response(msg: dict) -> None:
    r = msg["response"]
    colour, meaning = STATUS_STYLE.get(r["status"], ("gray", ""))
    label = r["status"] + (f" / {r['reason_code']}" if r.get("reason_code") else "")
    st.badge(label, color=colour)
    st.caption(f"{meaning}  Intent: `{msg['intent']}`")
    st.markdown(r["message"])

    if r["findings"]:
        st.markdown(f"**Continuity findings ({len(r['findings'])})**")
        table(r["findings"], FINDING_COLUMNS)

    data = r.get("data") or {}
    if "props" in data:
        st.markdown(f"**Prop requirements — {data.get('scene')} {data.get('title', '')}**"
                    + (f" ({data['location']})" if data.get("location") else ""))
        if data["props"]:
            table(data["props"], PROP_COLUMNS)
        else:
            st.caption("No prop requirements are recorded for this scene.")
    if data.get("cast"):
        st.markdown("**Cast in this scene**")
        table(data["cast"], CAST_COLUMNS)
    if "characters" in data:
        st.markdown(f"**Performer {data['performer']}** plays: {', '.join(data['characters'])}")
    if "applied" in data:
        st.markdown(f"**Change applied:** {data['applied']}")
    if "outbox_id" in data:
        st.markdown(f"**Outbox #{data['outbox_id']}** to `{data['recipient_role']}` — {data['note']}")
        st.code(data["body"], language=None)

    ids = []
    if r.get("approval_id"):
        ids.append(f"Approval request: **{r['approval_id']}**")
    if r.get("audit_id"):
        ids.append(f"Audit: `{r['audit_id']}`")
    ids.append(f"Request: `{r['request_id']}`")
    ids.append(f"Changes applied: {r.get('changes_applied', 0)}")
    st.markdown(" · ".join(ids))

    with st.expander("Provenance and raw response"):
        st.json(r, expanded=False)


def render_message(msg: dict, index: int, is_latest: bool) -> None:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user":
            st.markdown(msg["text"])
        elif msg["kind"] == "response":
            render_response(msg)
        elif msg["kind"] == "clarification":
            st.badge("clarification", color="violet")
            st.markdown(msg["text"])
            st.caption("Reply with the missing details, or reset to start over. Nothing was executed.")
            if is_latest and msg.get("candidates"):
                cols = st.columns(len(msg["candidates"]))
                for col, name in zip(cols, msg["candidates"]):
                    if col.button(name, key=f"cand-{index}-{name}"):
                        st.session_state.queued = name
                        st.rerun()
        elif msg["kind"] == "error":
            st.badge("failed", color="gray")
            st.markdown(msg["text"])
        else:  # notice
            st.info(msg["text"])


# --------------------------------------------------------------------------- page
def sidebar(db_path: Path | None) -> None:
    with st.sidebar:
        st.header("Demo role")
        st.radio("Acting as", list(DEMO_USERS), format_func=ROLE_LABELS.get, key="role_choice")
        st.caption("Synthetic demo roles for the assignment — **not authentication**. "
                   "Changing role starts a fresh conversation.")
        if st.button("Reset conversation", width="stretch"):
            reset_memory()
            st.rerun()

        st.header("Suggested questions")
        st.caption("Read-only")
        for q in READ_EXAMPLES:
            if st.button(q, key=f"ex-{q}", width="stretch"):
                st.session_state.queued = q
        st.caption("Writes / approvals for this role (governed by the engine; saved to the database)")
        for q in ROLE_EXAMPLES[st.session_state.active_role]:
            if st.button(q, key=f"ex-w-{q}", width="stretch"):
                st.session_state.queued = q

        st.header("Database")
        if db_path is not None:
            st.caption(f"`{display_path(db_path)}`")
            try:
                with _engine(str(db_path)).connect() as conn:
                    st.caption(f"Next audit request ID: `{audit.next_request_id(conn)}`")
            except SQLAlchemyError:
                st.caption("Database could not be read.")
            st.caption("Changes, approvals and audit rows persist in this file. "
                       "Reset clears conversation memory only.")


def main() -> None:
    st.set_page_config(page_title="Prop-Continuity Coordinator", layout="wide")
    st.markdown(SKY_BLUE_CSS, unsafe_allow_html=True)
    st.title("Stage-Production Scene and Prop-Continuity Coordinator")
    st.markdown("Ask about scenes, props and performers in *Macbeth* (synthetic production P-01, "
                "script revision R3). Answers come from deterministic SQL and continuity rules C1–C5; "
                "no language model or API key is used. " + HELP_TEXT)

    if "role_choice" not in st.session_state:
        st.session_state.role_choice = "stage_manager"
    if st.session_state.get("active_role") != st.session_state.role_choice:
        start_conversation(st.session_state.role_choice)

    db_path, db_error = None, None
    try:
        db_path = ensure_database()
    except Exception as exc:  # show the type only; no stack trace or environment in the page
        db_error = f"Database unavailable ({type(exc).__name__}). Run: python -m src.data.build_db"

    sidebar(db_path)
    if db_error:
        st.error(db_error)
        return
    if st.session_state.pop("built_db_notice", False):
        st.success(f"No database was found, so a fresh seeded one was built at {display_path(db_path)}.")

    typed = st.chat_input("Ask a question, e.g. Any prop conflicts in Act 3?")
    question = (typed or st.session_state.pop("queued", None) or "").strip()

    if question.lower() == "/reset":
        reset_memory()
    elif question.lower() in {"/help", "help"}:
        st.session_state.messages.append({"role": "assistant", "kind": "notice", "text": HELP_TEXT})
    elif question.startswith("/"):
        st.session_state.messages.append({"role": "assistant", "kind": "notice",
                                          "text": "Unknown command. Use /help or /reset."})
    elif question:
        st.session_state.messages.append({"role": "user", "text": question})
        try:
            reply = run_turn(question, db_path)
        except Exception as exc:  # defensive: handle() never raises, resolve() errors are caught
            reply = {"role": "assistant", "kind": "error",
                     "text": f"Unexpected error ({type(exc).__name__}). Nothing was reported as done."}
        st.session_state.messages.append(reply)

    last = len(st.session_state.messages) - 1
    for i, msg in enumerate(st.session_state.messages):
        render_message(msg, i, i == last)


main()
