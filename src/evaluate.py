"""Reproducible local evaluation; all execution uses disposable seeded databases.

    python -m src.evaluate --output evidence/evaluation.json --repeats 20
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib import metadata
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import tempfile
import time

from src import config
from src.continuity.rules import Snapshot, c5_broken_handoff, detect_all
from src.contracts import Actor, Clarification
from src.data.build_db import build
from src.data.db import get_engine
from src.data.seed_data import PLANTED_CONFLICTS
from src.dialogue.manager import DialogueManager
from src.engine import handle
from src.nlu import parse


SM = Actor(user_id="U-01", role="stage_manager")
PM = Actor(user_id="U-02", role="prop_master")

SCENARIOS = [
    ("UC1", "Scene prop lookup with clarification", SM, [
        ("Which props are needed?", dict(status="clarification")),
        ("Act 2 Scene 2", dict(status="success", props_count=4, scope_id="S-2-2")),
    ]),
    ("UC2", "Continuity check with remembered scope and prop", SM, [
        ("Any conflicts in Act 3?", dict(status="success", finding_count=4)),
        ("Only for the crown.", dict(status="success", finding_count=1, codes=["C5"], scope_id="A-3", prop_id="PR-005")),
        ("What about Act 2?", dict(status="success", finding_count=0, scope_id="A-2", prop_id="PR-005")),
    ]),
    ("UC3", "Authorised prop version change with slot filling", PM, [
        ("Change the goblet", dict(status="clarification")),
        ("V1", dict(status="clarification")),
        ("from 3.4", dict(status="success", changes_applied=1, scope_id="S-3-4", prop_id="PR-006")),
        ("Any conflicts in the whole production?", dict(status="success", finding_count=7)),
    ]),
    ("UC4", "Performer check with a new act", SM, [
        ("Is Ross double-booked in Act 2?", dict(status="success", finding_count=1, codes=["C3"])),
        ("What about Act 4?", dict(status="success", finding_count=0, scope_id="A-4", character="C-07")),
    ]),
    ("UC5", "Notification is explicitly simulated", SM, [
        ("Tell the prop master about the 3.4 conflict", dict(status="simulated", reason_code="NOT_DELIVERED", changes_applied=0)),
    ]),
    ("UC6", "Crown handoff resolves a conflict", SM, [
        ("Any conflicts in Act 3 Scene 1?", dict(status="success", finding_count=1, codes=["C5"])),
        ("Duncan passes the crown to Macbeth in 2.4", dict(status="success", changes_applied=1)),
        ("Any conflicts in Act 3 Scene 1?", dict(status="success", finding_count=0)),
        ("Any conflicts in the whole production?", dict(status="success", finding_count=7)),
    ]),
    ("N1", "Invalid scene followed by graceful recovery", SM, [
        ("Any conflicts in Act 9 Scene 9?", dict(status="refused", reason_code="NOT_FOUND", changes_applied=0)),
        ("Any conflicts in Act 4 Scene 2?", dict(status="success", finding_count=0)),
    ]),
    ("N2", "Ambiguous prop clarified and unsafe change refused", PM, [
        ("Change the dagger to V2 from 1.5", dict(status="clarification")),
        ("Macbeth's dagger", dict(status="refused", reason_code="CONTINUITY_CONFLICT", changes_applied=0,
                                 scope_id="S-1-5", prop_id="PR-001")),
    ]),
    ("N3", "Invalid giver is refused without applying the handoff", SM, [
        ("Macbeth passes the crown to Duncan in 2.4", dict(status="refused", reason_code="CONTINUITY_CONFLICT", changes_applied=0)),
        ("Any conflicts in the whole production?", dict(status="success", finding_count=8)),
    ]),
    ("N4", "Stage manager change requires approval", SM, [
        ("Replace the cracked goblet with V1 from 3.4", dict(status="pending_approval", reason_code="AUTHORITY_REQUIRED", changes_applied=0)),
        ("Any conflicts in the whole production?", dict(status="success", finding_count=8)),
    ]),
]


def flat_slots(request):
    if isinstance(request, Clarification):
        return {}
    out = {}
    if request.scope:
        out["scope"] = f"{request.scope.level}:{request.scope.id}"
    if request.prop:
        out["prop"] = request.prop.prop_id
        if request.prop.to_version:
            out["to"] = request.prop.to_version
        if request.prop.from_version:
            out["from"] = request.prop.from_version
    for key in ("character", "to_character", "request_ref", "decision"):
        if getattr(request, key):
            out[key] = getattr(request, key)
    if request.notify:
        out["notify"] = f"{request.notify.recipient_role}:{request.notify.topic}"
    return out


def score_sets(expected, actual):
    tp, fp, fn = len(expected & actual), len(actual - expected), len(expected - actual)
    precision = tp / (tp + fp) if tp + fp else (1.0 if not expected else 0.0)
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return dict(tp=tp, fp=fp, fn=fn, precision=precision, recall=recall, f1=f1)


def evaluate_nlu(db):
    cases = json.loads((config.ROOT / "tests/evaluation_utterances.json").read_text())
    correct = 0
    expected_slots, actual_slots, rows = set(), set(), []
    engine = get_engine(db)
    try:
        with engine.connect() as conn:
            for index, case in enumerate(cases):
                result = parse(case["text"], SM, conn)
                intent = "clarification" if isinstance(result, Clarification) else result.intent.value
                slots = flat_slots(result)
                correct += intent == case["intent"]
                expected_slots.update((index, key, value) for key, value in case["slots"].items())
                actual_slots.update((index, key, value) for key, value in slots.items())
                rows.append(dict(text=case["text"], expected_intent=case["intent"], actual_intent=intent,
                                 expected_slots=case["slots"], actual_slots=slots,
                                 passed=intent == case["intent"] and slots == case["slots"]))
    finally:
        engine.dispose()
    return dict(cases=len(cases), correct_intents=correct, intent_accuracy=correct / len(cases),
                slot_metrics=score_sets(expected_slots, actual_slots), results=rows,
                clarification_metrics=score_sets(
                    {i for i, row in enumerate(rows) if row["expected_intent"] == "clarification"},
                    {i for i, row in enumerate(rows) if row["actual_intent"] == "clarification"}),
                dataset_note="Additional fixed development/evaluation utterances authored after the baseline. "
                             "Failures informed parser repairs, so this is a regression score, not a held-out "
                             "generalisation estimate or independently collected user benchmark.")


def evaluate_seed(db):
    expected = {(c, scene, prop, performer) for c, scene, prop, performer, _ in PLANTED_CONFLICTS}
    engine = get_engine(db)
    try:
        with engine.connect() as conn:
            findings = detect_all(conn, config.CURRENT_REVISION)
    finally:
        engine.dispose()
    actual = {(f.code, f.scene, f.prop, f.performer) for f in findings}
    return dict(metrics=score_sets(expected, actual), expected_count=len(expected), actual_count=len(findings),
                duplicates=len(findings) - len(actual), by_rule=dict(Counter(f.code for f in findings)))


def evaluate_handoffs():
    cases = [
        ("direct", "C", [(2, "A", "C", 1)], []),
        ("valid multi-hop", "C", [(2, "A", "B", 1), (3, "B", "C", 2)], []),
        ("unordered input", "C", [(3, "B", "C", 1), (2, "A", "B", 2)], []),
        ("missing transfer", "C", [], [("S-1-4", "Alice", "Carol")]),
        ("transfer away after direct match", "C", [(2, "A", "C", 1), (3, "C", "B", 2)], [("S-1-4", "Bob", "Carol")]),
        ("wrong giver", "A", [(2, "B", "C", 1)], [("S-1-2", "Alice", "Bob")]),
        ("return trip", "A", [(2, "A", "B", 1), (3, "B", "A", 2)], []),
    ]
    rows = []
    for label, final_holder, handoffs, expected in cases:
        s = Snapshot()
        s.order = [dict(id=f"S-1-{i}", seq=i) for i in range(1, 5)]
        s.scenes = {scene["id"]: scene for scene in s.order}
        s.char_name = dict(A="Alice", B="Bob", C="Carol")
        s.scene_props = [dict(scene_id="S-1-1", prop_id="PR-X", holder_start="A", holder_end="A"),
                         dict(scene_id="S-1-4", prop_id="PR-X", holder_start=final_holder, holder_end=final_holder)]
        s.handoffs = [dict(seq=seq, id=row_id, scene_id=f"S-1-{seq}", prop_id="PR-X",
                           from_character=giver, to_character=receiver)
                      for seq, giver, receiver, row_id in handoffs]
        actual = [(f.scene, f.expected, f.found) for f in c5_broken_handoff(s)]
        rows.append(dict(case=label, expected=expected, actual=actual, passed=actual == expected))
    return dict(cases=len(rows), passed=sum(row["passed"] for row in rows), results=rows)


def execute_turn(session, question, engine, db):
    with engine.connect() as conn:
        request = session.resolve(question, conn)
    if isinstance(request, Clarification):
        return dict(status="clarification", message=request.question, candidates=request.candidates,
                    changes_applied=0, finding_count=0, props_count=0, codes=[])
    response = handle(request, db)
    session.remember(request, response)
    return dict(status=response.status.value, reason_code=response.reason_code, message=response.message,
                changes_applied=response.changes_applied, finding_count=len(response.findings),
                props_count=len(response.data.get("props", [])), codes=[f.code for f in response.findings],
                findings=[f.model_dump() for f in response.findings], data=response.data,
                audit_id=response.audit_id, approval_id=response.approval_id,
                scope_id=request.scope.id if request.scope else None,
                prop_id=request.prop.prop_id if request.prop else None, character=request.character)


def evaluate_scenarios(template, folder):
    results = []
    for scenario_id, title, actor, turns in SCENARIOS:
        db = folder / f"{scenario_id}.db"
        shutil.copy2(template, db)
        session, rows = DialogueManager(actor), []
        engine = get_engine(db)
        try:
            for question, expected in turns:
                actual = execute_turn(session, question, engine, db)
                passed = all(actual.get(key) == value for key, value in expected.items())
                rows.append(dict(question=question, expected=expected, actual=actual, passed=passed))
        finally:
            engine.dispose()
        results.append(dict(id=scenario_id, title=title, role=actor.role, turns=rows,
                            passed=all(row["passed"] for row in rows)))
    return dict(cases=len(results), passed=sum(row["passed"] for row in results), results=results)


def benchmark(template, folder, repeats):
    rows = []
    for index, question in enumerate(["Any conflicts in the whole production?", "Which props are in Act 2 Scene 2?"]):
        db = folder / f"latency-{index}.db"
        shutil.copy2(template, db)
        engine = get_engine(db)
        measurements = []
        try:
            for run in range(repeats + 2):
                session = DialogueManager(SM)
                start = time.perf_counter()
                actual = execute_turn(session, question, engine, db)
                elapsed = (time.perf_counter() - start) * 1000
                if actual["status"] != "success":
                    raise RuntimeError("Benchmark request failed")
                if run >= 2:
                    measurements.append(elapsed)
        finally:
            engine.dispose()
        rows.append(dict(question=question, repetitions=repeats, warmup=2, unit="milliseconds",
                         mean=statistics.fmean(measurements), median=statistics.median(measurements),
                         p95=statistics.quantiles(measurements, n=100, method="inclusive")[94],
                         min=min(measurements), max=max(measurements),
                         stdev=statistics.stdev(measurements), samples=measurements))
    return dict(method="perf_counter around dialogue resolution, engine execution and audit write; "
                       "startup, DB build and terminal rendering excluded; sequential local requests", results=rows)


def conversation_metrics(scenarios):
    # Explicit turns requiring reuse of earlier information, with scope/entity
    # identities included in the expectations rather than counts alone.
    context_turns = {("UC1", 1), ("UC2", 1), ("UC2", 2), ("UC3", 2), ("UC4", 1), ("N2", 1)}
    context = []
    nonexecuted = []
    for scenario in scenarios["results"]:
        for index, turn in enumerate(scenario["turns"]):
            if (scenario["id"], index) in context_turns:
                context.append(turn["passed"])
            if turn["expected"]["status"] in {"refused", "pending_approval", "simulated", "failed"}:
                actual = turn["actual"]
                nonexecuted.append(actual["status"] == "success" or actual["changes_applied"] != 0)
    return dict(context_carryover=dict(cases=len(context), passed=sum(context),
                                      success_rate=sum(context) / len(context) if context else None),
                false_success=dict(cases=len(nonexecuted), false_claims=sum(nonexecuted),
                                   rate=sum(nonexecuted) / len(nonexecuted) if nonexecuted else None))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=config.ROOT / "evidence/evaluation.json")
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args(argv)
    if args.repeats < 5:
        parser.error("--repeats must be at least 5")
    webhook = os.environ.pop("NOTIFY_WEBHOOK_URL", None)
    try:
        with tempfile.TemporaryDirectory(prefix="continuity-evaluation-") as temp:
            folder = Path(temp)
            template = folder / "seed.db"
            counts = build(template, export_csv=False)
            nlu = evaluate_nlu(template)
            seed = evaluate_seed(template)
            chains = evaluate_handoffs()
            scenarios = evaluate_scenarios(template, folder)
            conversation = conversation_metrics(scenarios)
            latency = benchmark(template, folder, args.repeats)
    finally:
        if webhook is not None:
            os.environ["NOTIFY_WEBHOOK_URL"] = webhook
    gates = dict(seed_exact=seed["metrics"]["f1"] == 1 and seed["duplicates"] == 0,
                 handoff_regressions=chains["passed"] == chains["cases"],
                 scenario_success=scenarios["passed"] == scenarios["cases"],
                 context_carryover=conversation["context_carryover"]["success_rate"] == 1,
                 zero_false_success=conversation["false_success"]["rate"] == 0,
                 intent_accuracy_at_least_90_percent=nlu["intent_accuracy"] >= .9,
                 slot_f1_at_least_90_percent=nlu["slot_metrics"]["f1"] >= .9,
                 local_read_p95_under_500ms=all(row["p95"] < 500 for row in latency["results"]))
    versions = {name: metadata.version(name) for name in
                ["sqlalchemy", "pydantic", "pandas", "python-dotenv", "rich", "ollama", "pytest", "pytest-cov"]}
    source_files = sorted(path for directory in (config.ROOT / "src", config.ROOT / "tests")
                          for path in directory.rglob("*")
                          if path.is_file() and path.suffix in {".py", ".sql", ".json"})
    source_files += [config.ROOT / "requirements-lock.txt", config.ROOT / "pytest.ini"]
    hashes = {str(path.relative_to(config.ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in source_files}
    report = dict(measured_at_utc=datetime.now(timezone.utc).isoformat(),
                  source_files_sha256=hashes,
                  source_fingerprint=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                  environment=dict(python=platform.python_version(), platform=platform.platform(),
                                   architecture=platform.machine(), libraries=versions,
                                   mode="deterministic rules; use_llm=False", model_id=None,
                                   quantization=None, inference_framework=None, batch_size=1,
                                   revision=config.CURRENT_REVISION, rule_set=config.RULE_SET),
                  dataset_counts=counts, nlu=nlu, seeded_continuity=seed, handoff_cases=chains,
                  scenarios=scenarios, conversational_metrics=conversation, latency=latency, acceptance_checks=gates,
                  all_acceptance_checks_pass=all(gates.values()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    lines = ["Executed scenario transcripts", "", "Each scenario starts on a fresh seeded database.", ""]
    for scenario in scenarios["results"]:
        lines += [f"{scenario['id']} {scenario['title']} [{scenario['role']}]", ""]
        for turn in scenario["turns"]:
            actual = turn["actual"]
            lines += [f"You: {turn['question']}", f"Assistant [{actual['status']}]: {actual['message']}"]
            lines += [f"  {f['code']} {f['scene']}: {f['detail']}" for f in actual.get("findings", [])]
            for prop in actual.get("data", {}).get("props", []):
                lines.append(f"  {prop['name']}: required {prop['required_version']}, live {prop['live_version']}")
            lines += ["Expected: " + json.dumps(turn["expected"]), f"Result: {'PASS' if turn['passed'] else 'FAIL'}", ""]
    transcript_path = args.output.with_name("scenario_transcripts.txt")
    transcript_path.write_text("\n".join(lines) + "\n")
    print(f"Evaluation saved: {args.output}")
    print(f"Transcripts saved: {transcript_path}")
    print(f"Scenarios: {scenarios['passed']}/{scenarios['cases']}; handoff cases: {chains['passed']}/{chains['cases']}")
    print(f"NLU accuracy: {nlu['intent_accuracy']:.3f}; slot F1: {nlu['slot_metrics']['f1']:.3f}")
    for row in latency["results"]:
        print(f"Read latency: mean={row['mean']:.2f} ms, p95={row['p95']:.2f} ms, n={row['repetitions']}")
    print("Acceptance checks: " + ("PASS" if all(gates.values()) else "FAIL (inspect evaluation.json)"))
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
