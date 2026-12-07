"""Parameterised read queries shared by the engine and governance layers."""
from sqlalchemy import text

from src.contracts import Scope


def current_revision(conn, production_id: str):
    return conn.execute(text("SELECT id FROM script_revision WHERE production_id=:p AND is_current=1"),
                        dict(p=production_id)).scalar()


def get_scene(conn, scene_id: str):
    row = conn.execute(text("SELECT * FROM scene WHERE id=:i"), dict(i=scene_id)).mappings().first()
    return dict(row) if row else None


def scene_seq(conn, scene_id: str):
    return conn.execute(text("SELECT seq FROM scene WHERE id=:i"), dict(i=scene_id)).scalar()


def scenes_in_scope(conn, scope: Scope) -> list[str]:
    """Scene ids covered by a scope, in running order."""
    if scope.level == "scene":
        sql, params = "SELECT id FROM scene WHERE id=:i ORDER BY seq", dict(i=scope.id)
    elif scope.level == "act":
        sql, params = "SELECT id FROM scene WHERE act_no=:a ORDER BY seq", dict(a=int(scope.id.split("-")[1]))
    else:
        sql, params = "SELECT id FROM scene WHERE production_id=:p ORDER BY seq", dict(p=scope.id)
    return [r[0] for r in conn.execute(text(sql), params)]


def last_scene_id(conn) -> str:
    return conn.execute(text("SELECT id FROM scene ORDER BY seq DESC LIMIT 1")).scalar()


def current_version(conn, prop_id: str, seq: int, revision: str = "R3"):
    return conn.execute(text(
        "SELECT version FROM prop_timeline WHERE prop_id=:p AND effective_from_seq<=:s "
        "AND script_revision=:r ORDER BY effective_from_seq DESC, id DESC LIMIT 1"),
        dict(p=prop_id, s=seq, r=revision)).scalar()


def prop_exists(conn, prop_id: str) -> bool:
    return conn.execute(text("SELECT 1 FROM prop WHERE id=:i"), dict(i=prop_id)).first() is not None


def version_exists(conn, prop_id: str, version: str) -> bool:
    return conn.execute(text("SELECT 1 FROM prop_version WHERE prop_id=:p AND version=:v"),
                        dict(p=prop_id, v=version)).first() is not None


def character_name(conn, character_id: str):
    return conn.execute(text("SELECT name FROM character WHERE id=:i"), dict(i=character_id)).scalar()


def performer_of(conn, character_id: str):
    return conn.execute(text("SELECT performer_id FROM casting WHERE character_id=:c"),
                        dict(c=character_id)).scalar()


def performer_exists(conn, performer_id: str) -> bool:
    return conn.execute(text("SELECT 1 FROM performer WHERE id=:i"), dict(i=performer_id)).first() is not None


def characters_of(conn, performer_id: str) -> list[dict]:
    rows = conn.execute(text("SELECT c.id, c.name FROM casting k JOIN character c ON c.id=k.character_id "
                             "WHERE k.performer_id=:p ORDER BY c.id"), dict(p=performer_id)).mappings()
    return [dict(r) for r in rows]


def scene_props(conn, scene_id: str) -> list[dict]:
    rows = conn.execute(text(
        "SELECT sp.prop_id, p.name, sp.required_version, sp.state_in, sp.state_out, sp.placed_at, "
        "hs.name AS holder_start, he.name AS holder_end "
        "FROM scene_prop sp JOIN prop p ON p.id=sp.prop_id "
        "LEFT JOIN character hs ON hs.id=sp.holder_start LEFT JOIN character he ON he.id=sp.holder_end "
        "WHERE sp.scene_id=:s ORDER BY sp.prop_id"), dict(s=scene_id)).mappings()
    return [dict(r) for r in rows]


def scene_cast(conn, scene_id: str) -> list[dict]:
    rows = conn.execute(text(
        "SELECT c.id, c.name, k.performer_id FROM scene_cast sc JOIN character c ON c.id=sc.character_id "
        "JOIN casting k ON k.character_id=c.id WHERE sc.scene_id=:s ORDER BY c.id"), dict(s=scene_id)).mappings()
    return [dict(r) for r in rows]


def permission(conn, role: str, action: str) -> bool:
    v = conn.execute(text("SELECT allowed FROM role_permission WHERE role=:r AND action=:a"),
                     dict(r=role, a=action)).scalar()
    return bool(v)


def roles(conn) -> set[str]:
    return {r[0] for r in conn.execute(text("SELECT DISTINCT role FROM role_permission"))}
