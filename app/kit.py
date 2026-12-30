"""The house's kit as one object: read for the setup and Kit screens, saved back from them.
Kit is shared by everyone in the house. Bars, dumbbells and kettlebells live in the bars table, plates in plates, everything else is a tick in gear."""
import re

from . import engine as eng, variety
from .db import q, one, x

HOME = ("rack", "safeties", "bench", "bands", "roller", "pullup_home", "dips_home", "bicycle")
from .seed import GYM as _GYM
GYM = tuple(k for k, _ in _GYM)
PARK = ("pullup_park", "dips_park", "park_kb", "park_squat", "park_knee", "park_situp", "park_runner", "park_armbike", "park_spinner", "park_balance")
KINDS = ("barbell", "ez", "dumbbell", "fixed_db", "kettlebell")


def num(v, lo=None, hi=None):
    try:
        n = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return n if (lo is None or n >= lo) and (hi is None or n <= hi) else None


def kv(k):
    r = one("SELECT v FROM kv WHERE k=?", (k,))
    return r["v"] if r else ""


def state():
    gear = {g["key"]: bool(g["have"]) for g in q("SELECT * FROM gear")}
    bars = []
    for b in q("SELECT * FROM bars ORDER BY id"):
        m = re.search(r"(\d+)\s*cm", b["name"] or "")
        bars.append(dict(kind=b["kind"], length=int(m.group(1)) if m else None, weight=b["weight"], count=b["count"] or 1, max_plate=b["max_plate"]))
    notch = eng.bench_notches()
    return dict(bars=bars, plates=[dict(weight=p["weight"], count=p["count"]) for p in q("SELECT * FROM plates ORDER BY weight DESC")],
                gear={k: gear.get(k, False) for k in HOME + PARK + GYM},
                bench=dict(adjust=kv("bench_adjust") != "0", positions=num(kv("bench_pos")), min=num(kv("bench_min")), max=num(kv("bench_max")),
                           n30=notch.get(30), n45=notch.get(45), n90=notch.get(90)),
                space=dict(w=num(kv("space_w")), l=num(kv("space_l")), open=kv("space_open") == "1"), short_bar=kv("short_bar_off") != "1")


def bar_name(kind, length, weight):
    if kind == "barbell":
        return "%dcm straight bar" % length if length else "Straight bar"
    if kind == "ez":
        return "%dcm EZ curl bar" % length if length else "EZ curl bar"
    return {"dumbbell": "Dumbbell bar", "fixed_db": "%s kg dumbbell" % eng.fmt(weight), "kettlebell": "Kettlebell"}[kind]


def save(data, actor=None, quiet=False):
    """Replace the house's kit with what the screen sent. Returns what it unlocked for `actor`: dict(gained=[exercise names], badges=[names]).
    quiet=True is first-time setup: nothing is 'new', so no badges and no 'use it next session?' prompts."""
    people = q("SELECT * FROM users")
    before = {p["id"]: variety.usable_slugs(p) for p in people}
    old_gear, old_kinds, old_plates = eng.have_gear(), eng.bar_kinds(), {r["weight"] for r in q("SELECT weight FROM plates")}

    x("DELETE FROM bars")
    for b in (data.get("bars") or [])[:40]:
        kind, w = b.get("kind"), num(b.get("weight"), 0.1, 100)
        if kind not in KINDS or w is None:
            continue
        length = num(b.get("length"), 30, 300)
        count = int(num(b.get("count"), 1, 20) or 1)
        x("INSERT INTO bars(name,kind,weight,count,max_plate) VALUES(?,?,?,?,?)",
          (bar_name(kind, int(length) if length else None, w), kind, w, count, num(b.get("max_plate"), 0.1, 50) if kind == "dumbbell" else None))
    x("DELETE FROM plates")
    for p in (data.get("plates") or [])[:30]:
        w, c = num(p.get("weight"), 0.1, 50), num(p.get("count"), 1, 60)
        if w and c:
            have = one("SELECT count FROM plates WHERE weight=?", (w,))
            x("INSERT OR REPLACE INTO plates(weight,count) VALUES(?,?)", (w, int(c) + (have["count"] if have else 0)))

    g = data.get("gear") or {}
    old_gym = eng.have_gear("gym")
    for k in HOME + PARK + (GYM if any(k in g for k in GYM) else ()):   # a setup screen that does not show the gym leaves it as it is
        x("UPDATE gear SET have=? WHERE key=?", (1 if g.get(k) else 0, k))
    if any(g.get(k) for k in GYM) or data.get("gym_set"):   # someone has said what the gym has
        x("INSERT OR REPLACE INTO kv VALUES('gym_set','1')")
    if not g.get("rack"):
        x("UPDATE gear SET have=0 WHERE key='safeties'")
    for bar, keys in (("pullup_bar", ("pullup_home", "pullup_park")), ("dip_bars", ("dips_home", "dips_park"))):   # exercises only ask "is there one anywhere"
        x("UPDATE gear SET have=? WHERE key=?", (1 if any(g.get(k) for k in keys) else 0, bar))

    b = data.get("bench") or {}
    adjust = bool(b.get("adjust")) and bool(g.get("bench"))
    x("INSERT OR REPLACE INTO kv VALUES('bench_adjust',?)", ("1" if adjust or not g.get("bench") else "0",))
    for k, lo, hi in (("pos", 2, 30), ("min", -30, 60), ("max", 30, 100)):
        v = num(b.get({"pos": "positions"}.get(k, k)), lo, hi) if adjust else None
        x("INSERT OR REPLACE INTO kv VALUES(?,?)", ("bench_" + k, "" if v is None else eng.fmt(v)))
    for angle in (30, 45, 90):
        v = num(b.get("n%d" % angle), 1, 30) if adjust else None
        x("INSERT OR REPLACE INTO kv VALUES(?,?)", ("bench_%d" % angle, str(int(v)) if v else ""))

    sp = data.get("space") or {}
    for k in ("w", "l"):
        v = num(sp.get(k), 0.5, 50)
        x("INSERT OR REPLACE INTO kv VALUES(?,?)", ("space_" + k, str(v) if v else ""))
    x("INSERT OR REPLACE INTO kv VALUES('space_open',?)", ("1" if sp.get("open") else "",))
    x("INSERT OR REPLACE INTO kv VALUES('short_bar_off',?)", ("" if data.get("short_bar", True) else "1",))

    gear, kinds, plates = eng.have_gear(), eng.bar_kinds(), {r["weight"] for r in q("SELECT weight FROM plates")}
    earned = [] if quiet else [k for k, cond in [("kit_kettlebell", "kettlebell" in kinds - old_kinds), ("kit_bands", "bands" in gear - old_gear),
                                                 ("kit_safeties", "safeties" in gear - old_gear), ("kit_plates", bool(old_plates) and bool(plates - old_plates))] if cond]
    names = []
    for p in people:
        for k in earned:
            if eng.award(p["id"], k):
                x("UPDATE users SET xp=xp+50 WHERE id=?", (p["id"],))
                if actor and p["id"] == actor:
                    names.append(eng.BADGES[k][0])
        # keep each plan as it is unless something in it can no longer be done, or what is available for pull-ups and dips changed
        after = variety.usable_slugs(p)
        used = {r["slug"] for r in q("SELECT e.slug FROM plan_items i JOIN plan_days d ON d.id=i.day_id JOIN exercises e ON e.id=i.exercise_id WHERE d.user_id=? AND d.place='home'", (p["id"],))}
        if quiet or not used or used - set(after) or (gear ^ old_gear) & {"pullup_bar", "dip_bars", "pullup_home", "dips_home"}:
            eng.build_plan(p["id"])
        else:
            if any(k.startswith("park_") or k in ("pullup_park", "dips_park") for k in gear ^ old_gear):
                eng.build_place(p["id"], "park")
            if eng.have_gear("gym") != old_gym or "bicycle" in gear ^ old_gear:
                eng.build_place(p["id"], "gym")
        new = [sl for sl in after if sl not in before[p["id"]] and not sl.startswith(("pk_", "psq_", "park_"))]
        if new and not quiet:   # each person is asked on their own Home page whether to use it straight away
            old = [e["slug"] for e in eng.fresh(p["id"])]
            eng.set_fresh(p["id"], old + [s for s in new if s not in old])
    gained = []
    if actor:
        u = one("SELECT * FROM users WHERE id=?", (actor,))
        gained = [n for sl, n in variety.usable_slugs(u).items() if sl not in before.get(actor, {})] if u else []
    return dict(gained=gained, badges=names)
