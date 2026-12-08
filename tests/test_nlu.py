"""Step 10: intent accuracy, slot F1, clarification on vague input, every output validates."""
import pytest

from src.contracts import Clarification, ResolvedRequest, Status
from src.data.db import get_engine
from src.engine import handle
from src.nlu import parse
from tests.conftest import MG, PM, SM

# (utterance, intent, flat slots expected in the ResolvedRequest)
LABELLED = [
    ("Which props are in Act 2 Scene 2?", "lookup_scene_props", {"scope": "scene:S-2-2"}),
    ("show me the props for 3.4", "lookup_scene_props", {"scope": "scene:S-3-4"}),
    ("what do we need in act 1, scene 5", "lookup_scene_props", {"scope": "scene:S-1-5"}),
    ("list props in scene 5.8", "lookup_scene_props", {"scope": "scene:S-5-8"}),
    ("Any prop conflicts in Act 3?", "check_continuity", {"scope": "act:A-3"}),
    ("check continuity for the whole production", "check_continuity", {"scope": "production:P-01"}),
    ("are there problems in 3.4", "check_continuity", {"scope": "scene:S-3-4"}),
    ("any conflicts with the crown in the entire production", "check_continuity", {"scope": "production:P-01", "prop": "PR-005"}),
    ("Is Lady Macbeth double-booked in 5.1?", "check_performer", {"character": "C-02", "scope": "scene:S-5-1"}),
    ("is Ross double booked in act 2", "check_performer", {"character": "C-07", "scope": "act:A-2"}),
    ("quick change problem for Murderer 2 in 3.4", "check_performer", {"character": "C-19", "scope": "scene:S-3-4"}),
    ("Replace the cracked goblet with V2 from 3.4", "log_prop_change", {"prop": "PR-006", "to": "V2", "scope": "scene:S-3-4"}),
    ("swap Macbeth's sword to version 2 from 5.7", "log_prop_change", {"prop": "PR-012", "to": "V2", "scope": "scene:S-5-7"}),
    ("change the goblet from V2 to V1 starting 3.4", "log_prop_change", {"prop": "PR-006", "from": "V1" if False else "V2", "to": "V1", "scope": "scene:S-3-4"}),
    ("update the chalice to v1 from act 3 scene 4", "log_prop_change", {"prop": "PR-006", "to": "V1", "scope": "scene:S-3-4"}),
    ("Macbeth hands the crown to Malcolm in 5.8", "log_handoff", {"prop": "PR-005", "character": "C-01", "to_character": "C-06", "scope": "scene:S-5-8"}),
    ("Duncan passes the crown to Macbeth in 2.4", "log_handoff", {"prop": "PR-005", "character": "C-05", "to_character": "C-01", "scope": "scene:S-2-4"}),
    ("Tell the prop master about the 3.4 conflict", "notify_team", {"notify": "prop_master:continuity conflict", "scope": "scene:S-3-4"}),
    ("notify the production manager about act 3 problems", "notify_team", {"notify": "production_manager:continuity conflict", "scope": "act:A-3"}),
    ("let the stage manager know", "notify_team", {"notify": "stage_manager:general update"}),
    ("approve AR-2", "approve_request", {"request_ref": "AR-0002", "decision": "approve"}),
    ("reject ar-0007", "approve_request", {"request_ref": "AR-0007", "decision": "reject"}),
]


def flatten(r: ResolvedRequest) -> dict:
    d = {}
    if r.scope:
        d["scope"] = f"{r.scope.level}:{r.scope.id}"
    if r.prop:
        d["prop"] = r.prop.prop_id
        if r.prop.to_version:
            d["to"] = r.prop.to_version
        if r.prop.from_version:
            d["from"] = r.prop.from_version
    for k in ("character", "to_character", "request_ref", "decision"):
        if getattr(r, k):
            d[k] = getattr(r, k)
    if r.notify:
        d["notify"] = f"{r.notify.recipient_role}:{r.notify.topic}"
    return d


@pytest.fixture()
def conn(db):
    with get_engine(db).connect() as c:
        yield c


def test_intent_accuracy_and_slot_f1(conn, capsys):
    correct = tp = fp = fn = 0
    for utt, intent, slots in LABELLED:
        r = parse(utt, SM, conn)
        assert isinstance(r, ResolvedRequest), f"clarified instead of parsing: {utt!r} -> {r}"
        correct += r.intent.value == intent
        got = flatten(r)
        tp += sum(1 for k, v in slots.items() if got.get(k) == v)
        fp += sum(1 for k, v in got.items() if slots.get(k) != v)
        fn += sum(1 for k, v in slots.items() if got.get(k) != v)
    acc = correct / len(LABELLED)
    p, rcl = tp / (tp + fp), tp / (tp + fn)
    f1 = 2 * p * rcl / (p + rcl)
    print(f"\nNLU labelled set: n={len(LABELLED)} intent accuracy={acc:.3f} slot P={p:.3f} R={rcl:.3f} F1={f1:.3f}")
    assert acc >= 0.95 and f1 >= 0.95


VAGUE = ["check it", "change the cup", "change the dagger to v2 from 1.5", "tell them", "any conflicts?",
         "who hands what", "swap the sword to version 2 from act 3 scene 1", "what's in the scene?",
         "is she double-booked", "do the thing", "notify about the 3.4 conflict", ""]


@pytest.mark.parametrize("utt", VAGUE)
def test_vague_input_gets_a_clarification_not_a_guess(utt, conn):
    r = parse(utt, SM, conn)
    assert isinstance(r, Clarification) and r.question.endswith(("?", "."))


def test_ambiguous_prop_lists_candidates(conn):
    r = parse("change the dagger to v2 from 1.5", SM, conn)
    assert set(r.candidates) == {"Macbeth's dagger", "Grooms' daggers"} and r.missing_slots == ["prop"]


def test_unknown_scene_parses_but_engine_refuses(conn, db):
    r = parse("show props in act 9 scene 9", SM, conn)
    assert isinstance(r, ResolvedRequest)
    env = handle(r, db)
    assert env.status == Status.REFUSED and env.reason_code == "NOT_FOUND"


def test_model_unavailable_degrades_to_clarification(conn, monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")      # nothing listens here
    r = parse("do the thing", SM, conn, use_llm=True)
    assert isinstance(r, Clarification)


def test_llm_label_is_only_accepted_from_the_fixed_list(conn, monkeypatch):
    import src.nlu.llm_fallback as fb

    class FakeClient:
        def __init__(self, *a, **k): ...
        def chat(self, **k):
            return {"message": {"content": '{"intent": "drop_all_tables"}'}}
    import types, sys
    monkeypatch.setitem(sys.modules, "ollama", types.SimpleNamespace(Client=FakeClient))
    assert fb.classify_intent("anything") is None


def test_end_to_end_text_to_envelope(conn, db):
    r = parse("Replace the cracked goblet with V1 from 3.4", PM, conn)
    env = handle(r, db)
    assert env.status == Status.SUCCESS and env.changes_applied == 1
    r2 = parse("Replace the goblet with V1 from 3.4", SM, conn)
    assert handle(r2, db).status in (Status.REFUSED, Status.PENDING_APPROVAL)


def test_every_parsed_output_validates_against_the_contract(conn):
    for utt, _, _ in LABELLED:
        r = parse(utt, MG, conn)
        assert ResolvedRequest.model_validate(r.model_dump()) == r
