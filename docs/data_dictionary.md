# Data dictionary (summary)

Full DDL: `src/data/schema.sql`. IDs: scene `S-<act>-<scene>`, act `A-<n>`, production `P-<nn>`, prop `PR-nnn`,
character `C-nn`, performer `P-nn`, user `U-nn`, approval `AR-nnnn`, audit `au_nnnn`, request `rq_nnnn`.

| Table | Purpose | Origin |
|---|---|---|
| production, script_revision | the production and its revisions (one current) | seed |
| scene | running order (`seq` 1..28), location, `transition_min_after` | seed |
| script_line | script text; empty in Phase I (Phase II semantic-search hook) | optional loader |
| character, performer, casting | who plays whom (one performer per character) | seed |
| scene_cast | characters on stage per scene | seed |
| prop, prop_version | props and their versions; `image_*`/`appearance_note` are Phase II hooks | seed |
| prop_timeline | which version is live from which point in the running order | seed + runtime writes |
| scene_prop | what each scene requires of a prop (version, holders, states, position) | seed |
| prop_handoff | recorded transfers of a prop between characters | seed + runtime writes |
| app_user, role_permission | who can do what | seed |
| business_rule | thresholds for the rules (`rules-v1`) | seed |
| approval_request | pending/approved/rejected requests | runtime |
| audit_log | one row per request, including refusals | runtime |
| notification_outbox | dry-run notifications (`simulated` or `failed`, never sent) | runtime |

Status values: `success`, `simulated`, `pending_approval`, `refused`, `failed`.
Reason codes seen so far: NOT_FOUND, STALE_REVISION, VERSION_MISMATCH, NO_CHANGE, INVALID_REQUEST, AUTHORITY_REQUIRED,
NOT_AUTHORISED, CONTINUITY_CONFLICT, OVERRIDE_NEEDS_APPROVAL, OVERRIDE_APPLIED, REQUEST_REJECTED, ALREADY_DECIDED,
NOT_DELIVERED, CHANNEL_UNREACHABLE, DB_UNAVAILABLE, INTERNAL_ERROR.
