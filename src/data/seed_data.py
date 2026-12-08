"""Authored, deterministic seed data (step 6).

Everything here is written by hand so that the planted conflicts are known exactly.
No random numbers are used, so every rebuild is byte-for-byte identical.
The play structure (28 scenes) follows Shakespeare's Macbeth (public domain);
performers, props, versions and casting are synthetic.
"""

PRODUCTION = ("P-01", "Macbeth (synthetic production P-01)",
              "Scene structure from the public-domain play; all other data synthetic.")

REVISIONS = [
    ("R1", "P-01", "First rehearsal draft", 0, "superseded"),
    ("R2", "P-01", "Second draft", 0, "superseded"),
    ("R3", "P-01", "Current running order", 1, "current"),
]

# (act, scene, title, location). Titles are descriptive labels written for this project.
_SCENES = [
    (1, 1, "Witches meet on the heath", "Heath"),
    (1, 2, "Report from the battlefield", "Camp near Forres"),
    (1, 3, "Witches greet Macbeth and Banquo", "Heath"),
    (1, 4, "Duncan names his heir", "Palace at Forres"),
    (1, 5, "Lady Macbeth reads the letter", "Inverness castle"),
    (1, 6, "Duncan arrives at the castle", "Castle gate"),
    (1, 7, "Macbeth wavers", "Castle hall"),
    (2, 1, "The dagger", "Castle court"),
    (2, 2, "The murder", "Castle court"),
    (2, 3, "The knocking and the discovery", "Castle gate"),
    (2, 4, "Omens outside the castle", "Outside the castle"),
    (3, 1, "Macbeth as king", "Palace at Forres"),
    (3, 2, "Doubts", "Palace at Forres"),
    (3, 3, "Banquo is ambushed", "Park near the palace"),
    (3, 4, "The banquet", "Banquet hall"),
    (3, 5, "The witches plot", "Heath"),
    (3, 6, "Lennox suspects", "Forres"),
    (4, 1, "The cauldron", "Cave"),
    (4, 2, "Macduff's family", "Macduff's castle"),
    (4, 3, "Malcolm tests Macduff", "England"),
    (5, 1, "The sleepwalking", "Dunsinane"),
    (5, 2, "Rebels march", "Country near Dunsinane"),
    (5, 3, "Macbeth prepares", "Dunsinane"),
    (5, 4, "Birnam Wood", "Birnam Wood"),
    (5, 5, "The queen is dead", "Dunsinane"),
    (5, 6, "Malcolm's army arrives", "Dunsinane gates"),
    (5, 7, "Macbeth meets Young Siward", "Dunsinane field"),
    (5, 8, "Macduff and Macbeth", "Dunsinane field"),
]
# transition after the last scene of an act = 8 minutes (interval/scene change), otherwise 1.
_LAST_OF_ACT = {(1, 7), (2, 4), (3, 6), (4, 3), (5, 8)}


def scenes():
    rows = []
    for seq, (a, s, title, loc) in enumerate(_SCENES, start=1):
        rows.append(dict(id=f"S-{a}-{s}", production_id="P-01", act_no=a, scene_no=s, seq=seq,
                         title=title, location=loc,
                         transition_min_after=8 if (a, s) in _LAST_OF_ACT else 1))
    return rows


# (id, name, performer id)
CHARACTERS = [
    ("C-01", "Macbeth", "P-01"), ("C-02", "Lady Macbeth", "P-02"), ("C-03", "Banquo", "P-03"),
    ("C-04", "Macduff", "P-04"), ("C-05", "Duncan", "P-05"), ("C-06", "Malcolm", "P-06"),
    ("C-07", "Ross", "P-07"), ("C-08", "Lennox", "P-08"), ("C-09", "Witch 1", "P-09"),
    ("C-10", "Witch 2", "P-10"), ("C-11", "Witch 3", "P-11"), ("C-12", "Fleance", "P-12"),
    ("C-13", "Sergeant", "P-13"), ("C-14", "Old Man", "P-07"), ("C-15", "Porter", "P-10"),
    ("C-16", "Messenger", "P-12"), ("C-17", "Servant", "P-11"), ("C-18", "Murderer 1", "P-13"),
    ("C-19", "Murderer 2", "P-14"), ("C-20", "Lord", "P-14"), ("C-21", "Lady Macduff", "P-02"),
    ("C-22", "Doctor", "P-11"), ("C-23", "Gentlewoman", "P-09"), ("C-24", "Menteith", "P-13"),
    ("C-25", "Seyton", "P-10"), ("C-26", "Siward", "P-05"), ("C-27", "Young Siward", "P-12"),
]
PERFORMERS = [(f"P-{n:02d}", f"Performer {n:02d}") for n in range(1, 15)]

# scene -> characters on stage
SCENE_CAST = {
    "S-1-1": ["Witch 1", "Witch 2", "Witch 3"],
    "S-1-2": ["Duncan", "Malcolm", "Sergeant", "Ross", "Lennox"],
    "S-1-3": ["Witch 1", "Witch 2", "Witch 3", "Macbeth", "Banquo", "Ross"],
    "S-1-4": ["Duncan", "Malcolm", "Macbeth", "Banquo", "Ross", "Lennox"],
    "S-1-5": ["Lady Macbeth", "Messenger", "Macbeth"],
    "S-1-6": ["Duncan", "Banquo", "Lady Macbeth", "Lennox", "Malcolm"],
    "S-1-7": ["Macbeth", "Lady Macbeth", "Servant"],
    "S-2-1": ["Banquo", "Fleance", "Macbeth", "Servant"],
    "S-2-2": ["Lady Macbeth", "Macbeth"],
    "S-2-3": ["Porter", "Macduff", "Lennox", "Macbeth", "Lady Macbeth", "Malcolm", "Banquo"],
    "S-2-4": ["Ross", "Old Man", "Macduff"],          # planted C3: Ross and Old Man share P-07
    "S-3-1": ["Macbeth", "Lady Macbeth", "Banquo", "Lennox", "Ross", "Murderer 1", "Murderer 2"],
    "S-3-2": ["Lady Macbeth", "Macbeth", "Servant"],
    "S-3-3": ["Murderer 1", "Murderer 2", "Banquo", "Fleance"],
    "S-3-4": ["Macbeth", "Lady Macbeth", "Banquo", "Ross", "Lennox", "Murderer 1", "Lord"],
    "S-3-5": ["Witch 1", "Witch 2", "Witch 3"],
    "S-3-6": ["Lennox", "Lord"],
    "S-4-1": ["Witch 1", "Witch 2", "Witch 3", "Macbeth", "Lennox"],
    "S-4-2": ["Lady Macduff", "Ross", "Murderer 1"],
    "S-4-3": ["Malcolm", "Macduff", "Ross"],
    "S-5-1": ["Doctor", "Gentlewoman", "Lady Macbeth"],
    "S-5-2": ["Menteith", "Lennox"],
    "S-5-3": ["Macbeth", "Doctor", "Seyton"],
    "S-5-4": ["Malcolm", "Siward", "Macduff"],
    "S-5-5": ["Macbeth", "Seyton"],
    "S-5-6": ["Malcolm", "Siward", "Macduff"],
    "S-5-7": ["Macbeth", "Young Siward", "Macduff"],
    "S-5-8": ["Macduff", "Macbeth", "Malcolm", "Siward", "Ross"],
}

# (id, name, category, [(version, description)])
PROPS = [
    ("PR-001", "Macbeth's dagger", "weapon", [("V1", "Clean blunt dagger"), ("V2", "Dagger with stage blood")]),
    ("PR-002", "Grooms' daggers", "weapon", [("V1", "Pair of blunt daggers")]),
    ("PR-003", "Lady Macbeth's letter", "paper", [("V1", "Sealed letter")]),
    ("PR-004", "Candle", "light", [("V1", "Battery candle in holder")]),
    ("PR-005", "Crown", "costume", [("V1", "Heavy gold circlet"), ("V2", "Lightweight replica circlet")]),
    ("PR-006", "Banquet goblet", "tableware", [("V1", "Cracked goblet (as scripted)"), ("V2", "Clean replacement goblet")]),
    ("PR-007", "Banquet table", "furniture", [("V1", "Long trestle table")]),
    ("PR-008", "Throne", "furniture", [("V1", "Carved wooden throne")]),
    ("PR-009", "Cauldron", "set dressing", [("V1", "Fibreglass cauldron with smoke unit")]),
    ("PR-010", "Torch", "light", [("V1", "Battery flame torch")]),
    ("PR-011", "Bell", "sound", [("V1", "Hand bell")]),
    ("PR-012", "Macbeth's sword", "weapon", [("V1", "Rehearsal sword"), ("V2", "Show sword")]),
    ("PR-013", "Macduff's sword", "weapon", [("V1", "Show sword")]),
    ("PR-014", "Porter's keys", "hand prop", [("V1", "Iron key ring")]),
    ("PR-015", "Basin of water", "hand prop", [("V1", "Enamel basin")]),
    ("PR-016", "Banner", "set dressing", [("V1", "Royal banner")]),
    ("PR-017", "Severed head", "hand prop", [("V1", "Rehearsal head"), ("V2", "Show head")]),
    ("PR-018", "Witches' herbs", "hand prop", [("V1", "Bundle of dried herbs")]),
    ("PR-019", "Apparition masks", "costume", [("V1", "Set of three masks")]),
    ("PR-020", "Glass of kings", "hand prop", [("V1", "Mirror frame")]),
    ("PR-021", "Camp stool", "furniture", [("V1", "Folding stool")]),
    ("PR-022", "Scroll", "paper", [("V1", "Rolled parchment")]),
    ("PR-023", "Bloodied cloth", "costume", [("V1", "Stained bandage cloth")]),
    ("PR-024", "Doctor's bag", "hand prop", [("V1", "Leather bag")]),
    ("PR-025", "Shield", "weapon", [("V1", "Round wooden shield")]),
    ("PR-026", "Birnam branches", "set dressing", [("V1", "Rehearsal branches"), ("V2", "Foliage branches")]),
    ("PR-027", "Wine flask", "tableware", [("V1", "Pewter flask")]),
    ("PR-028", "Ghost chair", "furniture", [("V1", "High-backed chair")]),
    ("PR-029", "Drum", "sound", [("V1", "Side drum")]),
    ("PR-030", "Duncan's cloak", "costume", [("V1", "Royal cloak")]),
]

# prop -> [(version, effective_from_seq)]; every prop starts at V1 from seq 1
TIMELINE_CHANGES = {
    "PR-001": [("V2", 9)],     # dagger bloodied from 2.2
    "PR-005": [("V2", 12)],    # lightweight crown from 3.1
    "PR-006": [("V2", 14)],    # replacement goblet from 3.3  (3.4 still asks for V1 -> planted C1)
    "PR-012": [("V2", 12)],    # show sword from 3.1          (5.7 still asks for V1 -> planted C1)
    "PR-017": [("V2", 28)],
    "PR-026": [("V2", 24)],
}

# (scene, prop, required_version, holder_start, holder_end, state_in, state_out, placed_at)
I, X, B = "intact", "consumed", "bloodied"
SCENE_PROPS = [
    ("S-1-1", "PR-018", "V1", None, None, I, I, "Heath"),
    ("S-1-2", "PR-016", "V1", None, None, I, I, "Camp"),
    ("S-1-2", "PR-021", "V1", None, None, I, I, "Camp"),
    ("S-1-2", "PR-023", "V1", "Sergeant", "Sergeant", B, B, "Camp"),
    ("S-1-2", "PR-029", "V1", None, None, I, I, "Camp"),
    ("S-1-2", "PR-005", "V1", "Duncan", "Duncan", I, I, "Camp"),
    ("S-1-3", "PR-018", "V1", None, None, I, I, "Heath"),
    ("S-1-4", "PR-005", "V1", "Duncan", "Duncan", I, I, "Palace"),
    ("S-1-4", "PR-008", "V1", None, None, I, I, "Palace"),
    ("S-1-4", "PR-030", "V1", "Duncan", "Duncan", I, I, "Palace"),
    ("S-1-5", "PR-003", "V1", "Lady Macbeth", "Lady Macbeth", I, I, "Castle hall"),
    ("S-1-6", "PR-005", "V1", "Duncan", "Duncan", I, I, "Castle gate"),
    ("S-1-6", "PR-010", "V1", None, None, I, I, "Castle gate"),
    ("S-1-7", "PR-006", "V1", None, None, I, I, "Castle hall"),
    ("S-1-7", "PR-027", "V1", None, None, I, I, "Castle hall"),
    ("S-1-7", "PR-007", "V1", None, None, I, I, "Castle hall"),
    ("S-2-1", "PR-001", "V1", "Macbeth", "Macbeth", I, I, "Castle court"),
    ("S-2-1", "PR-010", "V1", "Fleance", "Fleance", I, I, "Castle court"),
    ("S-2-1", "PR-011", "V1", None, None, I, I, "Offstage"),
    ("S-2-2", "PR-001", "V2", "Macbeth", "Macbeth", B, B, "Castle court"),
    ("S-2-2", "PR-002", "V1", "Macbeth", "Lady Macbeth", I, I, "Castle court"),
    ("S-2-2", "PR-015", "V1", None, None, I, I, "Castle court"),
    ("S-2-2", "PR-006", "V1", None, None, I, I, "Castle court"),
    ("S-2-3", "PR-014", "V1", "Porter", "Porter", I, I, "Castle gate"),
    ("S-2-3", "PR-011", "V1", None, None, I, I, "Castle court"),
    ("S-2-4", "PR-021", "V1", None, None, I, I, "Roadside"),
    ("S-3-1", "PR-008", "V1", None, None, I, I, "Palace"),
    ("S-3-1", "PR-005", "V2", "Macbeth", "Macbeth", I, I, "Palace"),      # planted C5 (no handoff from Duncan)
    ("S-3-1", "PR-012", "V2", "Macbeth", "Macbeth", I, I, "Palace"),
    ("S-3-1", "PR-016", "V1", None, None, I, I, "Palace"),
    ("S-3-2", "PR-003", "V1", "Lady Macbeth", "Lady Macbeth", I, X, "Palace"),   # letter consumed here
    ("S-3-3", "PR-010", "V1", "Fleance", "Fleance", I, I, "Park path"),
    ("S-3-4", "PR-010", "V1", None, None, I, I, "Banquet hall"),          # planted C2 (3.3 -> 3.4)
    ("S-3-4", "PR-006", "V1", None, None, I, I, "Banquet hall"),          # planted C1
    ("S-3-4", "PR-007", "V1", None, None, I, I, "Banquet hall"),
    ("S-3-4", "PR-008", "V1", None, None, I, I, "Banquet hall"),
    ("S-3-4", "PR-005", "V2", "Macbeth", "Macbeth", I, I, "Banquet hall"),
    ("S-3-4", "PR-028", "V1", None, None, I, I, "Banquet hall"),
    ("S-3-4", "PR-027", "V1", None, None, I, I, "Banquet hall"),
    ("S-3-5", "PR-018", "V1", None, None, I, I, "Heath"),
    ("S-4-1", "PR-009", "V1", None, None, I, I, "Cave"),
    ("S-4-1", "PR-018", "V1", None, None, I, I, "Cave"),
    ("S-4-1", "PR-019", "V1", None, None, I, I, "Cave"),
    ("S-4-1", "PR-020", "V1", None, None, I, I, "Cave"),
    ("S-4-3", "PR-013", "V1", "Macduff", "Macduff", I, I, "England"),
    ("S-4-3", "PR-022", "V1", "Ross", "Ross", I, I, "England"),
    ("S-5-1", "PR-004", "V1", "Gentlewoman", "Lady Macbeth", I, I, "Dunsinane"),
    ("S-5-1", "PR-003", "V1", "Lady Macbeth", "Lady Macbeth", I, I, "Dunsinane"),  # planted C4
    ("S-5-1", "PR-024", "V1", "Doctor", "Doctor", I, I, "Dunsinane"),
    ("S-5-2", "PR-029", "V1", None, None, I, I, "Dunsinane field"),
    ("S-5-2", "PR-016", "V1", None, None, I, I, "Dunsinane field"),
    ("S-5-3", "PR-012", "V2", "Macbeth", "Macbeth", I, I, "Dunsinane"),
    ("S-5-3", "PR-024", "V1", "Doctor", "Doctor", I, I, "Dunsinane"),
    ("S-5-4", "PR-026", "V2", None, None, I, I, "Birnam Wood"),
    ("S-5-4", "PR-025", "V1", "Siward", "Siward", I, I, "Birnam Wood"),
    ("S-5-4", "PR-029", "V1", None, None, I, I, "Birnam Wood"),
    ("S-5-5", "PR-012", "V2", "Macbeth", "Macbeth", I, I, "Dunsinane"),
    ("S-5-5", "PR-016", "V1", None, None, I, I, "Dunsinane"),
    ("S-5-6", "PR-026", "V2", None, None, I, I, "Dunsinane gates"),
    ("S-5-6", "PR-013", "V1", "Macduff", "Macduff", I, I, "Dunsinane gates"),  # planted C2 (5.6 -> 5.7)
    ("S-5-6", "PR-025", "V1", "Siward", "Siward", I, I, "Dunsinane gates"),
    ("S-5-6", "PR-029", "V1", None, None, I, I, "Dunsinane gates"),
    ("S-5-7", "PR-012", "V1", "Macbeth", "Macbeth", I, I, "Dunsinane field"),  # planted C1
    ("S-5-7", "PR-013", "V1", "Macduff", "Macduff", I, I, "Dunsinane field"),
    ("S-5-8", "PR-017", "V2", "Macduff", "Macduff", I, I, "Dunsinane field"),
    ("S-5-8", "PR-005", "V2", "Macbeth", "Malcolm", I, I, "Dunsinane field"),
    ("S-5-8", "PR-013", "V1", "Macduff", "Macduff", I, I, "Dunsinane field"),
    ("S-5-8", "PR-016", "V1", None, None, I, I, "Dunsinane field"),
]

# (prop, from character, to character, scene)
HANDOFFS = [
    ("PR-002", "Macbeth", "Lady Macbeth", "S-2-2"),
    ("PR-004", "Gentlewoman", "Lady Macbeth", "S-5-1"),
    ("PR-005", "Macbeth", "Malcolm", "S-5-8"),
]

USERS = [
    ("U-01", "Stage manager A", "stage_manager"),
    ("U-02", "Prop master", "prop_master"),
    ("U-03", "Production manager", "production_manager"),
    ("U-04", "Stage manager B", "stage_manager"),
]

ACTIONS = ["read", "log_handoff", "log_prop_change", "override_conflict", "approve_request", "send_notification"]
PERMISSIONS = {
    "stage_manager":      {"read": 1, "log_handoff": 1, "log_prop_change": 0, "override_conflict": 0, "approve_request": 0, "send_notification": 1},
    "prop_master":        {"read": 1, "log_handoff": 1, "log_prop_change": 1, "override_conflict": 0, "approve_request": 0, "send_notification": 1},
    "production_manager": {"read": 1, "log_handoff": 1, "log_prop_change": 1, "override_conflict": 1, "approve_request": 1, "send_notification": 1},
}

RULES = [
    ("rules-v1", "min_quick_change_min", "3", "Minimum minutes a performer needs between two different characters (C3)"),
    ("rules-v1", "min_reset_min", "5", "Minimum minutes to move a prop to a new position between scenes (C2)"),
    ("rules-v1", "consumed_state", "consumed", "prop state_out value that means the prop version no longer exists (C4)"),
]

# The 8 conflicts the seed deliberately plants. The engine must find exactly these.
PLANTED_CONFLICTS = [
    ("C1", "S-3-4", "PR-006", None, "Goblet V2 is live from 3.3 but scene 3.4 still requires V1"),
    ("C1", "S-5-7", "PR-012", None, "Show sword V2 is live from 3.1 but scene 5.7 still requires V1"),
    ("C2", "S-3-4", "PR-010", None, "Torch placed at 'Park path' in 3.3 and 'Banquet hall' in 3.4 with 1 min between"),
    ("C2", "S-5-7", "PR-013", None, "Macduff's sword at 'Dunsinane gates' in 5.6 and 'Dunsinane field' in 5.7 with 1 min between"),
    ("C3", "S-2-4", None, "P-07", "Performer 07 plays both Ross and Old Man in scene 2.4"),
    ("C3", "S-3-4", None, "P-14", "Performer 14 goes from Murderer 2 (3.3) to Lord (3.4) with 1 min between"),
    ("C4", "S-5-1", "PR-003", None, "Letter V1 is consumed in 3.2 but scene 5.1 requires it intact"),
    ("C5", "S-3-1", "PR-005", None, "Crown held by Duncan at end of 1.6, by Macbeth at start of 3.1, no handoff recorded"),
]
