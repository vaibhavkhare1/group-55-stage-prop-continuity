-- Stage-production continuity coordinator: schema (Phase I)
-- Groups: script | cast and props | governance | outbound

-- ---------- script ----------
CREATE TABLE production (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    source_note TEXT
);

CREATE TABLE script_revision (
    id            TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES production(id),
    label         TEXT,
    is_current    INTEGER NOT NULL DEFAULT 0,
    note          TEXT
);

CREATE TABLE scene (
    id                   TEXT PRIMARY KEY,           -- S-<act>-<scene>
    production_id        TEXT NOT NULL REFERENCES production(id),
    act_no               INTEGER NOT NULL,
    scene_no             INTEGER NOT NULL,
    seq                  INTEGER NOT NULL UNIQUE,    -- running order, 1..N, gapless
    title                TEXT,
    location             TEXT,
    transition_min_after INTEGER NOT NULL DEFAULT 1, -- minutes between this scene and the next
    UNIQUE (act_no, scene_no)
);

-- Phase II hook: semantic script search indexes this table. Empty in Phase I unless
-- a licensed/public-domain text file is supplied (see src/data/load_script_lines.py).
CREATE TABLE script_line (
    line_id   TEXT PRIMARY KEY,
    scene_id  TEXT NOT NULL REFERENCES scene(id),
    seq       INTEGER NOT NULL,
    character TEXT,
    text      TEXT NOT NULL
);

-- ---------- cast and props ----------
CREATE TABLE character (
    id   TEXT PRIMARY KEY,                           -- C-nn
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE performer (
    id   TEXT PRIMARY KEY,                           -- P-nn
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE casting (
    performer_id TEXT NOT NULL REFERENCES performer(id),
    character_id TEXT NOT NULL REFERENCES character(id),
    PRIMARY KEY (performer_id, character_id),
    UNIQUE (character_id)                            -- one performer per character
);

CREATE TABLE scene_cast (
    scene_id     TEXT NOT NULL REFERENCES scene(id),
    character_id TEXT NOT NULL REFERENCES character(id),
    PRIMARY KEY (scene_id, character_id)
);

CREATE TABLE prop (
    id       TEXT PRIMARY KEY,                       -- PR-nnn
    name     TEXT NOT NULL UNIQUE,
    category TEXT
);

-- image_path, image_hash, appearance_note are Phase II hooks (image-aware inventory).
CREATE TABLE prop_version (
    prop_id         TEXT NOT NULL REFERENCES prop(id),
    version         TEXT NOT NULL,                   -- V1, V2 ...
    description     TEXT,
    image_path      TEXT,
    image_hash      TEXT,
    appearance_note TEXT,
    PRIMARY KEY (prop_id, version)
);

-- Which version of a prop is "live" from a point in the running order onward.
CREATE TABLE prop_timeline (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    prop_id            TEXT NOT NULL,
    version            TEXT NOT NULL,
    effective_from_seq INTEGER NOT NULL,
    script_revision    TEXT NOT NULL REFERENCES script_revision(id),
    logged_by          TEXT,
    logged_at          TEXT,
    FOREIGN KEY (prop_id, version) REFERENCES prop_version(prop_id, version)
);

-- What each scene requires of a prop.
CREATE TABLE scene_prop (
    scene_id         TEXT NOT NULL REFERENCES scene(id),
    prop_id          TEXT NOT NULL REFERENCES prop(id),
    required_version TEXT NOT NULL,
    holder_start     TEXT REFERENCES character(id),
    holder_end       TEXT REFERENCES character(id),
    state_in         TEXT NOT NULL DEFAULT 'intact',
    state_out        TEXT NOT NULL DEFAULT 'intact',
    placed_at        TEXT,
    PRIMARY KEY (scene_id, prop_id),
    FOREIGN KEY (prop_id, required_version) REFERENCES prop_version(prop_id, version)
);

CREATE TABLE prop_handoff (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    prop_id         TEXT NOT NULL REFERENCES prop(id),
    from_character  TEXT NOT NULL REFERENCES character(id),
    to_character    TEXT NOT NULL REFERENCES character(id),
    scene_id        TEXT NOT NULL REFERENCES scene(id),
    script_revision TEXT NOT NULL REFERENCES script_revision(id),
    logged_by       TEXT
);

-- ---------- governance ----------
CREATE TABLE app_user (
    id   TEXT PRIMARY KEY,                           -- U-nn
    name TEXT NOT NULL,
    role TEXT NOT NULL
);

CREATE TABLE role_permission (
    role    TEXT NOT NULL,
    action  TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    PRIMARY KEY (role, action)
);

-- Business rules live in data, not in code (Phase II replaces them with retrieved rules).
CREATE TABLE business_rule (
    rule_set    TEXT NOT NULL,
    key         TEXT NOT NULL,
    value       TEXT NOT NULL,
    description TEXT,
    PRIMARY KEY (rule_set, key)
);

CREATE TABLE approval_request (
    id           TEXT PRIMARY KEY,                   -- AR-nnnn
    created_at   TEXT NOT NULL,
    requester_id TEXT NOT NULL,
    action       TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status       TEXT NOT NULL,                      -- pending | approved | rejected
    reason       TEXT,
    decided_by   TEXT,
    decided_at   TEXT
);

CREATE TABLE audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL,
    request_id  TEXT NOT NULL,
    actor_id    TEXT NOT NULL,
    role        TEXT NOT NULL,
    intent      TEXT NOT NULL,
    status      TEXT NOT NULL,
    reason_code TEXT,
    detail_json TEXT
);

-- ---------- outbound ----------
CREATE TABLE notification_outbox (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ts             TEXT NOT NULL,
    recipient_role TEXT NOT NULL,
    topic          TEXT NOT NULL,
    body           TEXT NOT NULL,
    status         TEXT NOT NULL,                    -- simulated | failed (never 'sent' in Phase I)
    request_id     TEXT
);

CREATE INDEX idx_scene_prop_prop  ON scene_prop(prop_id);
CREATE INDEX idx_timeline_prop    ON prop_timeline(prop_id, effective_from_seq);
CREATE INDEX idx_scene_cast_char  ON scene_cast(character_id);
