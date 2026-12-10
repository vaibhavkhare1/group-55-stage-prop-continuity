# Contributions

The contribution allocation below is aligned with the Group 55 technical report, particularly Sections 6.1 and 10.

| Member | Reg. No. | Module | Main files | Challenge and resolution |
| :--- | :--- | :--- | :--- | :--- |
| 1 Arun Singh Shah | 2025aa05340 | Data and domain model | `src/data/schema.sql`, `seed_data.py`, `seed.py`, `build_db.py`, `db.py`; synthetic data and related data documentation/tests listed in the original contribution record. | Keep scene, casting and prop records consistent. Resolved by building a normalised schema and repeatable synthetic seed, with SQL ground-truth checks. |
| 2 Niresh Rakwal | 2025ab05102 | Continuity detection | `src/continuity/rules.py`, `src/continuity/queries.py`; focused continuity tests. | A direct prop transfer can conceal a broken custody chain later in the running order. Resolved by replaying handoffs in scene order, checking that each giver matches the current holder, validating scene start/end holders, and testing direct, multi-hop and transfer-away cases. The module implements and scopes the C1–C5 continuity checks. |
| 3 Vineet Kumar | 2025aa05437 | Governance and engine | `src/engine.py`; `src/governance/gates.py`, `approvals.py`, `audit.py`, `outbox.py`. | A proposed update can introduce a new continuity conflict, or an unauthorised user can attempt a restricted action. Resolved by validating references and role permissions before changes, checking approval requirements, comparing before/after conflict identities inside a database transaction, rolling back changes that introduce new conflicts unless an authorised override applies, and recording outcomes in audit/outbox records. Notification outcomes are explicitly reported as simulated rather than delivered. |
| 4 Vaibhav Khare | 2025ab05182 | Conversation and interface | `src/nlu/`, `src/dialogue/manager.py`, `src/app/cli.py`, `src/app/app.py`. | Short follow-up questions may omit the scene, act or entity already mentioned, and incomplete requests may lack required details. Resolved by parsing supported intents and database entities, retaining successful read context, completing pending clarifications, and returning a typed request or clarification to the engine. |

`src/contracts.py` and `src/config.py` are shared; change them only by team agreement.

## AI assistance disclosure (for the technical report)

Parts of this code base (structure, seed data, rules, tests and documentation) were generated with AI assistance and then run and tested. Group members are responsible for reviewing, verifying, explaining and reproducing the work credited to them.