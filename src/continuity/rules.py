"""Continuity rules C1-C5 (step 8). Pure functions over a snapshot of the database.

C1 version mismatch        scene requires a prop version other than the one live at that point
C2 prop in two places      same prop in adjacent scenes at different positions, too little reset time
C3 performer double-booked same performer on two characters in one scene, or a too-quick change
C4 consumed prop reappears a prop version consumed earlier is required again
C5 broken handoff chain    holder changes between uses with no recorded handoff

Thresholds come from the business_rule table, never from constants in this file.
"""
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import text

from src import config
from src.contracts import Finding


@dataclass
class Snapshot:
    scenes: dict = field(default_factory=dict)          # id -> row
    order: list = field(default_factory=list)           # scene rows by seq
    scene_props: list = field(default_factory=list)
    timeline: dict = field(default_factory=lambda: defaultdict(list))  # prop -> [(seq, id, version)]
    handoffs: list = field(default_factory=list)
    cast: dict = field(default_factory=lambda: defaultdict(list))      # scene -> [character ids]
    performer_of: dict = field(default_factory=dict)    # character id -> performer id
    char_name: dict = field(default_factory=dict)
    rules: dict = field(default_factory=dict)


def load_snapshot(conn, revision: str, rule_set: str = config.RULE_SET) -> Snapshot:
    s = Snapshot()
    for r in conn.execute(text("SELECT * FROM scene ORDER BY seq")).mappings():
        s.scenes[r["id"]] = dict(r)
        s.order.append(dict(r))
    s.scene_props = [dict(r) for r in conn.execute(text("SELECT * FROM scene_prop")).mappings()]
    for r in conn.execute(text("SELECT id, prop_id, version, effective_from_seq FROM prop_timeline "
                               "WHERE script_revision=:r"), dict(r=revision)).mappings():
        s.timeline[r["prop_id"]].append((r["effective_from_seq"], r["id"], r["version"]))
    for lst in s.timeline.values():
        lst.sort()
    s.handoffs = [dict(r) for r in conn.execute(text(
        "SELECT h.id, h.scene_id, h.prop_id, h.from_character, h.to_character, sc.seq FROM prop_handoff h "
        "JOIN scene sc ON sc.id=h.scene_id WHERE h.script_revision=:r ORDER BY sc.seq, h.id"),
        dict(r=revision)).mappings()]
    for r in conn.execute(text("SELECT scene_id, character_id FROM scene_cast")):
        s.cast[r[0]].append(r[1])
    s.performer_of = {r[0]: r[1] for r in conn.execute(text("SELECT character_id, performer_id FROM casting"))}
    s.char_name = {r[0]: r[1] for r in conn.execute(text("SELECT id, name FROM character"))}
    s.rules = {r[0]: r[1] for r in conn.execute(text("SELECT key, value FROM business_rule WHERE rule_set=:s"),
                                                dict(s=rule_set))}
    return s


def live_version(s: Snapshot, prop_id: str, seq: int):
    best = None
    for eff_seq, row_id, version in s.timeline.get(prop_id, []):
        if eff_seq <= seq:
            best = version          # list is sorted by (seq, id) so the last match wins
    return best


def _seq(s: Snapshot, scene_id: str) -> int:
    return s.scenes[scene_id]["seq"]


def c1_version_mismatch(s: Snapshot) -> list[Finding]:
    out = []
    for sp in s.scene_props:
        live = live_version(s, sp["prop_id"], _seq(s, sp["scene_id"]))
        if live != sp["required_version"]:
            out.append(Finding(code="C1", scene=sp["scene_id"], prop=sp["prop_id"],
                               expected=sp["required_version"], found=live,
                               detail=f"Scene requires {sp['prop_id']} {sp['required_version']} "
                                      f"but {live} is live at this point in the running order"))
    return out


def c2_prop_two_places(s: Snapshot) -> list[Finding]:
    min_reset = int(s.rules["min_reset_min"])
    where = {(sp["scene_id"], sp["prop_id"]): sp["placed_at"] for sp in s.scene_props}
    out = []
    for a, b in zip(s.order, s.order[1:]):
        if a["transition_min_after"] >= min_reset:
            continue
        for (scene, prop), place_b in where.items():
            if scene != b["id"]:
                continue
            place_a = where.get((a["id"], prop))
            if place_a and place_b and place_a != place_b:
                out.append(Finding(code="C2", scene=b["id"], prop=prop,
                                   expected=place_a, found=place_b,
                                   detail=f"{prop} is at '{place_a}' in {a['id']} and '{place_b}' in {b['id']} "
                                          f"with {a['transition_min_after']} min between (needs {min_reset})"))
    return out


def c3_performer_double_booked(s: Snapshot) -> list[Finding]:
    min_qc = int(s.rules["min_quick_change_min"])
    out = []
    # same scene
    for scene_id, chars in s.cast.items():
        by_perf = defaultdict(list)
        for c in chars:
            by_perf[s.performer_of[c]].append(c)
        for perf, cs in by_perf.items():
            if len(cs) > 1:
                names = " and ".join(sorted(s.char_name[c] for c in cs))
                out.append(Finding(code="C3", scene=scene_id, performer=perf,
                                   detail=f"{perf} plays {names} in the same scene"))
    # consecutive scenes, different characters, too little time
    for a, b in zip(s.order, s.order[1:]):
        if a["transition_min_after"] >= min_qc:
            continue
        pa, pb = defaultdict(set), defaultdict(set)
        for c in s.cast.get(a["id"], []):
            pa[s.performer_of[c]].add(c)
        for c in s.cast.get(b["id"], []):
            pb[s.performer_of[c]].add(c)
        for perf in sorted(set(pa) & set(pb)):
            gone, new = pa[perf] - pb[perf], pb[perf] - pa[perf]
            if gone and new:
                out.append(Finding(code="C3", scene=b["id"], performer=perf,
                                   detail=f"{perf} changes from {', '.join(sorted(s.char_name[c] for c in gone))} "
                                          f"({a['id']}) to {', '.join(sorted(s.char_name[c] for c in new))} "
                                          f"({b['id']}) with {a['transition_min_after']} min between (needs {min_qc})"))
    return out


def c4_consumed_reappears(s: Snapshot) -> list[Finding]:
    consumed_state = s.rules["consumed_state"]
    consumed = [(sp["prop_id"], sp["required_version"], _seq(s, sp["scene_id"]), sp["scene_id"])
                for sp in s.scene_props if sp["state_out"] == consumed_state]
    out = []
    for prop, ver, seq, scene in consumed:
        for sp in s.scene_props:
            if sp["prop_id"] == prop and sp["required_version"] == ver and _seq(s, sp["scene_id"]) > seq:
                out.append(Finding(code="C4", scene=sp["scene_id"], prop=prop, expected="available",
                                   found="consumed",
                                   detail=f"{prop} {ver} was consumed in {scene} but is required again "
                                          f"in {sp['scene_id']} with no replacement version"))
    return out


def c5_broken_handoff(s: Snapshot) -> list[Finding]:
    """Replay custody in scene order, then handoff-id order within each scene.

    A scene's holder_start is checked before its handoffs; holder_end is checked
    afterwards. Handoffs in scenes without a prop requirement are offstage moves.
    A mismatched scene endpoint becomes the next reference point after reporting
    it, avoiding cascaded duplicates for the same missing transfer.
    """
    out = []
    uses = defaultdict(dict)
    transfers = defaultdict(lambda: defaultdict(list))
    for sp in s.scene_props:
        uses[sp["prop_id"]][sp["scene_id"]] = sp
    for index, handoff in enumerate(s.handoffs):
        transfers[handoff["prop_id"]][handoff["seq"]].append((handoff.get("id", index), handoff))

    def name(character):
        return s.char_name.get(character, character)

    for prop in sorted(set(uses) | set(transfers)):
        holder = None
        for scene in sorted(s.order, key=lambda sc: sc["seq"]):
            use = uses[prop].get(scene["id"])
            if use and use["holder_start"]:
                required = use["holder_start"]
                if holder is not None and holder != required:
                    out.append(Finding(code="C5", scene=scene["id"], prop=prop,
                                       expected=name(holder), found=name(required),
                                       detail=f"{prop} is last held by {name(holder)} but starts {scene['id']} "
                                              f"with {name(required)}; no valid handoff chain recorded"))
                holder = required

            for _, handoff in sorted(transfers[prop].get(scene["seq"], []), key=lambda item: item[0]):
                giver, receiver = handoff["from_character"], handoff["to_character"]
                if holder is not None and giver != holder:
                    out.append(Finding(code="C5", scene=scene["id"], prop=prop,
                                       expected=name(holder), found=name(giver),
                                       detail=f"{prop} handoff in {scene['id']} names {name(giver)} as giver, "
                                              f"but {name(holder)} currently holds it"))
                    continue
                holder = receiver

            if use and use["holder_end"]:
                required = use["holder_end"]
                if holder is not None and holder != required:
                    out.append(Finding(code="C5", scene=scene["id"], prop=prop,
                                       expected=name(holder), found=name(required),
                                       detail=f"{prop} is held by {name(holder)} after recorded handoffs in "
                                              f"{scene['id']} but must end with {name(required)}; "
                                              "handoff chain is incomplete"))
                holder = required
    return out


ALL_RULES = (c1_version_mismatch, c2_prop_two_places, c3_performer_double_booked,
             c4_consumed_reappears, c5_broken_handoff)


def detect_all(conn, revision: str) -> list[Finding]:
    s = load_snapshot(conn, revision)
    findings = [f for rule in ALL_RULES for f in rule(s)]
    findings.sort(key=lambda f: (_seq(s, f.scene), f.code, f.prop or "", f.performer or ""))
    return findings
