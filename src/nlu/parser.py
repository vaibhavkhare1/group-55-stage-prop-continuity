"""Free text -> ResolvedRequest or Clarification (step 10).

Rule-based by default (deterministic, testable). The local model is an optional fallback
for the intent label only (use_llm=True). If a slot cannot be filled with confidence the
parser returns a Clarification; it never guesses.
"""
import re
from typing import Optional, Union

from pydantic import ValidationError

from src.contracts import (Actor, Clarification, Intent, NotifyRef, PropRef, ResolvedRequest, Scope)
from src.nlu.gazetteer import Gazetteer, norm

NLUResult = Union[ResolvedRequest, Clarification]

SCENE_RES = [
    re.compile(r"act\s*(\d+)\s*[,;:\-]?\s*(?:and\s+)?scene\s*(\d+)"),
    re.compile(r"scene\s*(\d+)\s*\.\s*(\d+)"),
    re.compile(r"(?<![\d.])(\d)\.(\d)(?!\d|\.\d)"),
]
ACT_RE = re.compile(r"\bact\s*(\d+)\b")


def _scenes(t: str) -> list[tuple[int, str]]:
    """(position, scene id) for each scene reference, in order."""
    out, taken = [], []
    for rx in SCENE_RES:
        for m in rx.finditer(t):
            if any(a <= m.start() < b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            out.append((m.start(), f"S-{int(m.group(1))}-{int(m.group(2))}"))
    return sorted(out)


def _act(t: str) -> Optional[str]:
    m = ACT_RE.search(t)
    return f"A-{int(m.group(1))}" if m else None


def _detect_intent(t: str) -> Optional[Intent]:
    if re.search(r"\b(approve|reject|decline)\b", t) and re.search(r"\bar-?\d+\b", t):
        return Intent.APPROVE_REQUEST
    if re.search(r"\b(notify|alert|inform|email|message)\b", t):
        return Intent.NOTIFY_TEAM            # recipient is asked for later if missing
    if re.search(r"\b(tell|let)\b", t) and \
            re.search(r"(prop master|prop manager|stage manager|production manager|director|props master)", t):
        return Intent.NOTIFY_TEAM
    if re.search(r"\b(hand|hands|handed|handoff|pass|passes|passed|give|gives|gave|transfer)\b", t):
        return Intent.LOG_HANDOFF
    if re.search(r"\b(double[- ]?booked|quick change|clash(es)? for|casting conflicts?|overlapping roles?|available)\b", t):
        return Intent.CHECK_PERFORMER
    if re.search(r"\b(replace|swap|switch|change|use|update|set)\b", t):
        return Intent.LOG_PROP_CHANGE
    if re.search(r"\b(conflicts?|continuity|problems?|issues?|mismatch(es)?|errors?|clash(es)?)\b", t):
        return Intent.CHECK_CONTINUITY
    if re.search(r"\b(props?|what.*(need|use|carry)|list|show)\b", t):
        return Intent.LOOKUP_SCENE_PROPS
    return None


def _ask(question, missing=None, candidates=None, intent=None) -> Clarification:
    return Clarification(question=question, missing_slots=missing or [], candidates=candidates or [],
                         intent=intent.value if intent else None)


def parse(utterance: str, actor: Actor, conn, use_llm: bool = False,
          production_id: str = "P-01", script_revision: str = "R3") -> NLUResult:
    g = Gazetteer.from_db(conn)
    raw = utterance.strip()
    t = norm(raw)
    if not t:
        return _ask("What would you like to know or change? For example: which props are in 2.2?")

    intent = _detect_intent(t)
    if intent is None and use_llm:
        from src.nlu.llm_fallback import classify_intent
        intent = classify_intent(raw)
    if intent is None:
        return _ask("I can list a scene's props, check continuity conflicts, check a performer's casting, "
                    "log a prop change or handoff, notify the team, or approve a request. Which do you want?")

    scenes = _scenes(t)
    act = _act(t)
    props = g.find_props(raw)
    chars = g.find_characters(raw)
    versions = re.findall(r"\bv(?:ersion)?\s*(\d+)\b", t)
    base = dict(intent=intent, actor=actor, production_id=production_id, script_revision=script_revision)

    def build(**slots) -> NLUResult:
        try:
            return ResolvedRequest(**base, **slots)
        except ValidationError as exc:
            missing = [str(e["msg"]) for e in exc.errors()]
            return _ask("I could not complete that request: " + "; ".join(missing), intent=intent)

    # ---- approvals
    if intent == Intent.APPROVE_REQUEST:
        m = re.search(r"\bar-?(\d+)\b", t)
        decision = "reject" if re.search(r"\b(reject|decline)\b", t) else "approve"
        return build(request_ref=f"AR-{int(m.group(1)):04d}", decision=decision)

    # ---- notification
    if intent == Intent.NOTIFY_TEAM:
        role = g.find_role(raw)
        if role is None:
            return _ask("Who should be notified: the stage manager, prop master or production manager?",
                        missing=["recipient_role"], intent=intent)
        scope = Scope(level="scene", id=scenes[0][1]) if scenes else (Scope(level="act", id=act) if act else None)
        topic = "continuity conflict" if re.search(r"conflict|continuity|problem|issue|mismatch", t) else "general update"
        return build(notify=NotifyRef(recipient_role=role, topic=topic), scope=scope)

    # ---- prop-based intents: resolve the prop first
    if intent in (Intent.LOG_PROP_CHANGE, Intent.LOG_HANDOFF):
        if len(props) > 1:
            names = [g.prop_names[p] for p in props]
            return _ask(f"Which prop do you mean: {', '.join(names)}?", missing=["prop"], candidates=names, intent=intent)
        if not props:
            return _ask("Which prop is this about?", missing=["prop"], intent=intent)

    if intent == Intent.LOG_PROP_CHANGE:
        m = re.search(r"from\s+v(?:ersion)?\s*(\d+)\s+to\s+v(?:ersion)?\s*(\d+)", t)
        from_v, to_v = (f"V{m.group(1)}", f"V{m.group(2)}") if m else (None, f"V{versions[-1]}" if versions else None)
        missing = []
        if to_v is None:
            missing.append("version")
        if not scenes:
            missing.append("scene")
        if missing:
            parts = {"version": "which version should it change to (for example V2)",
                     "scene": "which scene should it start from (for example 3.4)"}
            q = " and ".join(parts[x] for x in missing)
            return _ask(q[0].upper() + q[1:] + "?", missing=missing, intent=intent)
        return build(prop=PropRef(prop_id=props[0], from_version=from_v, to_version=to_v),
                     scope=Scope(level="scene", id=scenes[0][1]), override=bool(re.search(r"\boverride\b|\bforce\b", t)))

    if intent == Intent.LOG_HANDOFF:
        if len(chars) < 2:
            return _ask("Who hands it to whom? Please name both characters.", missing=["character", "to_character"], intent=intent)
        if not scenes:
            return _ask("In which scene does the handoff happen?", missing=["scene"], intent=intent)
        return build(prop=PropRef(prop_id=props[0]), character=chars[0][1], to_character=chars[1][1],
                     scope=Scope(level="scene", id=scenes[0][1]))

    # ---- reads
    if intent == Intent.CHECK_PERFORMER:
        if not chars:
            return _ask("Which character or performer do you mean?", missing=["character"], intent=intent)
        scope = Scope(level="scene", id=scenes[0][1]) if scenes else (Scope(level="act", id=act) if act else None)
        return build(character=chars[0][1], scope=scope)

    if intent == Intent.CHECK_CONTINUITY:
        if scenes:
            scope = Scope(level="scene", id=scenes[0][1])
        elif act:
            scope = Scope(level="act", id=act)
        elif re.search(r"\b(whole|entire|all|production|everything|overall)\b", t):
            scope = Scope(level="production", id=production_id)
        else:
            return _ask("Which act or scene should I check, or the whole production?", missing=["scope"], intent=intent)
        prop = PropRef(prop_id=props[0]) if len(props) == 1 else None
        return build(scope=scope, prop=prop)

    # LOOKUP_SCENE_PROPS
    if not scenes:
        return _ask("Which scene? For example: act 2 scene 2, or 2.2.", missing=["scene"], intent=intent)
    return build(scope=Scope(level="scene", id=scenes[0][1]))
