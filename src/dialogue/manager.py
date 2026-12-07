"""Session-local context and clarification completion over the existing NLU parser.

Only successful reads become reusable follow-up context. Writes and approvals
must be explicit; a completed write is never replayed from conversation memory.
"""
import re
from dataclasses import dataclass

from src import config
from src.contracts import Actor, Clarification, Intent, READ_INTENTS, ResolvedRequest, Status
from src.nlu import parse
from src.nlu.gazetteer import Gazetteer, norm
from src.nlu.parser import ACT_RE, SCENE_RES, _act, _detect_intent, _scenes


@dataclass
class PendingTurn:
    text: str
    clarification: Clarification


def scope_text(scope) -> str:
    if scope is None:
        return ""
    if scope.level == "scene":
        _, act, scene = scope.id.split("-")
        return f"act {int(act)} scene {int(scene)}"
    if scope.level == "act":
        return f"act {int(scope.id.split('-')[1])}"
    return "the whole production"


class DialogueManager:
    """One instance per terminal conversation; no global or cross-user history."""

    def __init__(self, actor: Actor, production_id=config.PRODUCTION_ID,
                 script_revision=config.CURRENT_REVISION):
        self.actor = actor
        self.production_id = production_id
        self.script_revision = script_revision
        self.last_read = None
        self.pending = None

    def reset(self) -> None:
        self.last_read = None
        self.pending = None

    def _parse(self, text, conn):
        return parse(text, self.actor, conn, production_id=self.production_id,
                     script_revision=self.script_revision)

    def _complete_clarification(self, question, conn, gazetteer):
        old = self.pending.text
        missing = self.pending.clarification.missing_slots
        old_props, new_props = gazetteer.find_props(old), gazetteer.find_props(question)
        if (new_props and len(old_props) == 1 and "prop" not in missing
                and set(new_props) != set(old_props)):
            return old, Clarification(
                question="That names a different prop. Use /reset and enter the new complete request.",
                missing_slots=missing, intent=self.pending.clarification.intent)
        # An explicit correction replaces earlier scene/version text rather than
        # letting the parser pick the first stale value in an accumulated string.
        if _scenes(norm(question)) or _act(norm(question)):
            for pattern in SCENE_RES:
                old = pattern.sub(" ", old)
            old = ACT_RE.sub(" ", old)
        if re.search(r"\bv(?:ersion)?\s*\d+\b", norm(question)):
            old = re.sub(r"\bv(?:ersion)?\s*\d+\b", " ", old, flags=re.I)
        merged = f"{old} {question}"
        return merged, self._parse(merged, conn)

    def _read_followup(self, question, conn, gazetteer, detected):
        previous = self.last_read
        t = norm(question)
        scenes, act = _scenes(t), _act(t)
        props, chars = gazetteer.find_props(question), gazetteer.find_characters(question)
        clear_prop = t in {"all props", "all of them", "clear the prop filter", "remove the prop filter"}
        repeat = t in {"again", "same again", "check it again", "check it"}
        follow_marker = bool(re.match(r"^(only\b|and\b|what about\b|how about\b|now\b|same\b)", t))
        intent = previous.intent if clear_prop else detected or previous.intent
        if intent not in READ_INTENTS:
            return None
        meaningful = (scenes or act or repeat or clear_prop
                      or (props and intent == Intent.CHECK_CONTINUITY)
                      or (chars and intent == Intent.CHECK_PERFORMER)
                      or re.search(r"\b(whole|entire|production|overall)\b", t))
        if not meaningful and not (detected == previous.intent):
            return None
        # A complete, newly phrased operation remains independent. Explicit
        # follow-up markers and incomplete reads may reuse the earlier scope.
        raw = self._parse(question, conn)
        if isinstance(raw, ResolvedRequest) and not follow_marker and not clear_prop:
            return None
        if scenes:
            _, a, b = scenes[0][1].split("-")
            scope = f"act {a} scene {b}"
        elif act:
            scope = f"act {act.split('-')[1]}"
        elif re.search(r"\b(whole|entire|production|overall)\b", t):
            scope = "the whole production"
        else:
            scope = scope_text(previous.scope)

        if intent == Intent.CHECK_CONTINUITY:
            if clear_prop:
                prop_text = ""
            elif props:
                prop_text = question  # retain ambiguity for an explicit clarification below
            elif re.match(r"^(only\s+for|for\s+the)\b", t):
                text = f"check continuity in {scope} {question}"
                return text, Clarification(question="Which prop do you mean? Please give its name.",
                                           missing_slots=["prop"], intent=intent.value)
            elif previous.intent == intent and previous.prop:
                prop_text = gazetteer.prop_names[previous.prop.prop_id]
            else:
                prop_text = ""
            text = f"check continuity in {scope} {prop_text}"
        elif intent == Intent.LOOKUP_SCENE_PROPS:
            text = f"show props in {scope}"
        else:
            character = chars[0][1] if chars else previous.character
            if not character:
                return None
            text = f"is {gazetteer.char_names[character]} double-booked in {scope}"
        return text, self._parse(text, conn)

    def resolve(self, question: str, conn):
        """Return a resolved request or clarification; never execute an action."""
        if not question.strip():
            return Clarification(question="Please enter a question or /reset to clear the conversation.")
        g = Gazetteer.from_db(conn)
        detected = _detect_intent(norm(question))
        text, result = question, self._parse(question, conn)
        if self.pending is not None:
            pending_intent = self.pending.clarification.intent
            if isinstance(result, Clarification) and (detected is None or detected.value == pending_intent):
                text, result = self._complete_clarification(question, conn, g)
            else:
                self.pending = None  # a new complete request replaces the unfinished one
        elif self.last_read is not None:
            contextual = self._read_followup(question, conn, g, detected)
            if contextual is not None:
                text, result = contextual

        intent = result.intent
        props = g.find_props(text)
        if intent == Intent.CHECK_CONTINUITY and len(props) > 1:
            names = [g.prop_names[p] for p in props]
            result = Clarification(question=f"Which prop do you mean: {', '.join(names)}?",
                                   missing_slots=["prop"], candidates=names,
                                   intent=Intent.CHECK_CONTINUITY.value)
        if isinstance(result, Clarification):
            if result.intent:
                self.pending = PendingTurn(text, result)
                if result.intent not in {i.value for i in READ_INTENTS}:
                    self.last_read = None
            return result
        self.pending = None
        if result.intent not in READ_INTENTS:
            self.last_read = None
        return result

    def remember(self, request: ResolvedRequest, response) -> None:
        """A failed scene lookup must not replace the last successful context."""
        if request.intent in READ_INTENTS and response.status == Status.SUCCESS:
            self.last_read = request.model_copy(deep=True)
        elif request.intent not in READ_INTENTS:
            self.last_read = None
