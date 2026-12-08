"""The two shared data shapes (step 4).

ResolvedRequest : produced by the NLU layer (or hand-written JSON), consumed by the engine.
ResponseEnvelope: produced by the engine, stamped by governance, rendered by the interface.

Nothing reaches the user outside a ResponseEnvelope. Change either shape only by
agreement of the whole team.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

Role = Literal["stage_manager", "prop_master", "production_manager"]
SCENE_PATTERN = r"^S-\d+-\d+$"
ACT_PATTERN = r"^A-\d+$"
PROD_PATTERN = r"^P-\d+$"


class Intent(str, Enum):
    LOOKUP_SCENE_PROPS = "lookup_scene_props"
    CHECK_CONTINUITY = "check_continuity"
    CHECK_PERFORMER = "check_performer"
    LOG_PROP_CHANGE = "log_prop_change"
    LOG_HANDOFF = "log_handoff"
    NOTIFY_TEAM = "notify_team"
    APPROVE_REQUEST = "approve_request"


READ_INTENTS = {Intent.LOOKUP_SCENE_PROPS, Intent.CHECK_CONTINUITY, Intent.CHECK_PERFORMER}
WRITE_INTENTS = {Intent.LOG_PROP_CHANGE, Intent.LOG_HANDOFF}


class Status(str, Enum):
    SUCCESS = "success"
    SIMULATED = "simulated"
    PENDING_APPROVAL = "pending_approval"
    REFUSED = "refused"
    FAILED = "failed"


# statuses whose payload must carry no data and no applied change
EMPTY_PAYLOAD_STATUSES = {Status.REFUSED, Status.PENDING_APPROVAL, Status.FAILED}


class Actor(BaseModel):
    user_id: str
    role: Role


class Scope(BaseModel):
    level: Literal["scene", "act", "production"]
    id: str

    @model_validator(mode="after")
    def _id_matches_level(self) -> "Scope":
        import re

        pattern = {"scene": SCENE_PATTERN, "act": ACT_PATTERN, "production": PROD_PATTERN}[self.level]
        if not re.match(pattern, self.id):
            raise ValueError(f"id '{self.id}' is not a valid {self.level} id")
        return self


class PropRef(BaseModel):
    prop_id: str = Field(pattern=r"^PR-\d+$")
    from_version: Optional[str] = Field(default=None, pattern=r"^V\d+$")
    to_version: Optional[str] = Field(default=None, pattern=r"^V\d+$")


class NotifyRef(BaseModel):
    recipient_role: Role
    topic: str = Field(min_length=1, max_length=80)


class ResolvedRequest(BaseModel):
    """A question with every ambiguity already removed."""

    intent: Intent
    actor: Actor
    production_id: str = Field(default="P-01", pattern=PROD_PATTERN)
    script_revision: str = Field(default="R3", pattern=r"^R\d+$")
    scope: Optional[Scope] = None
    prop: Optional[PropRef] = None
    performer: Optional[str] = Field(default=None, pattern=r"^P-\d+$")
    character: Optional[str] = Field(default=None, pattern=r"^C-\d+$")
    to_character: Optional[str] = Field(default=None, pattern=r"^C-\d+$")
    notify: Optional[NotifyRef] = None
    override: bool = False
    request_ref: Optional[str] = Field(default=None, pattern=r"^AR-\d+$")
    decision: Optional[Literal["approve", "reject"]] = None

    @model_validator(mode="after")
    def _required_slots(self) -> "ResolvedRequest":
        i = self.intent
        problems: list[str] = []
        if i == Intent.LOOKUP_SCENE_PROPS:
            if not self.scope or self.scope.level != "scene":
                problems.append("scope (scene)")
        elif i == Intent.CHECK_CONTINUITY:
            if not self.scope:
                problems.append("scope")
        elif i == Intent.CHECK_PERFORMER:
            if not (self.performer or self.character):
                problems.append("performer or character")
        elif i == Intent.LOG_PROP_CHANGE:
            if not self.scope or self.scope.level != "scene":
                problems.append("scope (scene the change starts from)")
            if not self.prop or not self.prop.to_version:
                problems.append("prop.to_version")
        elif i == Intent.LOG_HANDOFF:
            if not self.scope or self.scope.level != "scene":
                problems.append("scope (scene)")
            if not self.prop:
                problems.append("prop")
            if not self.character:
                problems.append("character (giver)")
            if not self.to_character:
                problems.append("to_character (receiver)")
        elif i == Intent.NOTIFY_TEAM:
            if not self.notify:
                problems.append("notify")
        elif i == Intent.APPROVE_REQUEST:
            if not self.request_ref:
                problems.append("request_ref")
            if not self.decision:
                problems.append("decision")
        if problems:
            raise ValueError(f"intent '{i.value}' is missing: {', '.join(problems)}")
        return self


class Clarification(BaseModel):
    """What NLU returns instead of guessing."""

    kind: Literal["clarification"] = "clarification"
    question: str
    missing_slots: list[str] = Field(default_factory=list)
    candidates: list[str] = Field(default_factory=list)
    intent: Optional[str] = None


class Finding(BaseModel):
    code: Literal["C1", "C2", "C3", "C4", "C5"]
    scene: str
    prop: Optional[str] = None
    performer: Optional[str] = None
    expected: Optional[str] = None
    found: Optional[str] = None
    detail: str

    def key(self) -> tuple:
        """Identity used to decide whether a conflict is new."""
        return (self.code, self.scene, self.prop, self.performer, self.expected, self.found)


class Provenance(BaseModel):
    script_revision: str
    scene_range: Optional[str] = None
    rule_set: str


class ResponseEnvelope(BaseModel):
    status: Status
    reason_code: Optional[str] = None
    message: str
    findings: list[Finding] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    changes_applied: int = 0
    approval_id: Optional[str] = None
    provenance: Optional[Provenance] = None
    request_id: str
    audit_id: Optional[str] = None

    @model_validator(mode="after")
    def _no_payload_when_not_executed(self) -> "ResponseEnvelope":
        if self.status in EMPTY_PAYLOAD_STATUSES:
            if self.data:
                raise ValueError(f"status '{self.status.value}' must not carry data")
            if self.changes_applied:
                raise ValueError(f"status '{self.status.value}' must not report applied changes")
        if self.status == Status.SIMULATED and self.changes_applied:
            raise ValueError("a simulated action must not report applied changes")
        return self
