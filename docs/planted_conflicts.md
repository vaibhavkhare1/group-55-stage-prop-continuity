# Planted conflicts (ground truth for the continuity engine)

The seed deliberately plants these 8 conflicts. The engine must report exactly this set, no more and no fewer
(`tests/test_engine.py::test_detector_finds_exactly_the_planted_conflicts`).

| # | Code | Scene | Prop | Performer | Why |
|---|---|---|---|---|---|
| 1 | C1 | S-3-4 | PR-006 | - | Goblet V2 is live from 3.3 but scene 3.4 still requires V1 |
| 2 | C1 | S-5-7 | PR-012 | - | Show sword V2 is live from 3.1 but scene 5.7 still requires V1 |
| 3 | C2 | S-3-4 | PR-010 | - | Torch placed at 'Park path' in 3.3 and 'Banquet hall' in 3.4 with 1 min between |
| 4 | C2 | S-5-7 | PR-013 | - | Macduff's sword at 'Dunsinane gates' in 5.6 and 'Dunsinane field' in 5.7 with 1 min between |
| 5 | C3 | S-2-4 | - | P-07 | Performer 07 plays both Ross and Old Man in scene 2.4 |
| 6 | C3 | S-3-4 | - | P-14 | Performer 14 goes from Murderer 2 (3.3) to Lord (3.4) with 1 min between |
| 7 | C4 | S-5-1 | PR-003 | - | Letter V1 is consumed in 3.2 but scene 5.1 requires it intact |
| 8 | C5 | S-3-1 | PR-005 | - | Crown held by Duncan at end of 1.6, by Macbeth at start of 3.1, no handoff recorded |

Clean control scenes (no conflict expected): S-1-1, S-4-2, S-4-3, S-3-6.

Fixes that can be demonstrated: goblet `V1 from 3.4` (removes the C1 at 3.4); handoff Duncan to Macbeth in 2.4 (removes the C5 at 3.1).
