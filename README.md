# Stage-Production Scene and Prop-Continuity Coordinator V2

Conversational AI (AIMLCZG521) - Assignment 1 - Group 55. Separate local version
for dialogue memory, ordered handoffs, architecture, use cases, tests and evaluation.
Start with [START_HERE.md](START_HERE.md) for VS Code commands and demonstrations.

A stage manager asks about scenes, performers and props in plain language. The assistant resolves the
question, checks that the action is allowed and consistent, runs a **deterministic** query or change, and
answers with a status that says exactly what happened: `success`, `simulated`, `pending_approval`,
`refused` or `failed`. A change introducing a new continuity conflict is refused
unless an authorised override explicitly accepts and lists it.

> **Version status:** terminal conversation memory and clarification completion are
> implemented, C5 replays ordered custody, and expanded tests and measured evidence
> are included. Architecture, use cases and reproduction methods are in `docs/`.
> Repository submission, final report, member records and recording remain separate tasks.

## Architecture in one paragraph

```
free text --> dialogue manager + nlu.parse --> ResolvedRequest --> engine.handle --> ResponseEnvelope
                 |                                                  |
        (clarification instead            G2 resolvable -> G1 authorised -> G3 continuity-safe
         of a guess)                      -> apply (transaction) -> audit row
```

* The **language layer never produces a fact**. Intent/slot extraction is rule-based against names loaded from
  the database; an optional local model (Ollama, `llama3.1:8b`) may only pick an intent label from a fixed list.
* Every scene, prop, conflict and count comes from **parameterised SQL** (SQLAlchemy Core). Model output never reaches `execute()`.
* Business rules (reset times, quick-change limits, role permissions) live in tables, not in `if` statements.
* Backend results use a `ResponseEnvelope`; unresolved input uses a `Clarification`
  model (`src/contracts.py`). Conversation state lives only in the active session.

## Prerequisites

Python 3.12 is the tested runtime for `requirements-lock.txt`. No model or API key
is needed for the terminal or evaluation. Ollama is an optional existing intent
fallback hook, disabled in the measured path.

## Setup

```bash
# Open this version's project folder in VS Code first.
python3 --version                    # select Python 3.12 for the tested lock
python3 -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
cp .env.example .env                 # placeholders only; the real .env is never committed
python -m src.data.build_db          # creates src/data/build/continuity.db and exports src/data/synthetic/*.csv
```

Optional local model (only for the NLU fallback):

```bash
ollama pull llama3.1:8b
```

## Run

```bash
python -m src.app                    # ask questions interactively in the terminal
python -m src.demo                   # scripted end-to-end run (works on a throw-away copy of the DB)
pytest                               # full test suite
pytest --cov=src --cov-report=term-missing
```

At `You:`, type a complete question such as `Any prop conflicts in Act 3?`.
Use `/help` for examples, `/reset` to clear conversation memory and `/quit` to
exit. Follow-up reads can reuse scope and filters, and clarification answers
complete missing slots. Completed writes are never replayed from memory.
Unlike the scripted demo, the terminal uses the configured database and saves
changes and audit records there.
Use `python -m src.app --role prop_master` or `--role production_manager` to
select another synthetic demo actor, or `--db PATH` to use another database.

For tests, evaluation, coverage and transcripts together, run `bash scripts/verify.sh`.
See [architecture](docs/architecture.md), [use cases](docs/use-cases.md),
[testing](docs/testing.md) and [evaluation methods](docs/evaluation.md).

Calling the engine directly:

```python
from src.contracts import ResolvedRequest
from src.engine import handle

req = ResolvedRequest(intent="check_continuity",
                      actor={"user_id": "U-01", "role": "stage_manager"},
                      scope={"level": "act", "id": "A-3"})
print(handle(req).model_dump_json(indent=2))
```

From text:

```python
from src.contracts import Actor
from src.data.db import get_engine
from src.nlu import parse
with get_engine().connect() as conn:
    result = parse("Any prop conflicts in Act 3?", Actor(user_id="U-01", role="stage_manager"), conn)
```
`parse` returns a `ResolvedRequest` or a `Clarification` (never a guess).

## Expected input / output

Input: `Replace the cracked goblet with V1 from 3.4`, as a stage manager.
Output: `pending_approval` (AUTHORITY_REQUIRED), approval request `AR-0001` raised, **nothing changed**.
The same text as the prop master gives `success`; a change that would create a new conflict gives
`refused` (CONTINUITY_CONFLICT) with the new conflicts listed.

## Layout

```
src/contracts.py      ResolvedRequest + ResponseEnvelope (shared by everyone)
src/config.py         paths and environment
src/engine.py         handle(): the single entry point (gates, transactions, audit)
src/data/             schema.sql, seed_data.py, seed.py, build_db.py, load_script_lines.py, synthetic/*.csv
src/continuity/       rules.py (C1-C5), queries.py
src/governance/       gates.py, audit.py, approvals.py, outbox.py
src/nlu/              parser.py, gazetteer.py, llm_fallback.py
src/dialogue/         session memory, follow-ups and clarification completion
src/app/              terminal question loop (python -m src.app)
src/evaluate.py       measured scenarios, NLU, continuity and read latency
tests/                ground_truth.sql, expected.json and the pytest files
docs/                 decisions.md, planted_conflicts.md, data_dictionary.md, er_diagram.md
evidence/ report/     screenshots, logs, and the technical report
```

## Conflict rules

| Code | Meaning |
|---|---|
| C1 | scene requires a prop version other than the one live at that point in the running order |
| C2 | same prop at different positions in adjacent scenes with too little reset time |
| C3 | a performer on two characters in one scene, or a too-quick change between scenes |
| C4 | a prop version consumed earlier is required again |
| C5 | a prop changes hands with no recorded handoff |

The seed plants exactly 8 known conflicts (`docs/planted_conflicts.md`); the tests require the engine to find exactly those.

## What is not done yet

* Screenshots from BITS Prayogshala, the report PDF, the video and `STREAM_LINK.txt`.
* Accurate member details/commits and integration into the shared submission repository.
* Independently collected language evaluation beyond the current development/regression sets.
* Phase II (needs faculty approval): image-aware prop inventory, semantic script search, real notifications.
  Hooks already present: `prop_version.image_path/image_hash/appearance_note`, `script_line`, `notification_outbox`.

## Limitations (current)

* One production, one current script revision (R3); older revisions are refused as stale.
* The script text is not loaded (`script_line` is empty); the 28-scene structure is authored.
* NLU is keyword/gazetteer based; unusual phrasing gets a clarification, not an answer.
* Memory is session-local and supports recognised follow-ups rather than arbitrary pronouns.
* C5 uses scene sequence and handoff row ID, without within-scene timestamps.
* The local-model fallback has only been tested through its failure path and a fake client.
* Notifications are dry runs: nothing is ever delivered.

## Team ownership

See `CONTRIBUTIONS.md`.

## AI assistance for this version

OpenAI Codex assisted with the dialogue wrapper, handoff repair, regression tests,
evaluation script and documentation. Existing baseline code came from the supplied
project. Results are generated by the included commands. Each member must review,
understand and accurately attribute their own eventual changes and verification.
