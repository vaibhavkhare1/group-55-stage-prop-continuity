# Data Dictionary (Data and Domain Model)

Full DDL: `src/data/schema.sql`. Visual model: `docs/er_diagram.md`.

ID conventions: scene `S-<act>-<scene>`, act `A-<n>`, production `P-<nn>`, prop `PR-nnn`,
character `C-nn`, performer `P-nn`, user `U-nn`, approval `AR-nnnn`, audit `au_nnnn`, request `rq_nnnn`.

## Data source and privacy statement

- **Script structure**: 28 scenes across 5 acts follow Shakespeare's *Macbeth* (public domain). Scene titles are short descriptive labels authored for this project.
- **Synthetic layer**: All performers (`Performer 01`..`Performer 14`), casting, props, versions, requirements, handoffs, users, permissions, and rules are synthetic and deterministic (no randomness, no real people, no personal data, no credentials).
- **Script revisions**: Three revisions (`R1`, `R2`, `R3`) exist in `script_revision`, with `R3` marked `is_current = 1`. In Phase I, seeded timeline and handoff rows belong to `R3`; `R1` and `R2` are superseded placeholders used to verify stale-revision refusal.

---

## Table summary

| Group | Table | Seed rows | Purpose | Origin |
|---|---|---:|---|---|
| Script | `production` | 1 | Production metadata (`P-01`) | seed |
| Script | `script_revision` | 3 | Script revisions (`R1`, `R2`, `R3` current) | seed |
| Script | `scene` | 28 | Running order (`seq` 1..28), location, transition minutes | seed |
| Script | `script_line` | 0 | Script text lines (Phase II semantic-search hook) | optional loader |
| Cast & props | `character` | 27 | Named characters in the play | seed |
| Cast & props | `performer` | 14 | Synthetic performers (some double/triple cast) | seed |
| Cast & props | `casting` | 27 | Maps each character to exactly one performer | seed |
| Cast & props | `scene_cast` | 108 | Which characters appear on stage in each scene | seed |
| Cast & props | `prop` | 30 | Physical props and their category | seed |
| Cast & props | `prop_version` | 36 | Versions per prop (`V1`, `V2`, ...); Phase II image hooks | seed |
| Cast & props | `prop_timeline` | 36 | Which prop version is live from a given `seq` onward | seed + runtime |
| Cast & props | `scene_prop` | 68 | Scene prop requirements (version, holders, states, position) | seed |
| Cast & props | `prop_handoff` | 3 | Recorded prop transfers between characters | seed + runtime |
| Governance | `app_user` | 4 | Synthetic users and their roles | seed |
| Governance | `role_permission` | 18 | Role-to-action permission matrix | seed |
| Governance | `business_rule` | 3 | Configurable rule thresholds (`rules-v1`) | seed |
| Governance | `approval_request` | 0 | Pending/approved/rejected authority or override requests | runtime |
| Governance | `audit_log` | 0 | Immutable log of every request, including refusals | runtime |
| Outbound | `notification_outbox` | 0 | Dry-run notifications (`simulated` or `failed`, never sent) | runtime |

---

## Column-level dictionary

### 1. Script tables
- **`production`**: `id` (TEXT PK), `title` (TEXT NOT NULL), `source_note` (TEXT).
- **`script_revision`**: `id` (TEXT PK), `production_id` (TEXT FK -> `production.id`), `label` (TEXT), `is_current` (INTEGER NOT NULL DEFAULT 0), `note` (TEXT).
- **`scene`**: `id` (TEXT PK, `S-<act>-<scene>`), `production_id` (TEXT FK), `act_no` (INTEGER NOT NULL), `scene_no` (INTEGER NOT NULL), `seq` (INTEGER NOT NULL UNIQUE, gapless `1..28`), `title` (TEXT), `location` (TEXT), `transition_min_after` (INTEGER NOT NULL DEFAULT 1; `8` at act breaks, `1` otherwise). Unique constraint on `(act_no, scene_no)`.
- **`script_line`** *(Phase II hook, empty in Phase I)*: `line_id` (TEXT PK), `scene_id` (TEXT FK -> `scene.id`), `seq` (INTEGER NOT NULL), `character` (TEXT), `text` (TEXT NOT NULL).

### 2. Cast and prop tables
- **`character`**: `id` (TEXT PK, `C-nn`), `name` (TEXT NOT NULL UNIQUE).
- **`performer`**: `id` (TEXT PK, `P-nn`), `name` (TEXT NOT NULL UNIQUE).
- **`casting`**: `performer_id` (TEXT PK, FK -> `performer.id`), `character_id` (TEXT PK, FK -> `character.id`, UNIQUE).
- **`scene_cast`**: `scene_id` (TEXT PK, FK -> `scene.id`), `character_id` (TEXT PK, FK -> `character.id`). Indexed on `character_id`.
- **`prop`**: `id` (TEXT PK, `PR-nnn`), `name` (TEXT NOT NULL UNIQUE), `category` (TEXT).
- **`prop_version`**: `prop_id` (TEXT PK, FK -> `prop.id`), `version` (TEXT PK, e.g. `V1`, `V2`), `description` (TEXT), `image_path` (TEXT, Phase II hook), `image_hash` (TEXT, Phase II hook), `appearance_note` (TEXT, Phase II hook).
- **`prop_timeline`**: `id` (INTEGER PK AUTOINCREMENT), `prop_id` (TEXT NOT NULL), `version` (TEXT NOT NULL), `effective_from_seq` (INTEGER NOT NULL), `script_revision` (TEXT FK -> `script_revision.id`), `logged_by` (TEXT), `logged_at` (TEXT). Composite FK `(prop_id, version)` -> `prop_version(prop_id, version)`. Indexed on `(prop_id, effective_from_seq)`.
- **`scene_prop`**: `scene_id` (TEXT PK, FK -> `scene.id`), `prop_id` (TEXT PK, FK -> `prop.id`), `required_version` (TEXT NOT NULL), `holder_start` (TEXT FK -> `character.id`, nullable), `holder_end` (TEXT FK -> `character.id`, nullable), `state_in` (TEXT NOT NULL DEFAULT `'intact'`), `state_out` (TEXT NOT NULL DEFAULT `'intact'`; `'consumed'` triggers C4 if reused), `placed_at` (TEXT). Composite FK `(prop_id, required_version)` -> `prop_version(prop_id, version)`. Indexed on `prop_id`.
- **`prop_handoff`**: `id` (INTEGER PK AUTOINCREMENT), `prop_id` (TEXT FK -> `prop.id`), `from_character` (TEXT FK -> `character.id`), `to_character` (TEXT FK -> `character.id`), `scene_id` (TEXT FK -> `scene.id`), `script_revision` (TEXT FK -> `script_revision.id`), `logged_by` (TEXT).

### 3. Governance and outbound tables
- **`app_user`**: `id` (TEXT PK, `U-nn`), `name` (TEXT NOT NULL), `role` (TEXT NOT NULL).
- **`role_permission`**: `role` (TEXT PK), `action` (TEXT PK), `allowed` (INTEGER NOT NULL, `0` or `1`).
- **`business_rule`**: `rule_set` (TEXT PK, e.g. `rules-v1`), `key` (TEXT PK), `value` (TEXT NOT NULL), `description` (TEXT).
- **`approval_request`**: `id` (TEXT PK, `AR-nnnn`), `created_at` (TEXT NOT NULL), `requester_id` (TEXT NOT NULL), `action` (TEXT NOT NULL), `payload_json` (TEXT NOT NULL), `status` (TEXT NOT NULL: `pending | approved | rejected`), `reason` (TEXT), `decided_by` (TEXT), `decided_at` (TEXT).
- **`audit_log`**: `id` (INTEGER PK AUTOINCREMENT), `ts` (TEXT NOT NULL), `request_id` (TEXT NOT NULL), `actor_id` (TEXT NOT NULL), `role` (TEXT NOT NULL), `intent` (TEXT NOT NULL), `status` (TEXT NOT NULL), `reason_code` (TEXT), `detail_json` (TEXT).
- **`notification_outbox`**: `id` (INTEGER PK AUTOINCREMENT), `ts` (TEXT NOT NULL), `recipient_role` (TEXT NOT NULL), `topic` (TEXT NOT NULL), `body` (TEXT NOT NULL), `status` (TEXT NOT NULL: `simulated | failed`), `request_id` (TEXT).

---

## Data module interfaces

| Module / Function | Inputs | Outputs / Side effects |
|---|---|---|
| `src/data/db.py::get_engine(db_path=None)` | Optional SQLite path (defaults to `config.DB_PATH`) | Returns SQLAlchemy `Engine` with `PRAGMA foreign_keys = ON` on every connection |
| `src/data/seed.py::seed(conn)` | Open SQLAlchemy connection | Inserts deterministic production, cast, prop, timeline, handoff, user, permission, and rule rows |
| `src/data/build_db.py::build(db_path=None, export_csv=True)` | Optional DB path, `export_csv` flag | Deletes existing DB, executes `schema.sql`, runs `seed()`, optionally exports 13 synthetic CSVs, returns table row-count dict |
| `src/contracts.py::ResolvedRequest` | Intent, actor, scope/prop/character/notify slots | Validated Pydantic request model; raises `ValidationError` if required slots or ID patterns fail |
| `src/contracts.py::ResponseEnvelope` | Status, message, findings, data, changes_applied, provenance, IDs | Validated Pydantic response; structurally forbids `data` or `changes_applied` on `refused`, `pending_approval`, `failed`, or `changes_applied` on `simulated` |

Status values: `success`, `simulated`, `pending_approval`, `refused`, `failed`.
Reason codes seen so far: `NOT_FOUND`, `STALE_REVISION`, `VERSION_MISMATCH`, `NO_CHANGE`, `INVALID_REQUEST`, `AUTHORITY_REQUIRED`,
`NOT_AUTHORISED`, `CONTINUITY_CONFLICT`, `OVERRIDE_NEEDS_APPROVAL`, `OVERRIDE_APPLIED`, `REQUEST_REJECTED`, `ALREADY_DECIDED`,
`NOT_DELIVERED`, `CHANNEL_UNREACHABLE`, `DB_UNAVAILABLE`, `INTERNAL_ERROR`.
