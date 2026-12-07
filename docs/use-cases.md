# Problem definition and conversational use cases

Stage managers coordinate scenes, performers and physical props as a production
changes. Manual records can miss version mismatches, reset-time constraints,
overlapping roles and undocumented handoffs. The assistant retrieves recorded
facts, identifies C1-C5 conflicts and applies permitted changes with explicit
execution status.

## Users and scope

Stage managers inspect scenes and record handoffs. Prop masters can change prop
versions, while production managers handle approvals and authorised overrides.
The synthetic dataset has 28 scenes, 27 characters, 14 performers, 30 props and
36 versions. Current revision R3 and rules-v1 cover one Macbeth production.

The system must resolve database names, retrieve scene/cast information, check
C1-C5, retain scope for supported follow-ups, complete clarification, enforce
permissions, reject unsafe changes, and recover gracefully from invalid input.
Full script search, image-aware inventory and delivered notifications remain
possible Phase II work, subject to faculty approval.

## Functional scenarios

Each scenario starts on a fresh seed. Executable cases are `SCENARIOS` in
`src/evaluate.py`. Generated transcripts include actual output and pass/fail.

| ID | Actor and user input | Expected behaviour and output | Success criterion |
|---|---|---|---|
| UC1 | Stage manager: "Which props are needed?", then "Act 2 Scene 2" | Ask for scene, retain lookup operation, list four props | No need to repeat the operation; four recorded props |
| UC2 | Stage manager: "Any conflicts in Act 3?", "Only for the crown.", "What about Act 2?" | Four findings, then one C5, then zero for crown in Act 2 | Intent/scope/filter reused; explicit Act 2 replaces Act 3 |
| UC3 | Prop master: "Change the goblet", "V1", "from 3.4" | Fill missing version and scene, then apply permitted change | One change; global conflict count becomes seven |
| UC4 | Stage manager: "Is Ross double-booked in Act 2?", then "What about Act 4?" | One C3 in Act 2, zero in Act 4 | Correct character reused with new scope |
| UC5 | Stage manager: "Tell the prop master about the 3.4 conflict" | Save notification to outbox as simulated | `simulated/NOT_DELIVERED`; no message sent |
| UC6 | Stage manager: check S-3-1, then "Duncan passes the crown to Macbeth in 2.4", then recheck | Detect missing handoff, apply transfer, zero conflicts in S-3-1 | Global count reduces from eight to seven |

## Negative and recovery scenarios

| ID | Input | Expected result | Recovery or state check |
|---|---|---|---|
| N1 | "Any conflicts in Act 9 Scene 9?" | `refused/NOT_FOUND` | Subsequent clean S-4-2 check succeeds |
| N2 | "Change the dagger to V2 from 1.5", then "Macbeth's dagger" | Clarify prop, then refuse unsafe change | Zero production changes |
| N3 | "Macbeth passes the crown to Duncan in 2.4" | Refuse incorrect giver | No handoff committed; eight conflicts remain |
| N4 | Stage manager: "Replace the cracked goblet with V1 from 3.4" | `pending_approval/AUTHORITY_REQUIRED` | Zero changes; eight conflicts remain |

Additional automated tests cover unavailable tools, missing/broken databases,
reset, independent sessions and completed-write replay prevention.

## Measurable objectives

Targets for these synthetic workloads are exact seeded precision/recall of 1.0,
all documented scenario/C5 cases passing, intent accuracy and slot F1 at least
0.90, and sequential local read p95 below 500 ms. The timing target supports a
responsive terminal on the small recorded dataset; it is not a service SLA.
Methods, workload sizes and results are in `docs/evaluation.md` and the JSON.

## Sources and boundaries

The [assignment brief](reference/assignment-brief.pdf), pages 1-4 and Group 55
on page 6, defines the use-case requirements. Scene structure follows Macbeth;
short scene labels and records were authored for this project. No full script
text is bundled. Record the source edition and licence before adding script
text. Arbitrary language, simultaneous users and authenticated login are outside
this local prototype's scope.
