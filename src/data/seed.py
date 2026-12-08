"""Writes the synthetic layer into the database (step 6). Deterministic: no randomness."""
from sqlalchemy import text

from src.data import seed_data as sd


def seed(conn) -> None:
    char_id = {name: cid for cid, name, _ in sd.CHARACTERS}

    conn.execute(text("INSERT INTO production(id,title,source_note) VALUES (:i,:t,:n)"),
                 dict(i=sd.PRODUCTION[0], t=sd.PRODUCTION[1], n=sd.PRODUCTION[2]))
    conn.execute(text("INSERT INTO script_revision(id,production_id,label,is_current,note) "
                      "VALUES (:i,:p,:l,:c,:n)"),
                 [dict(i=r[0], p=r[1], l=r[2], c=r[3], n=r[4]) for r in sd.REVISIONS])
    conn.execute(text("INSERT INTO scene(id,production_id,act_no,scene_no,seq,title,location,transition_min_after) "
                      "VALUES (:id,:production_id,:act_no,:scene_no,:seq,:title,:location,:transition_min_after)"),
                 sd.scenes())

    conn.execute(text("INSERT INTO performer(id,name) VALUES (:i,:n)"),
                 [dict(i=i, n=n) for i, n in sd.PERFORMERS])
    conn.execute(text("INSERT INTO character(id,name) VALUES (:i,:n)"),
                 [dict(i=i, n=n) for i, n, _ in sd.CHARACTERS])
    conn.execute(text("INSERT INTO casting(performer_id,character_id) VALUES (:p,:c)"),
                 [dict(p=p, c=i) for i, _, p in sd.CHARACTERS])
    conn.execute(text("INSERT INTO scene_cast(scene_id,character_id) VALUES (:s,:c)"),
                 [dict(s=s, c=char_id[n]) for s, names in sd.SCENE_CAST.items() for n in names])

    conn.execute(text("INSERT INTO prop(id,name,category) VALUES (:i,:n,:c)"),
                 [dict(i=i, n=n, c=c) for i, n, c, _ in sd.PROPS])
    conn.execute(text("INSERT INTO prop_version(prop_id,version,description) VALUES (:p,:v,:d)"),
                 [dict(p=i, v=v, d=d) for i, _, _, vers in sd.PROPS for v, d in vers])

    now = "seed"
    timeline = []
    for pid, _, _, _ in sd.PROPS:
        timeline.append(dict(p=pid, v="V1", s=1))
        for v, seq in sd.TIMELINE_CHANGES.get(pid, []):
            timeline.append(dict(p=pid, v=v, s=seq))
    conn.execute(text("INSERT INTO prop_timeline(prop_id,version,effective_from_seq,script_revision,logged_by,logged_at) "
                      "VALUES (:p,:v,:s,'R3','seed',:t)"),
                 [dict(t=now, **row) for row in timeline])

    def holder(name):
        return char_id[name] if name else None

    conn.execute(text("INSERT INTO scene_prop(scene_id,prop_id,required_version,holder_start,holder_end,"
                      "state_in,state_out,placed_at) VALUES (:s,:p,:v,:hs,:he,:si,:so,:pl)"),
                 [dict(s=s, p=p, v=v, hs=holder(hs), he=holder(he), si=si, so=so, pl=pl)
                  for s, p, v, hs, he, si, so, pl in sd.SCENE_PROPS])
    conn.execute(text("INSERT INTO prop_handoff(prop_id,from_character,to_character,scene_id,script_revision,logged_by) "
                      "VALUES (:p,:f,:t,:s,'R3','seed')"),
                 [dict(p=p, f=char_id[f], t=char_id[t], s=s) for p, f, t, s in sd.HANDOFFS])

    conn.execute(text("INSERT INTO app_user(id,name,role) VALUES (:i,:n,:r)"),
                 [dict(i=i, n=n, r=r) for i, n, r in sd.USERS])
    conn.execute(text("INSERT INTO role_permission(role,action,allowed) VALUES (:r,:a,:v)"),
                 [dict(r=r, a=a, v=v) for r, acts in sd.PERMISSIONS.items() for a, v in acts.items()])
    conn.execute(text("INSERT INTO business_rule(rule_set,key,value,description) VALUES (:s,:k,:v,:d)"),
                 [dict(s=s, k=k, v=v, d=d) for s, k, v, d in sd.RULES])
