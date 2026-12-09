# Streamlit web interface

`app.py` (project root) is a browser chat interface over the same backend the
terminal uses. It adds **no** NLU, SQL, continuity rule, permission or approval
logic of its own. No API key, model download or internet connection is needed
after installation.

## 1. Setup

Python 3.12 is the tested runtime for `requirements-lock.txt`.

### Windows (PowerShell)

```powershell
cd path\to\stage-prop-continuity-v2
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
# If activation is blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
Copy-Item .env.example .env
python -m src.data.build_db          # first time only: see the warning below
python -m streamlit run app.py
```

### macOS / Linux

```bash
cd path/to/stage-prop-continuity-v2
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
cp .env.example .env
python -m src.data.build_db          # first time only: see the warning below
python -m streamlit run app.py
```

Then open **http://localhost:8501** (Streamlit normally opens it for you).
Stop the server with `Ctrl+C` in the terminal.

`python -m streamlit` is used instead of plain `streamlit` so the virtual
environment's interpreter is always the one that runs the app.

### Database behaviour

* The app uses the database named by `CONTINUITY_DB` in `.env`
  (default `src/data/build/continuity.db`).
* If that file **does not exist**, the app builds a fresh seeded one on first
  page load, using the existing `src.data.build_db.build()` (without
  re-exporting the CSVs). If the file **exists**, it is used as-is and is never
  erased by the app.
* `python -m src.data.build_db` **deletes and rebuilds** the database: all
  approvals, applied changes, outbox rows and audit rows are lost. Run it only
  when you want a clean demo state.
* For a disposable demo database:

  ```bash
  # macOS/Linux
  CONTINUITY_DB=src/data/build/practice.db python -m streamlit run app.py
  ```
  ```powershell
  # Windows PowerShell
  $env:CONTINUITY_DB = "src/data/build/practice.db"; python -m streamlit run app.py
  ```

### Server settings

`.streamlit/config.toml` binds the server to `localhost` only, turns off
Streamlit usage statistics and hides the developer toolbar. The demo roles are
not authentication, so do not expose the app on a network.

## 2. Using the interface

* **Sidebar, Demo role:** stage manager (U-01), prop master (U-02),
  production manager (U-03). These are synthetic users from the seed data,
  **not** a login. Changing role starts a fresh conversation (new
  `DialogueManager`, empty history); database records are untouched.
* **Chat input:** type a question. `/reset` clears conversation memory,
  `/help` shows usage.
* **Suggested questions:** one click sends the question as if typed. Write
  suggestions are labelled. They still go through every engine gate.
* **Clarifications** are shown with a violet badge. Reply with the missing
  detail; when the backend offers candidates (for example two daggers), they
  appear as buttons on the latest message.
* **Responses** show the status badge (`success`, `simulated`,
  `pending_approval`, `refused`, `failed`, plus a reason code), the engine's
  message, tables for continuity findings, prop requirements and cast, and the
  approval request ID, audit ID and request ID when returned. The raw envelope
  (including provenance) is in the expander.
* **Reset conversation** clears memory and the visible history only.

### Sample questions (fresh database)

| Role | Type | Expected |
|---|---|---|
| any | `Any prop conflicts in Act 3?` | success, 4 findings (C5, C1, C2, C3) |
| any | `Only for the crown.` (follow-up) | success, 1 finding (C5, S-3-1) |
| any | `What about Act 2?` (follow-up) | success, 0 crown findings |
| any | `all props` (follow-up) | prop filter removed |
| any | `Which props are needed?` then `Act 2 Scene 2` | clarification, then 4 props + cast table |
| any | `Is Ross double-booked in act 2?` | success, P-07 (Ross, Old Man), 1 C3 finding |
| any | `Any conflicts in the whole production?` | success, 8 findings |
| any | `show props in act 9 scene 9` | refused / NOT_FOUND |
| stage manager | `Replace the cracked goblet with V1 from 3.4` | pending_approval / AUTHORITY_REQUIRED, AR-0001 |
| stage manager | `Notify the prop master about conflicts in act 3` | simulated / NOT_DELIVERED |
| stage manager | `approve AR-0001` | refused / NOT_AUTHORISED |
| production manager | `approve AR-0001` | success, AR-0001 approved and applied |
| prop master | `change the dagger to V2 from 1.5`, then click `Macbeth's dagger` | clarification, then refused / CONTINUITY_CONFLICT |

Approval IDs count up across the life of a database, so on a used database
the next request may be `AR-0002` or later.

## 3. Request-to-response flow

```
browser text / button
  -> app.run_turn()
     -> DialogueManager.resolve(text, conn)     src/dialogue/manager.py
          uses nlu.parse() + Gazetteer           src/nlu/ (rule-based, no LLM)
          applies follow-up context / pending clarification
        = Clarification  -> shown; manager keeps it pending; nothing executed
        = ResolvedRequest
     -> engine.handle(request, db_path)          src/engine.py (single entry point)
          G2 resolvable -> reads: parameterised SQL + rules C1-C5
                        -> writes: G1 authorised (role_permission table)
                                   -> not allowed: approval request AR-xxxx (pending_approval)
                                   -> G3: apply in a transaction, recompute C1-C5,
                                          roll back if a new conflict appears (refused)
          audit row written for every request -> ResponseEnvelope
     -> DialogueManager.remember(request, response)  (only successful reads become context)
  -> stored in st.session_state.messages, rendered as badge + tables
```

Streamlit re-runs the script on every interaction. A question is executed only
on the run in which it was submitted; later reruns redraw the stored history,
so completed writes are never re-sent.

## 4. Manual verification checklist

Use a fresh database (`python -m src.data.build_db`, or a new `CONTINUITY_DB`
path) and record the result of each step.

**Startup**
- [ ] Rename or remove the database file, start the app: a green notice says a
      fresh database was built; the file exists afterwards.
- [ ] Restart the app with that file present: no build notice; earlier data is still there.
- [ ] Page shows title, description, role selector, suggested questions and chat input.
- [ ] No API key or network access was required.

**Reads, follow-ups and clarification (stage manager)**
- [ ] `Any prop conflicts in Act 3?` → success, findings table with 4 rows, audit ID shown.
- [ ] `Only for the crown.` → 1 row (C5, S-3-1).
- [ ] `What about Act 2?` → success, 0 findings.
- [ ] `Which props are needed?` → clarification badge; `Act 2 Scene 2` → prop table (4 rows) and cast table.
- [ ] `Is Ross double-booked in act 2?` → success, performer P-07 (Ross, Old Man), 1 C3 finding.
- [ ] `Any conflicts in Act 3?`, then `What about Act 9 Scene 9?` → refused / NOT_FOUND; then `Only for the crown` → 1 finding in S-3-1..S-3-6 (the failed read did not replace the context).

**Governance**
- [ ] Stage manager: goblet change → pending_approval, AR ID shown, changes applied 0.
- [ ] Stage manager: `approve AR-0001` → refused / NOT_AUTHORISED.
- [ ] Stage manager: notify → simulated, outbox number shown, "NOT sent".
- [ ] Switch to production manager → history is empty (fresh conversation).
- [ ] Production manager: `approve AR-0001` → success, approved; repeating it → refused / ALREADY_DECIDED.
- [ ] Prop master: `change the dagger to V2 from 1.5` → candidate buttons; click `Macbeth's dagger` → refused / CONTINUITY_CONFLICT with findings listed.

**Reset and reruns**
- [ ] `/reset` or the button → "Conversation memory cleared"; `Only for the crown.` now gets a clarification.
- [ ] After a write, click elsewhere / expand an expander: no new audit ID appears (no replay).
- [ ] Refreshing the browser tab starts an empty conversation (session-local memory).

**Persistence** (after stopping the app)

```bash
python -c "import sqlite3; c=sqlite3.connect('src/data/build/continuity.db'); print(c.execute('select count(*) from audit_log').fetchone()); print(c.execute('select id, status from approval_request').fetchall())"
```
- [ ] Audit row count equals the number of questions sent to the engine (clarifications and `/` commands add none).
- [ ] Approval requests show the expected statuses.
- [ ] Restart the app: the sidebar's "Next audit request ID" continues from the previous value.

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| `streamlit` not recognised | Activate the venv, or use `python -m streamlit run app.py`; reinstall with `python -m pip install -r requirements-lock.txt`. |
| `ModuleNotFoundError: No module named 'src'` | Run from the project root (the folder that contains `app.py`). |
| PowerShell refuses `Activate.ps1` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, or call `.venv\Scripts\python.exe -m streamlit run app.py`. |
| Port 8501 in use | `python -m streamlit run app.py --server.port 8502`. |
| "Database unavailable" or every answer `failed` | The file at `CONTINUITY_DB` is not a valid database. Rename it, or run `python -m src.data.build_db` (erases it). |
| Approval ID in the table is not `AR-0001` | The database has earlier approvals. Use the ID shown, or rebuild. |
| Lock install fails on a different Python | Use Python 3.12, or install from `requirements.txt` (unpinned). |

## 6. Assumptions and limitations

* **Tested environment:** Linux, Python 3.12, Streamlit 1.68.0, via automated
  `AppTest` tests (`tests/test_streamlit_app.py`) and a headless-browser check.
  Windows and macOS commands are written for those platforms but were not run on them.
* Lock entries for Streamlit and its dependencies were frozen on Linux. Pip
  still resolves platform-only extras (for example `colorama` on Windows).
* **Demo roles are not authentication.** Anyone who can open the page can pick
  the production manager. The server binds to localhost for this reason.
* **Memory is per browser session.** A page refresh, a new tab or a role change
  starts an empty conversation, as the terminal does on exit.
* **Concurrent writers:** the existing backend numbers approval requests with
  `COUNT(*)+1` and request IDs with `MAX(id)+1`. Two tabs writing at the same
  moment against one database could collide. Use one tab for the demo.
* Candidate buttons appear only on the latest clarification. Older ones would
  answer a question that is no longer pending.
* All language limits of the backend still apply: keyword and gazetteer NLU,
  recognised follow-ups only (no arbitrary pronouns), unusual phrasing gets a
  clarification. The optional Ollama fallback is not used by the dialogue
  manager or this UI.
* Notifications remain dry runs; nothing is delivered.
