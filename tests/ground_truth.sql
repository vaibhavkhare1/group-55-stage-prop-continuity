-- Ground truth queries (step 7). Each answer in expected.json was worked out by hand from
-- src/data/seed_data.py, NOT copied from engine output. A mismatch means the SQL or the seed is wrong.

-- name: Q01 scene count
SELECT COUNT(*) FROM scene;
-- name: Q02 scenes per act
SELECT act_no, COUNT(*) FROM scene GROUP BY act_no ORDER BY act_no;
-- name: Q03 character count
SELECT COUNT(*) FROM character;
-- name: Q04 performer count
SELECT COUNT(*) FROM performer;
-- name: Q05 prop count
SELECT COUNT(*) FROM prop;
-- name: Q06 prop version count
SELECT COUNT(*) FROM prop_version;
-- name: Q07 scene-prop requirement rows
SELECT COUNT(*) FROM scene_prop;
-- name: Q08 props required in S-2-2
SELECT p.name FROM scene_prop sp JOIN prop p ON p.id = sp.prop_id WHERE sp.scene_id = 'S-2-2' ORDER BY p.id;
-- name: Q09 number of props in S-3-4
SELECT COUNT(*) FROM scene_prop WHERE scene_id = 'S-3-4';
-- name: Q10 scenes that require the crown
SELECT sp.scene_id FROM scene_prop sp JOIN scene s ON s.id = sp.scene_id WHERE sp.prop_id = 'PR-005' ORDER BY s.seq;
-- name: Q11 scenes Macbeth appears in
SELECT COUNT(*) FROM scene_cast WHERE character_id = 'C-01';
-- name: Q12 performers with more than one character
SELECT performer_id, COUNT(*) FROM casting GROUP BY performer_id HAVING COUNT(*) > 1 ORDER BY performer_id;
-- name: Q13 performers with exactly one character
SELECT COUNT(*) FROM (SELECT performer_id FROM casting GROUP BY performer_id HAVING COUNT(*) = 1);
-- name: Q14 live goblet version at S-3-4 (seq 15)
SELECT version FROM prop_timeline WHERE prop_id = 'PR-006' AND effective_from_seq <= 15 ORDER BY effective_from_seq DESC, id DESC LIMIT 1;
-- name: Q15 live dagger version at S-2-1 (seq 8)
SELECT version FROM prop_timeline WHERE prop_id = 'PR-001' AND effective_from_seq <= 8 ORDER BY effective_from_seq DESC, id DESC LIMIT 1;
-- name: Q16 live dagger version at S-2-2 (seq 9)
SELECT version FROM prop_timeline WHERE prop_id = 'PR-001' AND effective_from_seq <= 9 ORDER BY effective_from_seq DESC, id DESC LIMIT 1;
-- name: Q17 live sword version at S-5-8 (seq 28)
SELECT version FROM prop_timeline WHERE prop_id = 'PR-012' AND effective_from_seq <= 28 ORDER BY effective_from_seq DESC, id DESC LIMIT 1;
-- name: Q18 live head version at S-5-7 (seq 27)
SELECT version FROM prop_timeline WHERE prop_id = 'PR-017' AND effective_from_seq <= 27 ORDER BY effective_from_seq DESC, id DESC LIMIT 1;
-- name: Q19 C1 version mismatches
SELECT scene_id, prop_id, required_version, cur FROM (
  SELECT sp.scene_id, sp.prop_id, sp.required_version, s.seq,
         (SELECT t.version FROM prop_timeline t WHERE t.prop_id = sp.prop_id AND t.effective_from_seq <= s.seq
          ORDER BY t.effective_from_seq DESC, t.id DESC LIMIT 1) AS cur
  FROM scene_prop sp JOIN scene s ON s.id = sp.scene_id)
WHERE required_version != cur ORDER BY seq;
-- name: Q20 where props are consumed
SELECT scene_id, prop_id FROM scene_prop WHERE state_out = 'consumed';
-- name: Q21 C4 consumed prop version required again
SELECT later.scene_id FROM scene_prop c
JOIN scene cs ON cs.id = c.scene_id
JOIN scene_prop later ON later.prop_id = c.prop_id AND later.required_version = c.required_version
JOIN scene ls ON ls.id = later.scene_id
WHERE c.state_out = 'consumed' AND ls.seq > cs.seq ORDER BY ls.seq;
-- name: Q22 C3 same performer twice in one scene
SELECT sc.scene_id, ca.performer_id, COUNT(*) FROM scene_cast sc JOIN casting ca ON ca.character_id = sc.character_id
GROUP BY sc.scene_id, ca.performer_id HAVING COUNT(*) > 1;
-- name: Q23 C2 same prop at different places in adjacent scenes
SELECT b.scene_id, a.prop_id FROM scene_prop a
JOIN scene sa ON sa.id = a.scene_id
JOIN scene sb ON sb.seq = sa.seq + 1
JOIN scene_prop b ON b.scene_id = sb.id AND b.prop_id = a.prop_id
WHERE a.placed_at != b.placed_at AND sa.transition_min_after < 5 ORDER BY sb.seq;
-- name: Q24 handoff count
SELECT COUNT(*) FROM prop_handoff;
-- name: Q25 C5 holder changes between uses with no handoff
WITH u AS (
  SELECT sp.prop_id, s.seq, sp.scene_id, sp.holder_start,
         LAG(sp.holder_end) OVER (PARTITION BY sp.prop_id ORDER BY s.seq) AS prev_end,
         LAG(s.seq)         OVER (PARTITION BY sp.prop_id ORDER BY s.seq) AS prev_seq
  FROM scene_prop sp JOIN scene s ON s.id = sp.scene_id)
SELECT scene_id, prop_id FROM u
WHERE prev_end IS NOT NULL AND holder_start IS NOT NULL AND prev_end != holder_start
AND NOT EXISTS (SELECT 1 FROM prop_handoff h JOIN scene hs ON hs.id = h.scene_id
                WHERE h.prop_id = u.prop_id AND h.from_character = u.prev_end
                AND h.to_character = u.holder_start AND hs.seq BETWEEN u.prev_seq AND u.seq)
ORDER BY seq;
-- name: Q26 C3 quick change between adjacent scenes
SELECT DISTINCT sb.id, pa.performer_id
FROM scene sa JOIN scene sb ON sb.seq = sa.seq + 1
JOIN scene_cast ca ON ca.scene_id = sa.id JOIN casting pa ON pa.character_id = ca.character_id
JOIN scene_cast cb ON cb.scene_id = sb.id JOIN casting pb ON pb.character_id = cb.character_id AND pb.performer_id = pa.performer_id
WHERE ca.character_id != cb.character_id AND sa.transition_min_after < 3
AND NOT EXISTS (SELECT 1 FROM scene_cast x JOIN casting px ON px.character_id = x.character_id
                WHERE x.scene_id = sb.id AND px.performer_id = pa.performer_id AND x.character_id = ca.character_id)
AND NOT EXISTS (SELECT 1 FROM scene_cast y JOIN casting py ON py.character_id = y.character_id
                WHERE y.scene_id = sa.id AND py.performer_id = pa.performer_id AND y.character_id = cb.character_id);
-- name: Q27 handoffs in order logged
SELECT prop_id, scene_id FROM prop_handoff ORDER BY id;
-- name: Q28 scenes with less than 3 minutes before the next
SELECT COUNT(*) FROM scene WHERE transition_min_after < 3;
-- name: Q29 requirements that ask for version V2
SELECT COUNT(*) FROM scene_prop WHERE required_version = 'V2';
-- name: Q30 users per role
SELECT role, COUNT(*) FROM app_user GROUP BY role ORDER BY role;
