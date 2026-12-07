"""Names that the NLU layer can recognise, loaded from the database (never hard-coded)."""
import re
from dataclasses import dataclass, field

from sqlalchemy import text

ALIASES = {"cup": "goblet", "chalice": "goblet", "blade": "dagger", "knife": "dagger", "chair": "chair"}


def norm(s: str) -> str:
    s = s.lower().replace("\u2019", "'")
    s = s.replace("'s", "s").replace("s'", "s").replace("'", "")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.\- ]", " ", s)).strip()


def _singular(word: str) -> str:
    if word.endswith("ches") or word.endswith("ses"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


@dataclass
class Gazetteer:
    props: dict = field(default_factory=dict)        # id -> normalised name
    prop_names: dict = field(default_factory=dict)   # id -> display name
    characters: dict = field(default_factory=dict)   # id -> normalised name
    char_names: dict = field(default_factory=dict)
    roles: dict = field(default_factory=dict)        # phrase -> role

    @classmethod
    def from_db(cls, conn) -> "Gazetteer":
        g = cls()
        for pid, name in conn.execute(text("SELECT id, name FROM prop ORDER BY id")):
            g.props[pid], g.prop_names[pid] = norm(name), name
        for cid, name in conn.execute(text("SELECT id, name FROM character ORDER BY id")):
            g.characters[cid], g.char_names[cid] = norm(name), name
        for (role,) in conn.execute(text("SELECT DISTINCT role FROM role_permission")):
            g.roles[role.replace("_", " ")] = role
        g.roles.update({"prop manager": "prop_master", "props master": "prop_master", "director": "production_manager",
                        "stage managers": "stage_manager", "sm": "stage_manager", "pm": "production_manager"})
        return g

    def find_props(self, text_: str) -> list[str]:
        """Prop ids mentioned in the text. Exact name beats keyword; several matches = ambiguous."""
        t = " " + norm(text_) + " "
        for alias, target in ALIASES.items():
            t = re.sub(rf"\b{alias}\b", target, t)
        exact = [pid for pid, name in self.props.items() if f" {name} " in t]
        if exact:
            best = max(len(self.props[p]) for p in exact)
            return [p for p in exact if len(self.props[p]) == best]
        hits = []
        for pid, name in self.props.items():
            kw = _singular(name.split()[-1])
            if re.search(rf"\b{re.escape(kw)}(?:s|es)?\b", t):
                hits.append(pid)
        return hits

    def find_characters(self, text_: str, skip_props: bool = True) -> list[tuple[int, str]]:
        """(position, character id) in order of appearance, longest names first, no overlaps."""
        t = " " + norm(text_) + " "
        for name in sorted(self.props.values(), key=len, reverse=True):   # blank out prop names
            t = t.replace(f" {name} ", " " + " " * len(name) + " ")
        found = []
        for cid, name in sorted(self.characters.items(), key=lambda kv: len(kv[1]), reverse=True):
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", t):
                found.append((m.start(), cid))
                t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
        return sorted(found)

    def find_role(self, text_: str):
        t = " " + norm(text_) + " "
        for phrase in sorted(self.roles, key=len, reverse=True):
            if f" {phrase} " in t:
                return self.roles[phrase]
        return None
