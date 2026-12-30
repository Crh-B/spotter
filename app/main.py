import json, os, secrets
from datetime import date, datetime, timedelta
from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse, JSONResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from . import db, seed, support, offline, variety, ladders, media, engine as eng, catalogue, advisor, push, kit, fuel, updates
from .diagrams import diagram
from .db import q, x, one

HERE = os.path.dirname(__file__)
db.init()
db.backup()
seed.run()
push.init()
push.start()
updates.start()
ladders.migrate()
eng.seed_fresh()
eng.relabel()
eng.refresh_park()
eng.migrate_gym()


def secret():
    s = os.environ.get("SECRET_KEY")
    if s:
        return s
    r = one("SELECT v FROM kv WHERE k='secret'")
    if not r:
        x("INSERT INTO kv VALUES('secret',?)", (secrets.token_hex(32),))
        r = one("SELECT v FROM kv WHERE k='secret'")
    return r["v"]


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=secret(), max_age=60 * 60 * 24 * 400, same_site="lax")
app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")
T = Jinja2Templates(directory=os.path.join(HERE, "templates"))
from .version import APP_VERSION
T.env.globals["app_version"] = APP_VERSION
T.env.globals["asset"] = lambda name: "/s/%s/%s" % (offline.VERSION, name)
T.env.filters["kg"] = eng.fmt
T.env.globals["diagram"] = diagram
T.env.globals["visual"] = media.visual
T.env.globals["bench"] = eng.bench_text
T.env.globals["place_names"] = eng.PLACES
T.env.globals["my_places"] = eng.my_places
app.mount("/media", StaticFiles(directory=media.DIR), name="media")
T.env.globals["one_day"] = timedelta(days=1)
T.env.globals["icons"] = {'home': '<svg viewBox="0 0 48 48" width="40" height="40" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 23L24 7l18 16"/><path d="M11 20v20h26V20"/><path d="M20 40V28h8v12"/></svg>', 'park': '<svg viewBox="0 0 48 48" width="40" height="40" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="24" cy="17" r="11"/><path d="M24 14v28M24 26l6-5M24 21l-5-4"/><path d="M8 42h32"/></svg>', 'gym': '<svg viewBox="0 0 48 48" width="40" height="40" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 24h40"/><rect x="8" y="14" width="5" height="20" rx="1.5"/><rect x="14" y="18" width="4" height="12" rx="1"/><rect x="35" y="14" width="5" height="20" rx="1.5"/><rect x="30" y="18" width="4" height="12" rx="1"/></svg>'}
GOALS = {"recomp": "Lose fat and build muscle", "fat_loss": "Lose fat and tone up", "muscle": "Build muscle", "fitness": "General fitness"}


def area_levels(f):
    """The body-area choices from a form, as stored text ('chest:high,legs:none,...') and the list of high ones."""
    lv = {a: (f.get("area_" + a) if f.get("area_" + a) in eng.LEVELS else "regular") for a in eng.AREA_KEYS}
    if all(v == "none" for v in lv.values()):
        lv = {a: "regular" for a in eng.AREA_KEYS}
    high = ",".join(a for a, v in lv.items() if v == "high")
    lv["cardio"] = f.get("area_cardio") if f.get("area_cardio") in eng.LEVELS else "none"   # an add-on, not a body area: off unless asked for
    return ",".join("%s:%s" % (a, v) for a, v in lv.items()), high


def place_list(f):
    """The places ticked on a form, as stored text. Nothing ticked means home."""
    got = [p for p in eng.PLACES if f.get("place_" + p)]
    return ",".join(got or ["home"])


def me(request):
    uid = request.session.get("uid")
    return one("SELECT * FROM users WHERE id=?", (uid,)) if uid else None


def go(url):
    return RedirectResponse(url, 303)


def page(request, name, u, **ctx):
    db.backup()
    ctx.update(update_ready=updates.state()["newer"])
    ctx.update(u=u, lv=eng.level(u["xp"]) if u else None, goals=GOALS, stages=eng.STAGES, note=request.session.pop("note", None))
    return T.TemplateResponse(request, name, ctx)


def num(v):
    try:
        return float(str(v).replace(",", ".")) if str(v).strip() else None
    except ValueError:
        return None


# ---------- who is training ----------
@app.get("/who")
def who(request: Request):
    people = [dict(p=p, lv=eng.level(p["xp"])) for p in q("SELECT * FROM users ORDER BY id")]
    if not people:
        return go("/add")
    return T.TemplateResponse(request, "who.html", dict(people=people))


@app.post("/who/{uid}")
def pick(request: Request, uid: int):
    if one("SELECT 1 FROM users WHERE id=?", (uid,)):
        request.session["uid"] = uid
    return go("/")


@app.get("/add")
def add_form(request: Request):
    first = not one("SELECT 1 FROM users")
    return T.TemplateResponse(request, "add.html", dict(goals=GOALS, first=first, kit=kit.state() if first else None, activity=fuel.ACTIVITY, levels={a: "regular" for a in eng.AREA_KEYS}))


@app.post("/add")
async def add(request: Request):
    """The setup steps, sent as one form. The first person in the house also sets up its kit."""
    f = await request.form()
    first = not one("SELECT 1 FROM users")
    name = str(f.get("name", "")).strip()[:30]
    if not name:
        return T.TemplateResponse(request, "add.html", dict(goals=GOALS, first=first, kit=kit.state() if first else None, activity=fuel.ACTIVITY, levels={a: "regular" for a in eng.AREA_KEYS}, error="Enter a name."), status_code=400)
    age = num(f.get("age"))
    today = date.today()
    height = num(f.get("height_cm"))
    uid = x("INSERT INTO users(name,sex,birth_year,height_cm,goal,focus,spine_care,created) VALUES(?,?,?,?,?,?,?,?)",
            (name, "f" if f.get("sex") == "f" else "m", today.year - int(age) if age and 10 <= age <= 100 else None, height if height and 100 <= height <= 230 else None,
             f.get("goal") if f.get("goal") in GOALS else "recomp", area_levels(f)[1], 1 if f.get("spine_care") else 0, today.isoformat()))
    x("UPDATE users SET areas=?, places=? WHERE id=?", (area_levels(f)[0], place_list(f), uid))
    if f.get("activity") in fuel.ACTIVITY:
        x("UPDATE users SET activity=? WHERE id=?", (f.get("activity"), uid))
    weight, muscle = num(f.get("weight")), num(f.get("muscle_kg"))
    weight = weight if weight and 25 <= weight <= 300 else None
    if muscle and f.get("muscle_unit") == "pct":
        muscle = round(weight * muscle / 100, 2) if weight and muscle < 100 else None
    if weight or muscle:
        x("INSERT OR REPLACE INTO metrics(user_id,date,weight,muscle_kg) VALUES(?,?,?,?)", (uid, today.isoformat(), weight, muscle))
        eng.weigh_xp(uid, today.isoformat())
    data = None
    if first:
        try:
            data = json.loads(f.get("kit") or "")
            assert isinstance(data, dict)
        except (ValueError, AssertionError):
            data = None
    if data is not None:
        kit.save(data, uid, quiet=True)   # builds the plan from the kit just entered
        if any(v for k, v in (data.get("gear") or {}).items() if k.startswith("park_") or k in ("pullup_park", "dips_park")) and not f.get("place_park"):
            x("UPDATE users SET places=places || ',park' WHERE id=?", (uid,))   # they ticked park kit a step later: the park is one of their places
    else:
        eng.build_plan(uid)
    request.session["uid"] = uid
    return go("/")


@app.post("/profile/delete")
def delete_person(request: Request):
    u = me(request)
    if u:
        uid = u["id"]
        for w in q("SELECT id FROM workouts WHERE user_id=?", (uid,)):
            x("DELETE FROM sets WHERE workout_id=?", (w["id"],))
        for d in q("SELECT id FROM plan_days WHERE user_id=?", (uid,)):
            x("DELETE FROM plan_items WHERE day_id=?", (d["id"],))
        for t in ("workouts", "plan_days", "metrics", "badges"):
            x("DELETE FROM %s WHERE user_id=?" % t, (uid,))
        x("DELETE FROM users WHERE id=?", (uid,))
        request.session.clear()
    return go("/who")


# ---------- dashboard ----------
@app.get("/")
def home(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    house = []
    for p in q("SELECT * FROM users ORDER BY id"):
        w = eng.week(p)
        house.append(dict(name=p["name"], done=w["done"], target=w["target"], lv=eng.level(p["xp"]), streak=w["streak"], me=p["id"] == u["id"]))
    wk = eng.week(u)
    open_w = one("SELECT * FROM workouts WHERE user_id=? AND finished IS NULL ORDER BY id DESC", (u["id"],))
    eng.check_badges(u)
    badges = [dict(name=eng.BADGES[b["key"]][0], desc=eng.BADGES[b["key"]][1], got=True, date=b["earned"], date_nice=eng.nice_day(b["earned"]), pct=100) for b in q("SELECT * FROM badges WHERE user_id=? ORDER BY earned DESC", (u["id"],)) if b["key"] in eng.BADGES and ":" not in b["key"]]
    got = {b["name"] for b in badges}
    hints = eng.badge_hints(u)
    locked = [dict(name=n, desc=d, got=False, date="", hint=hints.get(k, ("", 0))[0], pct=hints.get(k, ("", 0))[1]) for k, (n, d) in eng.BADGES.items() if n not in got and ":" not in k]
    goal, trained = eng.water_goal(u)
    last = one("SELECT MAX(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL", (u["id"],))["f"]
    nxt_day = eng.next_day(u["id"])
    where = []
    for key, name, ready in eng.places(u):
        d = eng.next_day(u["id"], key) if ready else None
        names = [ladders.name(u["id"], i) for i in q("SELECT e.* FROM plan_items i JOIN exercises e ON e.id=i.exercise_id WHERE i.day_id=? ORDER BY i.ord", (d["id"],))] if d else []
        where.append(dict(key=key, name=name, ready=bool(d and names), day=d, setup=key == "gym" and not eng.gym_set(), summary=", ".join(names[:3]) + (" + %d more" % (len(names) - 3) if len(names) > 3 else "")))
    wk_now = eng.week(u)
    slot_label = eng.slot(wk_now["no"], wk_now["done"] if wk_now["active"] else 0, wk_now["target"])
    done_today = bool(one("SELECT 1 FROM workouts WHERE user_id=? AND finished LIKE ?", (u["id"], date.today().isoformat() + "%")))
    pause_row = one("SELECT * FROM pauses WHERE user_id=? AND end>? ORDER BY start", (u["id"], date.today().isoformat()))
    return page(request, "home.html", u, outlook=eng.outlook(u), fresh=eng.fresh(u["id"]), done_today=done_today, pause=pause_row, today=date.today().isoformat(), nxt_label=eng.label(u["id"], nxt_day) if nxt_day else "", session_no=eng.session_no(u["id"]), block=variety.block(u), block_flash=request.session.pop("block", None), house=house, last=eng.ago(last), wk=wk, week_end=int(datetime.combine(wk["end"], datetime.min.time()).timestamp() * 1000) if wk["active"] else 0, day=eng.today(u), water_goal=goal, trained=trained, habits=eng.HABITS, nxt=eng.next_day(u["id"]), open_w=open_w,
                where=where, last_place=eng.last_place(u["id"]), slot_label=slot_label,
                badges=badges + locked, achievements=eng.achievements(u), tiers=eng.TIERS, up=eng.can_level_up(u), done=wk["done"], target=wk["target"], streak=wk["streak"])


@app.post("/stage-up")
def stage_up(request: Request):
    u = me(request)
    up = u and eng.can_level_up(u)
    if up and up["ready"]:
        x("UPDATE users SET stage=stage+1, xp=xp+200 WHERE id=?", (u["id"],))
        eng.build_plan(u["id"])
        eng.check_badges(me(request))
    return go("/plan")


# ---------- workout ----------
@app.post("/workout/start/{day_id}")
async def start(request: Request, day_id: int):
    u = me(request)
    f = await request.form()
    d = u and one("SELECT * FROM plan_days WHERE id=? AND user_id=?", (day_id, u["id"]))
    if not d:
        return go("/")
    if d["place"] == "gym" and not eng.gym_set():   # the first gym session: ask what the gym has, then start
        return go("/gym?then=%s" % ("next" if not d["bonus"] else "home"))
    x("DELETE FROM workouts WHERE user_id=? AND finished IS NULL AND warm=0 AND cool=0 AND id NOT IN (SELECT workout_id FROM sets)", (u["id"],))
    open_w = one("SELECT id FROM workouts WHERE user_id=? AND finished IS NULL ORDER BY id DESC", (u["id"],))
    if open_w:   # never start a blank session over one that already has work logged
        return go("/workout/%d?resumed=1" % open_w["id"])
    items = [dict(eid=i["exercise_id"], sets=i["sets"]) for i in q("SELECT * FROM plan_items WHERE day_id=? ORDER BY ord", (day_id,))]
    skips = eng.clean_skips(f.get("skipped") or "[]", {i["eid"] for i in items})   # chosen in the preview: left out of today only
    gone = {s["eid"] for s in skips}
    if len(gone) < len(items):
        items = [i for i in items if i["eid"] not in gone]
    else:
        skips = []
    wid = x("INSERT INTO workouts(user_id,day_idx,day_name,bonus,stage,plan,started,skipped,place) VALUES(?,?,?,?,?,?,?,?,?)",
            (u["id"], d["idx"], eng.label(u["id"], d), d["bonus"], u["stage"], json.dumps(items), datetime.now().isoformat(timespec="seconds"), json.dumps(skips) if skips else None, d["place"] or "home"))
    return go("/workout/%d" % wid)


@app.post("/workout/{wid}/drop/{eid}")
def workout_drop(request: Request, wid: int, eid: int, why: str = Form("mood")):
    """Leave an exercise out of a session that is already running: just for today, or for good ("I can't do this")."""
    u = me(request)
    w = u and one("SELECT * FROM workouts WHERE id=? AND user_id=? AND finished IS NULL", (wid, u["id"]))
    ex = w and one("SELECT * FROM exercises WHERE id=?", (eid,))
    items = json.loads(w["plan"] or "[]") if w else []
    if ex and any(i["eid"] == eid for i in items):
        if len(items) < 2:
            request.session["note"] = "That is the only exercise left. Finish the session instead."
            return go("/workout/%d" % wid)
        skips = [s for s in json.loads(w["skipped"] or "[]") if s.get("eid") != eid] + [dict(eid=eid, reason="cant" if why == "cant" else "mood", parts=[])]
        x("DELETE FROM sets WHERE workout_id=? AND exercise_id=?", (wid, eid))
        x("UPDATE workouts SET plan=?, skipped=? WHERE id=?", (json.dumps([i for i in items if i["eid"] != eid]), json.dumps(skips), wid))
        if why == "cant":
            swapped = variety.set_cant(u, ex)
            request.session["note"] = "%s is out of today's session and out of your plan%s. You can bring it back from the Exercises page." % (
                ex["name"], ", replaced by %s" % eng.listing(sorted(set(swapped))) if swapped else "")
        else:
            request.session["note"] = "%s is skipped for today. It stays in your plan." % ex["name"]
    return go("/workout/%d" % wid)


@app.get("/workout/{wid}")
def workout(request: Request, wid: int):
    u = me(request)
    w = u and one("SELECT * FROM workouts WHERE id=? AND user_id=?", (wid, u["id"]))
    if not w:
        return go("/")
    place = w["place"] if w["place"] in eng.PLACES else "home"
    safeties = "safeties" in eng.have_gear("gym" if place == "gym" else None)
    cards, groups = [], set()
    for it in json.loads(w["plan"]):
        ex = one("SELECT * FROM exercises WHERE id=?", (it["eid"],))
        groups.add(ex["grp"])
        done = {s["set_no"]: s for s in q("SELECT * FROM sets WHERE workout_id=? AND exercise_id=?", (wid, ex["id"]))}
        sug = eng.suggest(u, ex, safeties, place)
        cards.append(dict(ex=ex, sets=it["sets"], done=done, last=eng.last_done(u["id"], ex["id"], wid), seen=bool(eng.history(u["id"], ex["id"], 1)),
                          sug=sug, ramp=[] if w["finished"] else support.ramp(ex, sug["kg"], place), opts=eng.loads(ex["load"], "rack" in ex["needs"], place), lad=ladders.info(u["id"], ex),
                          unit=eng.unit(ex), risky=bool(ex["solo"] and not safeties)))
    legs = sum(1 for c in cards if c["ex"]["grp"] in support.LOWER)
    summary = json.loads(w["summary"]) if w["summary"] else None
    labels = eng.PART_WORDS
    skipped = []
    for s in json.loads(w["skipped"] or "[]"):
        ex = one("SELECT * FROM exercises WHERE id=?", (s["eid"],))
        if ex:
            why = dict(sore="sore " + eng.listing([labels[p] for p in s["parts"]]) if s["parts"] else "sore", time="short on time", pain="pain or injury", kit="kit not available", mood="not today").get(s["reason"], "")
            skipped.append(ladders.name(u["id"], ex) + (" (%s)" % why if why else ""))
    away = away_gear(place, w["bonus"])
    return page(request, "workout.html", u, w=w, cards=cards, summary=summary, skipped=skipped, flash=request.session.pop("flash", None), place=place,
                warmup=warm_items(u, groups, turn_no(w["started"]), legs, away), cooldown=cool_items(u, groups, turn_no(w["started"]), legs, away), resumed=request.query_params.get("resumed"))


def away_gear(place, bonus=0):
    """What the warm-up and cool-down can use away from home: the park's or gym's kit. None at home."""
    if place == "gym":
        return eng.have_gear("gym") | {"gym"}
    return eng.have_gear() if place == "park" or bonus == 1 else None


def turn_no(day):
    """A number that goes up by one each day, so warm-ups and cool-downs rotate from session to session."""
    try:
        return date.fromisoformat(str(day)[:10]).toordinal()
    except ValueError:
        return date.today().toordinal()


def cool_items(u, *args):
    items = support.cooldown(*args)
    return support.without_legs(items) if eng.levels(u)["legs"] == "none" else items


def warm_items(u, groups, n=0, legs=2, park=None):
    """Warm-up list, with the push-ups two rungs easier than this person's working push-up."""
    items = support.warmup(groups, n, legs, park)
    if eng.levels(u)["legs"] == "none":
        items = support.without_legs(items)
    for m in items:
        if m["key"] == "w_pushup":
            m["lad"] = ladders.info(u["id"], one("SELECT * FROM exercises WHERE slug='pushup'"), -2)
    return items


@app.post("/api/level")
async def api_level(request: Request):
    u = me(request)
    d = await request.json()
    if not u or d.get("slug") not in ladders.L:
        return JSONResponse(dict(ok=False), 403)
    ladders.set_level(u["id"], d["slug"], int(d.get("level") or 0))
    return dict(ok=True, level=ladders.level(u["id"], d["slug"]))


@app.post("/api/flag")
async def flag(request: Request):
    u = me(request)
    d = await request.json()
    w = u and one("SELECT * FROM workouts WHERE id=? AND user_id=? AND finished IS NULL", (d.get("wid"), u["id"]))
    if not w or d.get("which") not in ("warm", "cool"):
        return JSONResponse(dict(ok=False), 403)
    x("UPDATE workouts SET %s=? WHERE id=?" % d["which"], (1 if d.get("on") else 0, w["id"]))
    return dict(ok=True)


@app.post("/daily/water")
async def water(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    t = eng.today(u)
    ml = max(0, min(10000, t["water_ml"] + int(num(f.get("ml")) or 0)))
    goal, _ = eng.water_goal(u)
    hit = 1 if ml >= goal else 0
    x("UPDATE daily SET water_ml=?, water_xp=? WHERE user_id=? AND date=?", (ml, hit, u["id"], t["date"]))
    x("UPDATE users SET xp=MAX(0, xp+?) WHERE id=?", (10 * (hit - t["water_xp"]), u["id"]))
    eng.check_badges(me(request))
    return go("/#today")


@app.post("/daily/habit/{key}")
def habit(request: Request, key: str):
    u = me(request)
    if u and key in dict(eng.HABITS):
        t = eng.today(u)
        on = 0 if t[key] else 1
        x("UPDATE daily SET %s=? WHERE user_id=? AND date=?" % key, (on, u["id"], t["date"]))
        x("UPDATE users SET xp=MAX(0, xp+?) WHERE id=?", (5 if on else -5, u["id"]))
    return go("/#today")


@app.post("/api/set")
async def save_set(request: Request):
    u = me(request)
    try:
        d = json.loads(await request.body())
    except ValueError:
        return JSONResponse(dict(ok=False), 400)
    w = u and one("SELECT * FROM workouts WHERE id=? AND user_id=? AND finished IS NULL", (d.get("wid"), u["id"]))
    if not w:
        return JSONResponse(dict(ok=False), 403)
    reps = int(d["reps"]) if str(d.get("reps", "")).strip().isdigit() else 0
    rir = int(d["rir"]) if str(d.get("rir", "")).strip().isdigit() else None
    lvl = int(d["lvl"]) if str(d.get("lvl", "")).strip().isdigit() else None
    x("""INSERT INTO sets(workout_id,exercise_id,set_no,weight,reps,rir,lvl) VALUES(?,?,?,?,?,?,?)
         ON CONFLICT(workout_id,exercise_id,set_no) DO UPDATE SET weight=excluded.weight, reps=excluded.reps, rir=excluded.rir, lvl=excluded.lvl""",
      (w["id"], int(d["eid"]), int(d["set"]), num(d.get("kg")) or 0, reps, rir, lvl))
    return dict(ok=True)


@app.post("/workout/{wid}/finish")
def finish(request: Request, wid: int):
    u = me(request)
    w = u and one("SELECT * FROM workouts WHERE id=? AND user_id=? AND finished IS NULL", (wid, u["id"]))
    if w and one("SELECT 1 FROM sets WHERE workout_id=? AND reps>0", (wid,)):
        r = eng.finish(u, wid)
        request.session["flash"] = r
    return go("/workout/%d" % wid)


@app.post("/workout/{wid}/discard")
def discard(request: Request, wid: int):
    u = me(request)
    if u and one("SELECT 1 FROM workouts WHERE id=? AND user_id=? AND finished IS NULL", (wid, u["id"])):
        x("DELETE FROM sets WHERE workout_id=?", (wid,))
        x("DELETE FROM workouts WHERE id=?", (wid,))
    return go("/")


# ---------- offline mode ----------
@app.get("/sw.js")
def service_worker():
    js = open(os.path.join(HERE, "static", "sw.js")).read().replace("__VERSION__", offline.VERSION)
    return Response(js, media_type="application/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest():
    return JSONResponse(dict(name="Spotter", short_name="Spotter", start_url="/", scope="/", display="standalone",
                             background_color="#12151a", theme_color="#12151a",
                             icons=[dict(src="/static/icon-192.png", sizes="192x192", type="image/png"),
                                    dict(src="/static/icon-512.png", sizes="512x512", type="image/png", purpose="any maskable")]),
                        media_type="application/manifest+json")


@app.get("/app")
def offline_home(request: Request):
    return T.TemplateResponse(request, "app.html", dict(u=None, shell=True))


@app.get("/s/{ver}/{name}")
def asset_file(ver: str, name: str):
    """App files under an address that changes with every update, so a phone or browser can never pair a new page with old styles or scripts."""
    path = os.path.join(HERE, "static", os.path.basename(name))
    if not name.endswith((".css", ".js")) or not os.path.isfile(path):
        return Response("Not found", 404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/api/ping")
def api_ping():
    return dict(ok=True, version=APP_VERSION)


# ---------- updates ----------
@app.get("/update")
def update_page(request: Request, check: int = 0):
    u = me(request)
    if not u:
        return go("/who")
    st = updates.check(force=bool(check))
    if check:
        return go("/update")
    return page(request, "update.html", u, st=st, updater=updates.updater_there(), started=request.session.pop("updating", None))


@app.post("/update")
def update_now(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    st = updates.check(force=True)
    if st["newer"] and updates.updater_there():
        updates.install()
        request.session["updating"] = st["latest"]
    return go("/update")



@app.get("/api/pack")
def api_pack():
    return JSONResponse(offline.pack(), headers={"Cache-Control": "no-store"})


@app.post("/api/sync")
async def api_sync(request: Request):
    try:
        data = json.loads(await request.body())
    except ValueError:
        return JSONResponse(dict(ok=False), 400)
    saved = offline.apply(data)
    return JSONResponse(dict(ok=True, saved=saved, pack=offline.pack()), headers={"Cache-Control": "no-store"})


@app.get("/offline/day/{day_id}")
def offline_day(request: Request, day_id: int):
    """The session page for one plan day, built so the phone can keep a copy and run it with the server off."""
    d = one("SELECT * FROM plan_days WHERE id=?", (day_id,))
    u = d and one("SELECT * FROM users WHERE id=?", (d["user_id"],))
    if not u:
        return Response("This plan day no longer exists. Open Spotter with the server on to refresh.", 404)
    place = "park" if d["bonus"] == 1 else d["place"] if d["place"] in eng.PLACES else "home"
    safeties = "safeties" in eng.have_gear("gym" if place == "gym" else None)
    cards, groups, items = [], set(), []
    rows = q("SELECT * FROM plan_items WHERE day_id=? ORDER BY ord", (day_id,))
    in_day, usable = {r["exercise_id"] for r in rows}, eng.usable_exercises(u, place)
    for it in rows:
        ex = one("SELECT * FROM exercises WHERE id=?", (it["exercise_id"],))
        groups.add(ex["grp"])
        items.append(dict(eid=ex["id"], sets=it["sets"]))
        sug = eng.suggest(u, ex, safeties, place)
        cards.append(dict(ex=ex, sets=it["sets"], done={}, last=eng.last_date(u["id"], ex["id"]), seen=bool(eng.history(u["id"], ex["id"], 1)),
                          sug=sug, ramp=support.ramp(ex, sug["kg"], place), opts=eng.loads(ex["load"], "rack" in ex["needs"], place), lad=ladders.info(u["id"], ex), unit=eng.unit(ex), risky=bool(ex["solo"] and not safeties),
                          parts=eng.parts(ex), name=ladders.name(u["id"], ex),
                          alts=[dict(id=e["id"], name=ladders.name(u["id"], e), muscles=e["muscles"]) for e in usable if e["grp"] == ex["grp"] and e["id"] not in in_day]))
    local = dict(uid=u["id"], who=u["name"], day_id=d["id"], day_idx=d["idx"], day_name=eng.label(u["id"], d), name=d["name"], bonus=d["bonus"], place=place, items=items)
    legs = sum(1 for c in cards if c["ex"]["grp"] in support.LOWER)
    w = dict(id=0, day_name=eng.label(u["id"], d), started="", finished=None, warm=0, cool=0, xp=0)
    away = away_gear(place, d["bonus"])
    return T.TemplateResponse(request, "workout.html", dict(u=None, shell=True, w=w, cards=cards, summary=None, flash=None, local=local, skipped=[], parts=[(k, label, eng.PART_WORDS[k]) for k, label, _ in eng.PARTS], place=place,
                              warmup=warm_items(u, groups, turn_no(""), legs, away), cooldown=cool_items(u, groups, turn_no(""), legs, away), resumed=None),
                              headers={"Cache-Control": "no-store"})


# ---------- pausing the week, and what to do about a missed one ----------
@app.post("/pause")
async def pause(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    try:
        start = max(date.today(), date.fromisoformat(str(f.get("start") or "")[:10]))
    except ValueError:
        start = date.today()
    weeks = int(max(1, min(52, num(f.get("weeks", "")) or 1)))
    x("DELETE FROM pauses WHERE user_id=? AND end>?", (u["id"], date.today().isoformat()))   # one pause at a time: a new one replaces what is running or planned
    x("INSERT INTO pauses(user_id,start,end,reason) VALUES(?,?,?,?)", (u["id"], start.isoformat(), (start + timedelta(days=7 * weeks)).isoformat(), str(f.get("reason") or "").strip()[:80]))
    return go("/")


@app.post("/pause/end")
def pause_end(request: Request):
    u = me(request)
    if u:
        today = date.today().isoformat()
        x("DELETE FROM pauses WHERE user_id=? AND start>=?", (u["id"], today))            # not begun yet: drop it
        x("UPDATE pauses SET end=? WHERE user_id=? AND end>?", (today, u["id"], today))   # running: the clock restarts today
    return go("/")


@app.post("/streak/{choice}")
def streak_choice(request: Request, choice: str):
    u = me(request)
    if u and choice in ("keep", "reset"):
        eng.decide_streak(u, choice)
    return go("/")


# ---------- a different workout today ----------
@app.get("/choose")
def choose(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    nxt = eng.next_day(u["id"])
    days = eng.plan(u["id"])
    view = lambda d: dict(day=d["day"], n=len(d["items"]), names=[i["name"] for i in d["items"]], label=eng.label(u["id"], d["day"]))
    cover = {c["key"]: c for c in advisor.report(u)["cover"]}
    quiet = [a for a, keys in (("chest", ("chest",)), ("back", ("back", "lower_back")), ("shoulders", ("shoulders", "rear_delts")), ("arms", ("biceps", "triceps", "forearms")),
                               ("legs", ("quads", "hamstrings", "glutes", "calves")), ("core", ("abs",))) if eng.levels(u)[a] != "none" and all(cover.get(k, {}).get("level") in ("none", "light") for k in keys if k in cover)]
    return page(request, "choose.html", u, nxt=nxt, planned=[view(d) for d in days if not d["day"]["bonus"]], park=[view(d) for d in days if d["day"]["bonus"] == 1],
                favs=[view(d) for d in days if d["day"]["bonus"] == 2 and d["day"]["fav"]], built=[view(d) for d in days if d["day"]["bonus"] == 2 and not d["day"]["fav"]],
                areas=[a for a in catalogue.AREAS if eng.levels(u)[a[0]] != "none"], limits=eng.LIMITS, sizes=eng.SIZES, quiet=quiet, park_on=any(k.startswith("park_") or k in ("pullup_park", "dips_park") for k in eng.have_gear()))


@app.post("/choose/build")
async def choose_build(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    d = eng.build_choice(u, f.getlist("area"), f.get("limit") or "all", f.get("size") or "normal")
    if not d:
        request.session["note"] = "Nothing fits those choices with the kit you have. Try more body areas or fewer limits."
        return go("/choose")
    return go("/offline/day/%d?preview=1" % d["id"])


@app.post("/choose/save/{day_id}")
def choose_save(request: Request, day_id: int, name: str = Form("")):
    u = me(request)
    if u and one("SELECT 1 FROM plan_days WHERE id=? AND user_id=? AND bonus=2", (day_id, u["id"])):
        name = name.strip()[:40]
        if name:
            x("UPDATE plan_days SET fav=1, name=? WHERE id=?", (name, day_id))
            request.session["note"] = "Saved as a favourite: %s." % name
        else:
            request.session["note"] = "Give it a name to save it."
    return go("/choose")


@app.post("/choose/delete/{day_id}")
def choose_delete(request: Request, day_id: int):
    u = me(request)
    if u and one("SELECT 1 FROM plan_days WHERE id=? AND user_id=? AND bonus=2", (day_id, u["id"])):
        x("DELETE FROM plan_items WHERE day_id=?", (day_id,))
        x("DELETE FROM plan_days WHERE id=?", (day_id,))
    return go("/choose")


# ---------- food targets ----------
@app.get("/nutrition")
def nutrition(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    return page(request, "nutrition.html", u, r=fuel.report(u), goal_name=GOALS.get(u["goal"], ""))


@app.post("/nutrition")
async def nutrition_save(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    h, age = num(f.get("height_cm")), num(f.get("age"))
    if h and 100 <= h <= 230:
        x("UPDATE users SET height_cm=? WHERE id=?", (h, u["id"]))
    if age and 10 <= age <= 100:
        x("UPDATE users SET birth_year=? WHERE id=?", (date.today().year - int(age), u["id"]))
    if f.get("activity") in fuel.ACTIVITY:
        x("UPDATE users SET activity=? WHERE id=?", (f.get("activity"), u["id"]))
    if f.get("goal") in GOALS:
        x("UPDATE users SET goal=? WHERE id=?", (f.get("goal"), u["id"]))
    if f.get("reset"):
        x("UPDATE users SET kcal_adj=0, kcal_adj_on=NULL WHERE id=?", (u["id"],))
    return go("/nutrition")


@app.get("/reminders")
def reminders_page(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    rules = []
    for r in q("SELECT * FROM reminders WHERE user_id=? ORDER BY kind, days", (u["id"],)):
        last = push.last_done(u["id"], r["kind"])
        title, body = push.text(r)
        rules.append(dict(r=r, what=push.KINDS[r["kind"]][0], title=title, body=body, last=eng.nice_day(last.isoformat()) if last else None,
                          gap=(date.today() - last).days if last else None))
    return page(request, "reminders.html", u, rules=rules, ready=push.READY, phones=q("SELECT * FROM push_subs WHERE user_id=? ORDER BY id", (u["id"],)), kinds=push.KINDS)


@app.post("/reminders/add")
def reminders_add(request: Request, kind: str = Form("workout"), days: int = Form(3), message: str = Form(""), at: str = Form("18:00")):
    u = me(request)
    if u and kind in push.KINDS:
        try:
            hh, mm = [int(v) for v in at.split(":")[:2]]
            assert 0 <= hh < 24 and 0 <= mm < 60
        except (ValueError, AssertionError):
            hh, mm = 18, 0
        x("INSERT INTO reminders(user_id,kind,days,message,at,created) VALUES(?,?,?,?,?,?)",
          (u["id"], kind, max(1, min(60, days)), message.strip()[:160], "%02d:%02d" % (hh, mm), datetime.now().isoformat(timespec="seconds")))
        request.session["note"] = "Reminder saved. Press Test on it to see how it arrives."
    return go("/reminders")


@app.post("/reminders/{rid}/delete")
def reminders_delete(request: Request, rid: int):
    u = me(request)
    if u:
        x("DELETE FROM reminders WHERE id=? AND user_id=?", (rid, u["id"]))
    return go("/reminders")


@app.post("/reminders/{rid}/test")
def reminders_test(request: Request, rid: int):
    """Send this reminder now, exactly as it would arrive, so nobody has to wait days to see it."""
    u = me(request)
    r = u and one("SELECT * FROM reminders WHERE id=? AND user_id=?", (rid, u["id"]))
    if r:
        if not one("SELECT 1 FROM push_subs WHERE user_id=?", (u["id"],)):
            request.session["note"] = "No phone has notifications turned on for %s yet. Do step 1 on the phone first, then press Test again." % u["name"]
        else:
            title, body = push.text(r)
            ok, bad, errs = push.send(u["id"], title, body, "/body" if r["kind"] == "weigh" else "/")
            request.session["note"] = ("Test sent to %d phone%s. It should arrive within a few seconds." % (ok, "" if ok == 1 else "s") if ok else "The test could not be sent.") \
                + (" " + " ".join(dict.fromkeys(errs)) if errs else "")
    return go("/reminders")


@app.get("/api/push/key")
def push_key():
    return dict(key=push.public_key() if push.READY else None)


@app.post("/api/push/subscribe")
async def push_subscribe(request: Request):
    u = me(request)
    d = await request.json()
    return dict(ok=bool(u and push.READY and push.subscribe(u["id"], d.get("sub") or {}, d.get("origin"), d.get("device"))))


@app.post("/api/push/unsubscribe")
async def push_unsubscribe(request: Request):
    u = me(request)
    d = await request.json()
    if u:
        x("DELETE FROM push_subs WHERE user_id=? AND endpoint=?", (u["id"], str(d.get("endpoint") or "")))
    return dict(ok=True)


@app.get("/reminders.ics")
def reminders(request: Request, time: str = "18:00", message: str = "", minutes: int = 45):
    """Workout reminders as a calendar file: the phone's own calendar then does the reminding, whether or not the server is on."""
    days = [d for d in request.query_params.getlist("day") if d in ("MO", "TU", "WE", "TH", "FR", "SA", "SU")]
    try:
        hh, mm = [int(v) for v in time.split(":")[:2]]
        assert 0 <= hh < 24 and 0 <= mm < 60
    except (ValueError, AssertionError):
        hh, mm = 18, 0
    if not days:
        return Response("Pick at least one day.", 400)
    esc = lambda t: t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")
    text = esc((message or "Time to train").strip()[:120])
    order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    first = date.today()
    while order[first.weekday()] not in days:
        first += timedelta(days=1)
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Spotter//Reminders//EN", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
             "UID:spotter-%s@spotter" % secrets.token_hex(8), "DTSTAMP:" + stamp,
             "DTSTART:%s" % datetime.combine(first, datetime.min.time()).replace(hour=hh, minute=mm).strftime("%Y%m%dT%H%M%S"),   # no time zone: the phone's local time
             "DURATION:PT%dM" % max(5, min(240, minutes)), "RRULE:FREQ=WEEKLY;BYDAY=" + ",".join(d for d in order if d in days),
             "SUMMARY:" + text, "DESCRIPTION:Reminder from Spotter. Delete this repeating event in your calendar to stop it.",
             "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + text, "TRIGGER:PT0M", "END:VALARM", "END:VEVENT", "END:VCALENDAR"]
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="spotter-reminders.ics"'})


# ---------- suggestions ----------
@app.get("/suggestions")
def suggestions(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    return page(request, "suggestions.html", u, r=advisor.report(u))


# ---------- exercise catalogue ----------
@app.get("/exercises")
def exercises(request: Request, part: str = "", kit: str = "", where: str = ""):
    u = me(request)
    if not u:
        return go("/who")
    where = where if where in eng.PLACES else ""
    if where and not part and not kit:
        part = "all"
    all_e, ks = catalogue.entries(u), catalogue.kits()
    title, sections = catalogue.view(u, part or None, kit or None, where or None)
    for k in ks:
        k["count"] = sum(1 for e in all_e if catalogue.uses(e["ex"], k))
    base = "/exercises?" + ("part=%s" % part if part else "kit=%s" % kit)
    return page(request, "catalogue.html", u, here=str(request.url.path) + ("?" + request.url.query if request.url.query else ""), total=len(all_e), part=part, kit=kit, where=where, base=base, title=title, sections=sections, count=sum(len(l) for _, l in sections),
                area_chips=[(k, n, sum(1 for e in all_e if e["main"] == k)) for k, n, _ in catalogue.AREAS], kit_chips=[k for k in ks if not k.get("gym")], gym_chips=[k for k in ks if k.get("gym")],
                place_chips=[(k, n, sum(1 for e in all_e if k in e["where"]), k in eng.my_places(u)) for k, n in eng.PLACES.items()])


# ---------- your own exercise clips ----------
@app.get("/clips")
def clips(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    have = media.index()
    rows, seen = [], set()

    def add(group, name, key):
        if key in seen:
            return
        seen.add(key)
        rows.append(dict(group=group, name=name, key=key, url=media.url(key)))
    for e in q("SELECT * FROM exercises ORDER BY name"):
        if e["slug"] in ladders.L:
            for n, _, d in ladders.L[e["slug"]][1]:
                add("Exercises", n, d)
        add("Exercises", e["name"], e["slug"])
    for k, m in support.M.items():
        if m[3]:
            add("Warm-up, stretches and roller", m[0], m[3])
    return page(request, "clips.html", u, rows=rows, count=len(have), total=len(rows), msg=request.session.pop("clips", None), max_mb=media.MAX_BYTES // 1024 // 1024)


@app.post("/clips")
async def clips_upload(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    ok, bad = 0, []
    for up in f.getlist("files"):
        if not getattr(up, "filename", ""):
            continue
        key = str(f.get("key") or "") or up.filename.rpartition(".")[0].strip().lower().replace(" ", "_").replace("-", "_")
        if media.save(key, up.filename, await up.read()):
            ok += 1
        else:
            bad.append(up.filename)
    if f.get("remove"):
        media.remove(str(f["remove"]))
        request.session["clips"] = "Removed. The built-in diagram is back for that one."
    else:
        request.session["clips"] = "%d clip%s added." % (ok, "" if ok == 1 else "s") + (" Skipped (wrong name, type or too large): " + ", ".join(bad[:8]) if bad else "")
    return go("/clips")


# ---------- plan ----------
@app.get("/plan")
def plan(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    mine = eng.my_places(u)
    place = request.query_params.get("place") if request.query_params.get("place") in mine else mine[0]
    ok = eng.usable_exercises(u, place)
    days = {(r["day_idx"], r["bonus"]): eng.ago(r["f"]) for r in q("SELECT day_idx, bonus, MAX(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL GROUP BY day_idx, bonus", (u["id"],))}
    lasts = {e["id"]: eng.last_done(u["id"], e["id"]) for e in ok}
    names = {e["id"]: ladders.name(u["id"], e) for e in ok}
    return page(request, "plan.html", u, names=names, days=days, lasts=lasts, shuffled=request.session.pop("shuffle", None), block=variety.block(u), place=place, places=eng.places(u), plan=eng.plan(u["id"], place) + ([d for d in eng.plan(u["id"]) if d["day"]["bonus"]] if place == "home" else []), alts={g: [e for e in ok if e["grp"] == g] for g in {e["grp"] for e in ok}},
                up=eng.can_level_up(u))


@app.post("/plan/add/{slug}")
def plan_add(request: Request, slug: str, back: str = Form("/suggestions")):
    """Add an exercise to the plan for good (from Suggestions), in the workout that has the least in it."""
    u = me(request)
    ex = u and next((e for e in eng.usable_exercises(u) if e["slug"] == slug and not eng.at_park(e)), None)
    if ex:
        d = eng.add_to_plan(u, ex)
        request.session["note"] = ("%s added to %s, %d sets. It stays there until you remove it on the Plan page." % (ex["name"], d["name"], eng.STAGES[u["stage"]]["sets"])
                                   if d else "%s is already in your plan." % ex["name"])
    return go(back if back.startswith("/") and not back.startswith("//") else "/suggestions")


@app.post("/plan/remove/{item_id}")
def plan_remove(request: Request, item_id: int):
    u = me(request)
    it = u and one("SELECT i.*, e.name FROM plan_items i JOIN plan_days d ON d.id=i.day_id JOIN exercises e ON e.id=i.exercise_id WHERE i.id=? AND d.user_id=?", (item_id, u["id"]))
    if it:
        if one("SELECT COUNT(*) c FROM plan_items WHERE day_id=?", (it["day_id"],))["c"] <= 3:
            request.session["note"] = "A workout needs at least three exercises. Change this one for something else instead."
        else:
            x("DELETE FROM plan_items WHERE id=?", (item_id,))
            request.session["note"] = "%s removed from this workout." % it["name"]
    return go("/plan?place=%s" % (day_place(it["day_id"]) if it else "home"))


@app.post("/plan/swap/{item_id}")
async def swap(request: Request, item_id: int):
    u = me(request)
    f = await request.form()
    it = u and one("SELECT i.* FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE i.id=? AND d.user_id=?", (item_id, u["id"]))
    place = day_place(it["day_id"]) if it else "home"
    if it and any(e["id"] == int(f["exercise_id"]) for e in eng.usable_exercises(u, place)):
        x("UPDATE plan_items SET exercise_id=?, sets=? WHERE id=?", (int(f["exercise_id"]), max(1, min(6, int(f.get("sets", it["sets"])))), item_id))
    return go("/plan?place=%s" % place)


def day_place(day_id):
    d = one("SELECT bonus, place FROM plan_days WHERE id=?", (day_id,))
    return "home" if not d else "park" if d["bonus"] == 1 else d["place"] if d["place"] in eng.PLACES else "home"


@app.post("/api/swap")
async def api_swap(request: Request):
    """Change one exercise of a plan day for another of the same area (used from the preview)."""
    u = me(request)
    d = await request.json()
    try:
        day_id, old, new = int(d["day_id"]), int(d["eid"]), int(d["new"])
    except (KeyError, TypeError, ValueError):
        return JSONResponse(dict(ok=False, error="bad request"), 400)
    it = u and one("SELECT i.* FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE d.id=? AND d.user_id=? AND i.exercise_id=?", (day_id, u["id"], old))
    if not it:
        return JSONResponse(dict(ok=False, error="That day belongs to someone else. Switch person first."), 403)
    cur = one("SELECT * FROM exercises WHERE id=?", (old,))
    pick = next((e for e in eng.usable_exercises(u, day_place(day_id)) if e["id"] == new and e["grp"] == cur["grp"]), None)
    if not pick or one("SELECT 1 FROM plan_items WHERE day_id=? AND exercise_id=?", (day_id, new)):
        return JSONResponse(dict(ok=False, error="That exercise cannot go there."), 400)
    x("UPDATE plan_items SET exercise_id=? WHERE id=?", (new, it["id"]))
    return dict(ok=True)


@app.post("/plan/shuffle/{item_id}")
def plan_shuffle(request: Request, item_id: int):
    u = me(request)
    if u:
        new = variety.shuffle(u, item_id)
        request.session["shuffle"] = "Swapped in %s." % new["name"] if new else "Nothing else available for that area with your current kit."
    it = one("SELECT day_id FROM plan_items WHERE id=?", (item_id,))
    return go("/plan?place=%s" % (day_place(it["day_id"]) if it else "home"))


@app.post("/block/next")
def block_next(request: Request):
    u = me(request)
    if u and variety.block(u)["ready"]:
        request.session["block"] = variety.next_block(u)
        eng.check_badges(me(request))
    return go("/")


@app.post("/plan/rebuild")
def rebuild(request: Request):
    u = me(request)
    if u:
        eng.build_plan(u["id"])
    return go("/plan")


# ---------- the gym's kit, asked the first time a gym session is started ----------
@app.get("/gym")
def gym_page(request: Request, then: str = ""):
    u = me(request)
    if not u:
        return go("/who")
    return page(request, "gym.html", u, kit=kit.state(), then=then if then in ("next", "home") else "")


@app.post("/gym")
async def gym_save(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    try:
        ticked = json.loads(f.get("kit") or "{}").get("gear") or {}
    except ValueError:
        ticked = {}
    before = eng.have_gear("gym")
    for k in kit.GYM:
        x("UPDATE gear SET have=? WHERE key=?", (1 if ticked.get(k) else 0, k))
    x("INSERT OR REPLACE INTO kv VALUES('gym_set','1')")
    if eng.have_gear("gym") != before or True:
        for p in q("SELECT id FROM users"):
            if one("SELECT 1 FROM plan_days WHERE user_id=? AND bonus=0", (p["id"],)):
                eng.build_place(p["id"], "gym")
    d = eng.next_day(u["id"], "gym") if f.get("then") == "next" else None
    if d:   # carry on into the session they were starting
        return go("/offline/day/%d?preview=1" % d["id"])
    request.session["note"] = "Gym kit saved. Your gym workouts are built from it."
    return go("/equipment" if f.get("then") != "home" else "/")


# ---------- equipment ----------
@app.get("/equipment")
def equipment(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    return page(request, "equipment.html", u, kit=kit.state(), built={k: eng.loads(k) for k in ("barbell", "ez", "db2", "db1", "kb")},
                wishlist=variety.wishlist(u), unlocked=request.session.pop("unlocked", None))


@app.post("/equipment")
async def equipment_save(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    try:
        data = json.loads(f.get("kit") or "")
        assert isinstance(data, dict)
    except (ValueError, AssertionError):
        request.session["note"] = "The kit could not be read, so nothing was changed. Reload the page and try again."
        return go("/equipment")
    out = kit.save(data, u["id"])
    if out["gained"] or out["badges"]:
        request.session["unlocked"] = out
    else:
        request.session["note"] = "Kit saved."
    return go("/equipment")


def set_fresh_for(uid, new):
    old = [e["slug"] for e in eng.fresh(uid)]
    eng.set_fresh(uid, old + [s for s in new if s not in old])


@app.post("/plan/use/{slug}")
def plan_use(request: Request, slug: str, back: str = Form("/")):
    """Put an exercise into the next session now, instead of waiting for it to come round."""
    u = me(request)
    ex = u and next((e for e in eng.usable_exercises(u) if e["slug"] == slug), None)
    if ex:
        day, old = eng.use_next(u, ex)
        if day:
            label = eng.label(u["id"], day)
            request.session["note"] = ("%s is already in %s." % (ex["name"], label) if old == "" else
                                        "%s is now in %s, in place of %s." % (ex["name"], label, old) if old else "%s has been added to %s." % (ex["name"], label))
        eng.set_fresh(u["id"], [e["slug"] for e in eng.fresh(u["id"]) if e["slug"] != slug])
    return go(back if back.startswith("/") and not back.startswith("//") else "/")


@app.post("/fresh/dismiss")
def fresh_dismiss(request: Request):
    u = me(request)
    if u:
        eng.set_fresh(u["id"], [])
    return go("/")


@app.post("/cant/{slug}")
def cant_toggle(request: Request, slug: str, back: str = Form("/exercises")):
    """Say you cannot do an exercise (or that you now can). It is taken out of every session and never planned while set."""
    u = me(request)
    ex = u and one("SELECT * FROM exercises WHERE slug=?", (slug,))
    if ex:
        if slug in eng.cant(u["id"]):
            x("DELETE FROM cant WHERE user_id=? AND slug=?", (u["id"], slug))
            eng.build_park(u["id"])
            request.session["note"] = "%s is available to you again." % ex["name"]
        else:
            swapped = variety.set_cant(u, ex)
            request.session["note"] = "%s is out of your sessions%s. You can put it back from the Exercises page whenever you like." % (
                ex["name"], ", replaced by %s" % eng.listing(sorted(set(swapped))) if swapped else "")
    return go(back if back.startswith("/") and not back.startswith("//") else "/exercises")


@app.get("/export.csv")
def export(request: Request):
    """Every set this person has logged, as a spreadsheet file: theirs to keep whatever happens to the app."""
    u = me(request)
    if not u:
        return go("/who")
    import csv, io
    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow(["date", "session", "exercise", "set", "weight_kg", "reps_or_seconds", "reps_left_in_tank"])
    for r in q("""SELECT w.finished, w.day_name, e.name, s.set_no, s.weight, s.reps, s.rir FROM sets s JOIN workouts w ON w.id=s.workout_id
                  JOIN exercises e ON e.id=s.exercise_id WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 ORDER BY w.finished, w.id, s.exercise_id, s.set_no""", (u["id"],)):
        wr.writerow([r["finished"][:10], r["day_name"], r["name"], r["set_no"], r["weight"] or 0, r["reps"], "" if r["rir"] is None else r["rir"]])
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="spotter-%s.csv"' % u["name"].lower().replace(" ", "-").replace('"', "")})


# ---------- body ----------
@app.get("/body")
def body(request: Request, span: str = "all", full: int = 0):
    u = me(request)
    if not u:
        return go("/who")
    rows = q("SELECT * FROM metrics WHERE user_id=? AND date>=? ORDER BY date", (u["id"], eng.since(span)))
    total = one("SELECT COUNT(*) c FROM metrics WHERE user_id=?", (u["id"],))["c"]
    series = [("Weight", "weight", " kg"), ("Body fat", "fat_pct", "%"), ("Muscle mass in kg", "muscle_kg", " kg"), ("Water", "water_pct", "%"), ("Bone mass", "bone_kg", " kg")]
    charts = [(t, eng.svg_line(eng.thin([(r["date"], r[k]) for r in rows], best=None), un)) for t, k, un in series if any(r[k] is not None for r in rows)]
    share = [(r["date"], round(100 * r["muscle_kg"] / r["weight"], 1)) for r in rows if r["muscle_kg"] and r["weight"]]
    if share:
        charts.insert(2, ("Muscle mass", eng.svg_line(eng.thin(share, best=None), "%")))
    table = q("SELECT * FROM metrics WHERE user_id=? ORDER BY date DESC" + ("" if full else " LIMIT 30"), (u["id"],))
    lean = None
    if rows and rows[-1]["weight"] and rows[-1]["fat_pct"]:
        lean = rows[-1]["weight"] * (1 - rows[-1]["fat_pct"] / 100)
    return page(request, "body.html", u, rows=table, charts=charts, today=date.today().isoformat(), lean=lean, span=span, spans=eng.SPANS, total=total, full=full)


@app.post("/body")
async def body_save(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    vals = [num(f.get(k)) for k in ("weight", "fat_pct", "muscle_kg", "water_pct", "bone_kg")]
    if f.get("muscle_unit") == "pct" and vals[2] is not None:   # the scale gives muscle as a share of body weight
        last = one("SELECT weight FROM metrics WHERE user_id=? AND weight IS NOT NULL ORDER BY date DESC", (u["id"],))
        kg = vals[0] or (last["weight"] if last else None)
        if not kg or vals[2] > 100:
            request.session["note"] = "Muscle as a % needs your weight too. Enter the weight from the same reading and save again."
            return go("/body")
        vals[2] = round(kg * vals[2] / 100, 2)   # kept to 2 places so the % reads back as it was typed
    if any(v is not None for v in vals):
        day = f.get("date") or date.today().isoformat()
        x("INSERT OR REPLACE INTO metrics(user_id,date,weight,fat_pct,muscle_kg,water_pct,bone_kg) VALUES(?,?,?,?,?,?,?)", (u["id"], day, *vals))
        eng.weigh_xp(u["id"], day)
        eng.check_badges(me(request))
    return go("/body")


@app.post("/body/delete/{mid}")
def body_delete(request: Request, mid: int):
    u = me(request)
    if u:
        x("DELETE FROM metrics WHERE id=? AND user_id=?", (mid, u["id"]))
    return go("/body")


# ---------- progress ----------
@app.get("/progress")
def progress(request: Request, ex: int = 0, span: str = "all", m: str = ""):
    u = me(request)
    if not u:
        return go("/who")
    done = q("""SELECT DISTINCT e.* FROM exercises e JOIN sets s ON s.exercise_id=e.id JOIN workouts w ON w.id=s.workout_id
                WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 ORDER BY e.name""", (u["id"],))
    bests = []
    for e in done:
        rows = q("""SELECT s.*, w.finished FROM sets s JOIN workouts w ON w.id=s.workout_id
                    WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0""", (u["id"], e["id"]))
        top = max(rows, key=lambda s: eng.e1rm(e, s))
        bests.append(dict(ex=e, top=top, unit=eng.unit(e), weighted=e["load"] in eng.KIND))
    chart, sel = None, None
    if ex:
        sel = one("SELECT * FROM exercises WHERE id=?", (ex,))
        pts = {}
        for s in q("""SELECT s.*, w.finished FROM sets s JOIN workouts w ON w.id=s.workout_id
                      WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0 AND w.finished>=? ORDER BY w.finished""", (u["id"], ex, eng.since(span))):
            d = s["finished"][:10]   # the full date: sessions a year apart must not land on the same point
            pts[d] = max(pts.get(d, 0), eng.e1rm(sel, s))
        chart = eng.svg_line(eng.thin(list(pts.items())), " kg" if sel["load"] in eng.KIND else "")
    lifts = offline.lift_series(u["id"], 4, eng.since(span)) if not ex else []
    total = one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND finished IS NOT NULL", (u["id"],))["c"]
    return page(request, "progress.html", u, bests=bests, chart=chart, sel=sel, span=span, spans=eng.SPANS, total=total,
                lifts=[(l, eng.svg_line(l["points"], l["unit"])) for l in lifts], cal=calendar_month(u["id"], m))


def calendar_month(uid, m=""):
    """One month of history as a calendar: which days had a session. Defaults to the month of the latest session."""
    import calendar
    last = one("SELECT MAX(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL", (uid,))["f"]
    first = one("SELECT MIN(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL", (uid,))["f"]
    try:
        y, mo = int(m[:4]), int(m[5:7])
        date(y, mo, 1)
    except (ValueError, TypeError):
        y, mo = (int(last[:4]), int(last[5:7])) if last else (date.today().year, date.today().month)
    key = "%04d-%02d" % (y, mo)
    rows = q("SELECT id, finished, day_name, bonus, xp, place FROM workouts WHERE user_id=? AND finished LIKE ? ORDER BY finished, id", (uid, key + "%"))
    by = {}
    for r in rows:
        by.setdefault(int(r["finished"][8:10]), []).append(r)
    today = date.today()
    weeks = [[dict(n=d, sessions=by.get(d, []), today=(y, mo, d) == (today.year, today.month, today.day)) if d else None for d in wk]
             for wk in calendar.Calendar(firstweekday=0).monthdayscalendar(y, mo)]
    prev = "%04d-%02d" % ((y, mo - 1) if mo > 1 else (y - 1, 12))
    nxt = "%04d-%02d" % ((y, mo + 1) if mo < 12 else (y + 1, 1))
    return dict(title="%s %d" % (calendar.month_name[mo], y), key=key, weeks=weeks, rows=rows,
                prev=prev if first and prev >= first[:7] else None, next=nxt if nxt <= "%04d-%02d" % (today.year, today.month) else None)


# ---------- profile ----------
@app.get("/profile")
def profile(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    lads = [ladders.info(u["id"], e) for e in eng.usable_exercises(u) if e["slug"] in ladders.L]
    return page(request, "profile.html", u, levels=eng.levels(u), saved=request.query_params.get("saved"), lads=lads, activity=fuel.ACTIVITY)


@app.post("/profile")
async def profile_save(request: Request):
    u = me(request)
    if not u:
        return go("/who")
    f = await request.form()
    stage = max(1, min(3, int(num(f.get("stage")) or u["stage"])))
    litres = num(f.get("water_l"))
    x("UPDATE users SET activity=? WHERE id=?", (f.get("activity") if f.get("activity") in fuel.ACTIVITY else None, u["id"]))
    x("UPDATE users SET legs=NULL, areas=?, places=? WHERE id=?", (area_levels(f)[0], place_list(f), u["id"]))
    x("UPDATE users SET name=?, sex=?, birth_year=?, height_cm=?, goal=?, focus=?, spine_care=?, stage=?, water_goal_ml=? WHERE id=?",
      (str(f.get("name") or u["name"]).strip(), f.get("sex", "m"), num(f.get("birth_year")), num(f.get("height_cm")), f.get("goal", "recomp"),
       area_levels(f)[1], 1 if f.get("spine_care") else 0, stage, int(litres * 1000) if litres and 0.5 <= litres <= 6 else None, u["id"]))
    for slug in ladders.L:
        if num(f.get("lvl_" + slug)) is not None:
            ladders.set_level(u["id"], slug, int(num(f.get("lvl_" + slug))))
    n = me(request)
    if (n["stage"], eng.levels(n), n["spine_care"]) != (u["stage"], eng.levels(u), u["spine_care"]):   # only these change what the plan should contain
        eng.build_plan(u["id"])
        days = [d for d in eng.plan(u["id"]) if not d["day"]["bonus"]]
        request.session["note"] = "Your plan was rebuilt. " + " ".join("%s: %s." % (d["day"]["name"], ", ".join(i["name"] for i in d["items"])) for d in days)
    else:
        request.session["note"] = "Saved. Nothing that affects your plan changed, so your workouts are the same as before."
    if "gym" in eng.my_places(n) and not eng.gym_set():
        request.session["note"] += " Your first gym session will ask what your gym has, or you can set it now on the Kit page."
    return go("/profile?saved=1")
