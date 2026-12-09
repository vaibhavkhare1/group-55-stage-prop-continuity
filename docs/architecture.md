# Architecture and dialogue design

The Group 55 assistant resolves conversational requests against one synthetic
Macbeth production. A terminal interface passes input through a session-local
dialogue manager to deterministic database queries and continuity checks.

## Component diagram and data flow

![Component architecture](architecture.svg)

```mermaid
flowchart LR
    User[Stage manager or prop team] --> CLI[Terminal input and response rendering]
    CLI --> Dialogue[Dialogue manager]
    Dialogue <--> Memory[Successful read context and pending clarification]
    Dialogue --> NLU[Keyword intent and database entity matching]
    NLU --> Complete{Complete request}
    Complete -->|No| Clarify[Ask for missing or ambiguous information]
    Clarify --> CLI
    Complete -->|Yes| Engine[Engine validation and permissions]
    Engine --> Reads[Scoped SQL reads and C1 to C5 checks]
    Engine --> Authority{Write authorised}
    Authority -->|Yes| Writes[Transactional change and before-after continuity check]
    Writes -->|New conflict without override| Rollback[Rollback and refusal]
    Authority -->|No| Approval[Pending approval]
    Engine <--> DB[(SQLite)]
    Engine --> Response[Audit and response envelope]
    Response --> CLI
```

NLU reads database names to resolve entities and never generates SQL. The engine
validates references before running an operation. Continuity checks run over
the production snapshot before results are filtered to a requested scene/act,
preserving cross-scene context. Both parsing and execution use the selected DB.

## Module interfaces

| Interface | Input | Output or effect |
|---|---|---|
| `DialogueManager.resolve` | Text and connection | Resolved request or clarification; no writes |
| `DialogueManager.remember` | Request and actual response | Saves successful read context |
| `nlu.parse` | Text, actor, connection | Validated intent/slots or clarification |
| `engine.handle` | Resolved request and DB path | Response envelope, audit record and permitted transaction |
| `rules.detect_all` | Connection and revision | Ordered C1-C5 findings |
| `queries.scenes_in_scope` | Connection and typed scope | Scene IDs in running order |
| `build_db.build` | New/reset DB path | Schema and synthetic seed; optional CSV exports |

Pydantic validates required slots and prohibits applied-data payloads in failed,
refused or pending responses. The terminal renders actual engine status.

## Dialogue state

Each session stores the last successful read and a pending request with its
clarification. Explicit scopes replace remembered scopes. A clarification answer
completes the pending request; a new complete operation replaces it. Failed
reads preserve the last successful scope. `/reset` clears memory but not DB data.

```mermaid
stateDiagram-v2
    [*] --> Empty
    Empty --> Waiting: Missing information
    Empty --> ReadContext: Successful read
    Waiting --> Waiting: Still incomplete
    Waiting --> ReadContext: Completed read succeeds
    Waiting --> Empty: Completed write
    ReadContext --> ReadContext: Supported follow-up
    ReadContext --> ReadContext: Failed read preserves valid context
    ReadContext --> Waiting: Clarification required
    ReadContext --> Empty: Explicit write or reset
    Waiting --> Empty: Reset
```

Completed writes and approvals cannot be replayed from memory by saying "again".
Pending writes still pass through engine permissions when completed. State is
private to the current Python session; it is not restored after exit.

## Transactions and ordered custody

Proposed writes run in a transaction. The engine compares finding identities
before and after; new conflicts cause rollback unless an authorised override
applies. Missing authority produces pending approval. Existing unrelated
conflicts do not automatically block a valid correction.

C5 replays custody by scene sequence and then handoff row ID within a scene.
`holder_start` is checked before transfers and `holder_end` afterwards. Transfers
in scenes without a prop requirement are offstage moves. A giver must match the
current known holder. A direct matching transfer cannot hide a later transfer
away. After reporting a mismatched scene endpoint, that endpoint becomes the
next reference, avoiding cascaded duplicate findings.

Row ID is the explicit within-scene ordering assumption; finer timing requires
an event-order field. The first known holder is a starting reference. Complete
multi-hop corrections can be loaded atomically in tests; individual CLI changes
remain subject to the engine's no-new-conflict gate.

## Technology and deployment decisions

| Choice | Reason | Trade-off |
|---|---|---|
| Python 3.12 and local virtual environment | Isolated, reproducible modules | Requires a suitable Python installation |
| CLI | Direct questions and easy execution recording | No graphical interface or remote service |
| SQLite and SQLAlchemy Core | Local persistence, parameterised queries and transactions | Sequential local workload; no concurrency claim |
| Pydantic | Validate requests and status payloads | Shared contract changes require coordination |
| Keyword and database-name NLU | Inspectable, no model download | Limited phrasing and pronouns |
| Session memory | Scope reuse and clarification completion | Restart clears conversation history |
| Optional Ollama hook | Can classify one intent label | Disabled in measured CLI/evaluation path |

Deployment is `python -m src.app` from the root. Domain changes, approvals and
audit records persist in the chosen SQLite DB. Synthetic role selection is a
demo convenience, not authenticated identity. Notifications are simulated.

## Sources

The supplied [assignment brief](reference/assignment-brief.pdf), pages 1-4,
defines architecture and conversational requirements; Group 55 is on page 6.
Domain tables and the synthetic scope are in `src/data/schema.sql` and
`src/data/seed_data.py`.
