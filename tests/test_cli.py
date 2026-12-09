"""Exercise the terminal through the real parser, engine and isolated database."""
from sqlalchemy import text

from src import config
from src.app.cli import main
from src.data.db import get_engine


def feed(monkeypatch, *questions):
    answers = iter(questions)

    def read(_prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", read)


def test_questions_use_selected_database_and_show_actual_results(db, tmp_path, monkeypatch, capsys):
    # A missing default catches accidentally parsing or executing against another DB.
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "missing.db")
    feed(monkeypatch, "Any prop conflicts in Act 3?", "Which props are in Act 2 Scene 2?", "/quit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "4 continuity conflict(s) found" in output
    assert "C5 | S-3-1" in output
    assert "Macbeth's dagger" in output and "Basin of water" in output
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one() == 2


def test_clarification_and_refusal_allow_another_question(db, monkeypatch, capsys):
    feed(monkeypatch, "change the dagger to v2 from 1.5", "show props in act 9 scene 9",
         "Any conflicts in the whole production?", "exit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "[clarification]" in output and "Which prop do you mean" in output
    assert "[refused/NOT_FOUND]" in output
    assert "8 continuity conflict(s) found" in output


def test_demo_roles_preserve_approval_flow_across_sessions(db, monkeypatch, capsys):
    feed(monkeypatch, "Replace the cracked goblet with V1 from 3.4", "/quit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "[pending_approval/AUTHORITY_REQUIRED]" in output
    assert "AR-0001" in output
    feed(monkeypatch, "approve AR-0001", "/quit")
    assert main(["--db", str(db), "--role", "production_manager"]) == 0
    assert "[success]" in capsys.readouterr().out
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT status FROM approval_request WHERE id='AR-0001'")).scalar_one() == "approved"


def test_help_empty_input_and_eof_do_not_submit_requests(db, monkeypatch, capsys):
    feed(monkeypatch, "", "/help", "/unknown")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "Unknown command" in output and "Goodbye." in output
    with get_engine(db).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM audit_log")).scalar_one() == 0


def test_missing_database_is_not_created(tmp_path, capsys):
    db = tmp_path / "missing.db"
    assert main(["--db", str(db)]) == 1
    assert "Database not found" in capsys.readouterr().out
    assert not db.exists()


def test_broken_database_reports_failure_and_allows_exit(tmp_path, monkeypatch, capsys):
    db = tmp_path / "broken.db"
    db.write_bytes(b"not a sqlite database")
    feed(monkeypatch, "Any conflicts in Act 3?", "/quit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "[failed]" in output and "Goodbye." in output


def test_terminal_followups_and_reset(db, monkeypatch, capsys):
    feed(monkeypatch, "Any conflicts in Act 3?", "Only for the crown.", "/reset",
         "Only for the crown.", "/quit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "4 continuity conflict(s) found" in output
    assert "1 continuity conflict(s) found" in output
    assert "Conversation memory cleared" in output
    assert "[clarification]" in output


def test_terminal_clarification_answer_and_failed_operation_recovery(db, monkeypatch, capsys):
    feed(monkeypatch, "Which props are needed?", "Act 2 Scene 2",
         "Any conflicts in Act 9 Scene 9?", "Any conflicts in Act 4 Scene 2?", "/quit")
    assert main(["--db", str(db)]) == 0
    output = capsys.readouterr().out
    assert "Which scene?" in output and "Macbeth's dagger" in output
    assert "[refused/NOT_FOUND]" in output
    assert "No continuity conflicts found" in output
