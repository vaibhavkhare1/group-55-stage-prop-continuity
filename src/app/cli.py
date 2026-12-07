"""Terminal interface with session-local follow-ups and clarification answers.

Run from the project root with: python -m src.app
"""
import argparse
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from src import config
from src.contracts import Actor, Clarification, ResponseEnvelope
from src.data.db import get_engine
from src.dialogue.manager import DialogueManager
from src.engine import handle


# Synthetic demo users from seed_data.USERS, as used by src.demo.
DEMO_USERS = {
    "stage_manager": "U-01",
    "prop_master": "U-02",
    "production_manager": "U-03",
}

HELP = """Type a complete question and press Enter. Examples:
  Any prop conflicts in Act 3?
  Which props are in Act 2 Scene 2?
  Is Ross double-booked in act 2?
  Any conflicts in the whole production?

Follow-ups: "Only for the crown." or "What about Act 2?"
Answer clarification questions with the missing information.
Commands: /help, /reset (clear conversation memory), /quit (or exit).
"""


def show_response(response: ResponseEnvelope) -> None:
    label = response.status.value
    if response.reason_code:
        label += f"/{response.reason_code}"
    print(f"Assistant [{label}]: {response.message}")
    for finding in response.findings:
        print(f"  {finding.code} | {finding.scene}: {finding.detail}")
    for prop in response.data.get("props", []):
        print(f"  {prop['name']}: required {prop['required_version']}, "
              f"live {prop['live_version'] or 'not recorded'}; "
              f"position: {prop['placed_at'] or 'not recorded'}")
    cast = response.data.get("cast", [])
    if cast:
        print("  Cast: " + ", ".join(f"{member['character']} ({member['performer']})" for member in cast))
    if response.approval_id:
        print(f"  Approval ID: {response.approval_id}")
    if response.audit_id:
        print(f"  Audit: {response.audit_id}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Ask the stage-prop assistant questions in the terminal.")
    parser.add_argument("--db", type=Path, default=config.DB_PATH, help="SQLite database path")
    parser.add_argument("--role", choices=DEMO_USERS, default="stage_manager",
                        help="Synthetic demo actor role (default: stage_manager)")
    args = parser.parse_args(argv)
    db_path = args.db.expanduser().resolve()
    if not db_path.is_file():
        print(f"Database not found: {db_path}")
        print("Build the default database with: python -m src.data.build_db")
        return 1

    actor = Actor(user_id=DEMO_USERS[args.role], role=args.role)
    dialogue = DialogueManager(actor)
    engine = get_engine(db_path)
    print("Stage-prop continuity assistant")
    print(f"Demo role: {actor.role} | Database: {db_path}")
    print("Approved changes and audit records are saved to this database.")
    print(HELP)
    try:
        while True:
            try:
                question = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye.")
                return 0
            if not question:
                continue
            if question.lower() in {"/quit", "/exit", "quit", "exit"}:
                print("Goodbye.")
                return 0
            if question.lower() in {"/help", "help"}:
                print(HELP)
                continue
            if question.lower() == "/reset":
                dialogue.reset()
                print("Conversation memory cleared. Saved database records are unchanged.")
                continue
            if question.startswith("/"):
                print("Unknown command. Type /help for examples or /quit to leave.")
                continue

            try:
                with engine.connect() as conn:
                    request = dialogue.resolve(question, conn)
            except (SQLAlchemyError, ValueError) as exc:
                print(f"Assistant [failed]: Could not interpret the question ({type(exc).__name__}).")
                print("Check the database or rephrase your question. No request was sent to the engine.")
                continue

            if isinstance(request, Clarification):
                print(f"Assistant [clarification]: {request.question}")
                print("Reply with the missing details, or use /reset to start over.")
                continue
            response = handle(request, db_path)
            dialogue.remember(request, response)
            show_response(response)
            print()
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
