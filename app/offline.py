"""Offline support: the pack a phone keeps while the server is off, and applying what it recorded."""
import hashlib, json, os
from datetime import date, datetime
from . import engine as eng, ladders, media, variety
from .db import q, x, one

HERE = os.path.dirname(__file__)


def version():
    """Changes whenever any app file changes, so phones pick up new code."""
    h = hashlib.sha1()
    for root, _, files in sorted(os.walk(HERE)):
        for f in sorted(files):
            if f.endswith((".py", ".html", ".js", ".css", ".png")):
                h.update(open(os.path.join(root, f), "rb").read())
    return h.hexdigest()[:12]


VERSION = version()


def lift_series(uid, limit=None, since=""):
    """Per exercise, the best of each session over time, most-trained first: [{id, name, unit, points: [(date, value)]}]."""
    out = []
    for e in q("""SELECT e.*, COUNT(DISTINCT s.workout_id) n FROM exercises e JOIN sets s ON s.exercise_id=e.id JOIN workouts w ON w.id=s.workout_id
                  WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 GROUP BY e.id ORDER BY n DESC, e.name""", (uid,)):
        pts = {}
        for s in q("""SELECT s.weight, s.reps, w.finished FROM sets s JOIN workouts w ON w.id=s.workout_id
                      WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0 AND w.finished>=? ORDER BY w.finished""", (uid, e["id"], since)):
            d = s["finished"][:10]
            pts[d] = max(pts.get(d, 0), eng.e1rm(e, s))
        if pts:
            out.append(dict(id=e["id"], name=e["name"], unit=" kg" if e["load"] in eng.KIND else " " + eng.unit(e), points=eng.thin(list(pts.items()), 40)))
        if limit and len(out) >= limit:
            break
    return out


BODY_KEYS = ("weight", "fat_pct", "muscle_kg", "water_pct", "bone_kg")


def body_series(uid):
    rows = q("SELECT * FROM metrics WHERE user_id=? ORDER BY date", (uid,))
    keep = {p[0] for p in eng.thin([(r["date"], 1) for r in rows], 60, best=None)}
    return [dict(date=r["date"], **{k: r[k] for k in BODY_KEYS}) for r in rows if r["date"] in keep]


def pack():
    people = []
    for u in q("SELECT * FROM users ORDER BY id"):
        wk = eng.week(u)
        nxt = eng.next_day(u["id"])
        days = []
        for d in eng.plan(u["id"], "all"):
            names = [i["name"] for i in d["items"]]
            if not names:
                continue
            days.append(dict(id=d["day"]["id"], idx=d["day"]["idx"], name=d["day"]["name"], bonus=d["day"]["bonus"], place=d["day"]["place"] or "home",
                             sig=[(i["id"], i["sets"]) for i in d["items"]], summary=", ".join(names[:3]) + (" + %d more" % (len(names) - 3) if len(names) > 3 else "")))
        t = eng.today(u)
        last = one("SELECT MAX(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL", (u["id"],))["f"]
        people.append(dict(id=u["id"], name=u["name"], xp=u["xp"], level=eng.level(u["xp"]), stage=eng.STAGES[u["stage"]]["name"],
                           week=dict(active=wk["active"], start=str(wk["start"]) if wk["start"] else None, end=str(wk["end"]) if wk["end"] else None,
                                     done=wk["done"], target=wk["target"], streak=wk["streak"], no=wk["no"], paused=str(wk["paused"]) if wk["paused"] else None),
                           levels=ladders.levels(u["id"]), next_idx=nxt["idx"] if nxt else 0, first_idx=eng.cycles(u["id"])[0], cycles=eng.cycles(u["id"])[1], sessions=eng.session_no(u["id"]) - 1, days=days, place=eng.last_place(u["id"]), places=[k for k, _, ready in eng.places(u) if ready], gym_ready=eng.gym_set(), last=last[:10] if last else None,
                           water=dict(base=u["water_goal_ml"] or (2000 if u["sex"] == "m" else 1600), date=t["date"], ml=t["water_ml"]),
                           body=body_series(u["id"]), lifts=lift_series(u["id"], 30)))
    body = dict(people=people, urls=["/offline/day/%d" % d["id"] for p in people for d in p["days"]], media=media.urls())
    body["rev"] = hashlib.sha1((json.dumps(body, sort_keys=True) + VERSION + date.today().isoformat()).encode()).hexdigest()[:12]
    body["synced"] = datetime.now().isoformat(timespec="seconds")
    body["version"] = VERSION
    return body


def apply(data):
    """Store sessions and water recorded on a phone. Safe to receive the same data twice."""
    saved = 0
    for d in data.get("levels") or []:   # difficulty changes made on the phone
        if one("SELECT 1 FROM users WHERE id=?", (d.get("uid"),)) and d.get("slug") in ladders.L and str(d.get("level", "")).isdigit():
            ladders.set_level(d["uid"], d["slug"], int(d["level"]))
    for w in sorted(data.get("workouts") or [], key=lambda w: w.get("finished") or ""):
        u = one("SELECT * FROM users WHERE id=?", (w.get("uid"),))
        cid, fin = str(w.get("cid") or ""), str(w.get("finished") or "")
        sets = [s for s in (w.get("sets") or []) if str(s.get("reps", "")).isdigit() and int(s["reps"]) > 0]
        if not u or not cid or len(fin) < 19 or not sets or one("SELECT 1 FROM workouts WHERE cid=?", (cid,)):
            continue
        items = [i for i in (w.get("items") or []) if isinstance(i, dict) and str(i.get("eid", "")).isdigit()]
        skips = eng.clean_skips(w.get("skipped"), {int(i["eid"]) for i in items})
        gone = {s["eid"] for s in skips}
        wid = x("INSERT INTO workouts(user_id,day_idx,day_name,bonus,stage,plan,started,warm,cool,cid,skipped,place) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (u["id"], int(w.get("day_idx") or 0), str(w.get("day_name") or "Session")[:80], int(w.get("bonus") or 0) if str(w.get("bonus") or 0) in ("0", "1", "2") else 0, u["stage"],
                 json.dumps([i for i in items if int(i["eid"]) not in gone] if skips else (w.get("items") or [])), str(w.get("started") or fin)[:19], 1 if w.get("warm") else 0, 1 if w.get("cool") else 0, cid,
                 json.dumps(skips) if skips else None, w.get("place") if w.get("place") in eng.PLACES else "park" if str(w.get("bonus")) == "1" else "home"))
        for s in sets:
            rir = s.get("rir")
            x("INSERT OR REPLACE INTO sets(workout_id,exercise_id,set_no,weight,reps,rir,lvl) VALUES(?,?,?,?,?,?,?)",
              (wid, int(s["eid"]), int(s["set"]), float(s.get("kg") or 0), int(s["reps"]), int(rir) if str(rir).isdigit() else None,
               int(s["lvl"]) if str(s.get("lvl", "")).isdigit() else None))
        eng.finish(u, wid, fin[:19])
        for s in skips:   # "I can't do this exercise", said on the phone
            ex = one("SELECT * FROM exercises WHERE id=?", (s["eid"],)) if s["reason"] == "cant" else None
            if ex:
                variety.set_cant(u, ex)
        saved += 1
    for d in data.get("metrics") or []:   # weigh-ins entered on the phone
        u = one("SELECT * FROM users WHERE id=?", (d.get("uid"),))
        try:
            day = str(date.fromisoformat(str(d.get("date"))))
        except ValueError:
            continue
        vals = []
        for k in BODY_KEYS:
            try:
                v = float(d.get(k)) if d.get(k) not in (None, "") else None
            except (TypeError, ValueError):
                v = None
            vals.append(v if v is not None and 0 < v < 500 else None)
        if not u or all(v is None for v in vals):
            continue
        eng.weigh_xp(u["id"], day)
        x("INSERT OR REPLACE INTO metrics(user_id,date,weight,fat_pct,muscle_kg,water_pct,bone_kg) VALUES(?,?,?,?,?,?,?)", (u["id"], day, *vals))
    for d in data.get("water") or []:
        u = one("SELECT * FROM users WHERE id=?", (d.get("uid"),))
        try:
            day, ml = str(date.fromisoformat(str(d.get("date")))), int(d.get("ml") or 0)
        except ValueError:
            continue
        if not u or not ml:
            continue
        t = eng.today(u, day)
        total = max(0, min(10000, t["water_ml"] + ml))
        hit = 1 if total >= eng.water_goal(u, day)[0] else 0
        x("UPDATE daily SET water_ml=?, water_xp=? WHERE user_id=? AND date=?", (total, hit, u["id"], day))
        x("UPDATE users SET xp=MAX(0, xp+?) WHERE id=?", (10 * (hit - t["water_xp"]), u["id"]))
    for u in q("SELECT * FROM users"):
        eng.check_badges(u)
    return saved
