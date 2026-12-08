# Entity-Relationship Diagram (Data and Domain Model)

This diagram models all 18 SQLite tables defined in `src/data/schema.sql`, grouped into four logical areas:
1. **Script structure**: `production`, `script_revision`, `scene`, `script_line` (Phase II hook)
2. **Cast and props**: `character`, `performer`, `casting`, `scene_cast`, `prop`, `prop_version`, `prop_timeline`, `scene_prop`, `prop_handoff`
3. **Governance**: `app_user`, `role_permission`, `business_rule`, `approval_request`, `audit_log`
4. **Outbound**: `notification_outbox` (Phase I dry-run / simulated only)

```mermaid
erDiagram
    production {
        TEXT id PK
        TEXT title
        TEXT source_note
    }

    script_revision {
        TEXT id PK
        TEXT production_id FK
        TEXT label
        INTEGER is_current
        TEXT note
    }

    scene {
        TEXT id PK
        TEXT production_id FK
        INTEGER act_no
        INTEGER scene_no
        INTEGER seq UK
        TEXT title
        TEXT location
        INTEGER transition_min_after
    }

    script_line {
        TEXT line_id PK
        TEXT scene_id FK
        INTEGER seq
        TEXT character
        TEXT text
    }

    character {
        TEXT id PK
        TEXT name UK
    }

    performer {
        TEXT id PK
        TEXT name UK
    }

    casting {
        TEXT performer_id PK,FK
        TEXT character_id PK,FK
    }

    scene_cast {
        TEXT scene_id PK,FK
        TEXT character_id PK,FK
    }

    prop {
        TEXT id PK
        TEXT name UK
        TEXT category
    }

    prop_version {
        TEXT prop_id PK,FK
        TEXT version PK
        TEXT description
        TEXT image_path
        TEXT image_hash
        TEXT appearance_note
    }

    prop_timeline {
        INTEGER id PK
        TEXT prop_id FK
        TEXT version FK
        INTEGER effective_from_seq
        TEXT script_revision FK
        TEXT logged_by
        TEXT logged_at
    }

    scene_prop {
        TEXT scene_id PK,FK
        TEXT prop_id PK,FK
        TEXT required_version FK
        TEXT holder_start FK
        TEXT holder_end FK
        TEXT state_in
        TEXT state_out
        TEXT placed_at
    }

    prop_handoff {
        INTEGER id PK
        TEXT prop_id FK
        TEXT from_character FK
        TEXT to_character FK
        TEXT scene_id FK
        TEXT script_revision FK
        TEXT logged_by
    }

    app_user {
        TEXT id PK
        TEXT name
        TEXT role
    }

    role_permission {
        TEXT role PK
        TEXT action PK
        INTEGER allowed
    }

    business_rule {
        TEXT rule_set PK
        TEXT key PK
        TEXT value
        TEXT description
    }

    approval_request {
        TEXT id PK
        TEXT created_at
        TEXT requester_id
        TEXT action
        TEXT payload_json
        TEXT status
        TEXT reason
        TEXT decided_by
        TEXT decided_at
    }

    audit_log {
        INTEGER id PK
        TEXT ts
        TEXT request_id
        TEXT actor_id
        TEXT role
        TEXT intent
        TEXT status
        TEXT reason_code
        TEXT detail_json
    }

    notification_outbox {
        INTEGER id PK
        TEXT ts
        TEXT recipient_role
        TEXT topic
        TEXT body
        TEXT status
        TEXT request_id
    }

    production ||--o{ script_revision : "has revisions"
    production ||--o{ scene : "contains"
    scene ||--o{ script_line : "has lines (Phase II)"
    scene ||--o{ scene_cast : "features"
    character ||--o{ scene_cast : "appears in"
    performer ||--o{ casting : "plays"
    character ||--|| casting : "assigned to one"
    prop ||--o{ prop_version : "has versions"
    prop_version ||--o{ prop_timeline : "live version"
    script_revision ||--o{ prop_timeline : "scoped to"
    scene ||--o{ scene_prop : "requires"
    prop ||--o{ scene_prop : "used in"
    prop_version ||--o{ scene_prop : "required version"
    character ||--o{ scene_prop : "holds at start/end"
    prop ||--o{ prop_handoff : "transferred"
    scene ||--o{ prop_handoff : "occurs in"
    script_revision ||--o{ prop_handoff : "scoped to"
    character ||--o{ prop_handoff : "from / to"
```

## Key structural constraints

- **Gapless running order**: `scene.seq` is `INTEGER NOT NULL UNIQUE` (`1..28`), which lets continuity rules C1–C5 compare earlier and later scenes deterministically.
- **One performer per character**: `casting` enforces `UNIQUE (character_id)` while allowing one performer to play multiple characters (enabling C3 double-booking checks).
- **Composite prop-version foreign keys**: both `prop_timeline` and `scene_prop` reference `prop_version(prop_id, version)`, preventing invalid prop versions from entering the database.
- **Foreign keys enforced on every connection**: `src/data/db.py` runs `PRAGMA foreign_keys = ON` via a SQLAlchemy `connect` event listener.
