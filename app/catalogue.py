"""The exercise catalogue: every exercise the app knows, browsable by body area or by piece of kit."""
from . import engine as eng, ladders
from .db import q

AREAS = [("chest", "Chest", ("chest",)), ("back", "Back", ("lats", "upper back", "lower back")), ("shoulders", "Shoulders", ("shoulders",)),
         ("arms", "Arms", ("biceps", "triceps", "forearms", "grip")), ("legs", "Legs", ("quads", "hamstrings", "glutes", "calves", "hip flexors")),
         ("core", "Core", ("abs", "core", "obliques")), ("cardio", "Cardio", ("cardio",))]
AREA_NAME = {k: n for k, n, _ in AREAS}
LOADS = dict(barbell="Straight bar", ez="EZ curl bar", db2="Pair of dumbbells", db1="One dumbbell", body="Bodyweight", time="Bodyweight", kb="Kettlebell", band="Resistance band", pkb="Park kettlebell (6 or 9 kg)", psq="Park squat machine", mach="Gym machine", cable="Gym cable column", cardio="No kit")
GEAR = dict(park_kb="the park kettlebell station", park_squat="the park squat machine", park_knee="the park knee-raise station", park_situp="the park sit-up bench",
            park_runner="the park Free Runner", park_armbike="the park arm bike", park_spinner="the park tai chi spinner", park_balance="the park balance board", rack="rack", bench="bench", pullup_bar="pull-up bar", dip_bars="dip bars", bands="resistance bands", safeties="safety bars", bicycle="a bicycle")
GEAR.update({k: "the gym's " + n[0].lower() + n[1:] for k, n in __import__("app.seed", fromlist=["GYM"]).GYM})
BAR_LOADS = dict(barbell=("barbell",), ez=("ez",), dumbbell=("db1", "db2"), kettlebell=("kb",))


def areas(ex):
    """(main area, [other areas it also works]) from the exercise's muscle list."""
    if ex["load"] == "cardio":
        return "cardio", []
    out = []
    for i, w in enumerate(x.strip().lower() for x in ex["muscles"].split(",")):
        if i and w in eng.HELPERS:
            continue
        for key, _, names in AREAS:
            if key not in out and any(n in w for n in names):
                out.append(key)
    return (out[0] if out else "core"), out[1:]


BAR_ICON = dict(barbell="barbell", ez="ez", dumbbell="dumbbell", fixed_db="fixed_db", kettlebell="kettlebell")
GYM_SAME = ("gym_rack", "gym_bench", "gym_barbell", "gym_db", "gym_kb", "gym_pullup", "gym_dips")   # gym kit that is the same thing as a home tile


def kits():
    """The things you can browse by: each bar you own by name, then the rest of the home and park kit, then the gym's machines.
    Each has `icon`, the key of its picture on the Kit page."""
    out = [dict(key="bar%d" % b["id"], name=b["name"], loads=BAR_LOADS.get(b["kind"], ()), need=None, own=True, icon=BAR_ICON.get(b["kind"], "barbell")) for b in q("SELECT * FROM bars ORDER BY id")]
    gear = eng.have_gear()
    kinds = eng.bar_kinds()
    out += [dict(key="bench", name="Bench", loads=(), need="bench", own="bench" in gear, icon="bench"), dict(key="rack", name="Rack", loads=(), need="rack", own="rack" in gear, icon="rack"),
            dict(key="pullup_bar", name="Pull-up bar", loads=(), need="pullup_bar", own="pullup_bar" in gear, icon="pullup_home"), dict(key="dip_bars", name="Dip bars", loads=(), need="dip_bars", own="dip_bars" in gear, icon="dips_home"),
            dict(key="bands", name="Resistance bands", loads=("band",), need="bands", own="bands" in gear, icon="bands"),
            dict(key="bicycle", name="Bicycle", loads=(), need="bicycle", own="bicycle" in gear, icon="bicycle"),
            dict(key="park", name="Everything at the park", loads=("pkb", "psq"), need="park", own=True, icon="pullup_park"),
            dict(key="none", name="No kit at all", loads=("body", "time", "cardio"), need="", own=True, icon="body")]
    if "kettlebell" not in kinds:   # owned kettlebells are already listed by name above
        out.insert(-2, dict(key="kb", name="Kettlebell", loads=("kb",), need=None, own=False, icon="kettlebell"))
    from .seed import GYM
    gym = eng.have_gear("gym")
    out += [dict(key=k, name=n, loads=(), need=k, own=k in gym, icon=k, gym=True) for k, n in GYM if k not in GYM_SAME]
    return out


def uses(ex, kit):
    needs = [n for n in ex["needs"].split(",") if n]
    if kit["key"] == "park":   # one chip for the whole park
        return ex["load"] in kit["loads"] or any(n.startswith("park_") or n in ("pullup_bar", "dip_bars") for n in needs)
    if kit["key"] == "none":
        return ex["load"] in kit["loads"] and not needs
    return ex["load"] in kit["loads"] or (kit["need"] and kit["need"] in needs)


def possible(ex):
    """The places an exercise belongs to, whatever anyone owns: home, park, gym."""
    needs = {n for n in ex["needs"].split(",") if n}
    park_kit = any(n.startswith("park_") for n in needs) or ex["load"] in ("pkb", "psq")
    gym_kit = any(n.startswith("gym_") for n in needs) or ex["load"] in ("mach", "cable")
    out = []
    if not park_kit and not gym_kit:
        out.append("home")
    if park_kit or (not gym_kit and ex["load"] in ("body", "time", "cardio") and needs <= {"pullup_bar", "dip_bars"}):
        out.append("park")
    if not park_kit and not needs & {"bands", "roller", "bicycle"} and ex["load"] != "band":
        out.append("gym")
    return out


def entries(u):
    gear, kinds, no, lv = eng.have_gear(), eng.bar_kinds(), eng.cant(u["id"]), eng.levels(u)
    gym_gear, gym_kinds, mine = eng.have_gear("gym"), eng.bar_kinds("gym"), eng.my_places(u)
    words = {"home": "at home", "park": "at the park", "gym": "at the gym"}
    bars = {}
    for b in q("SELECT * FROM bars ORDER BY id"):
        for load in BAR_LOADS.get(b["kind"], ()):
            bars.setdefault(load, []).append(b["name"])
    planned = {}
    for r in q("SELECT i.exercise_id, d.name FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE d.user_id=? AND (d.bonus<>0 OR d.place IN (%s)) ORDER BY d.idx" % ",".join("'%s'" % p for p in mine), (u["id"],)):
        if r["name"] not in planned.setdefault(r["exercise_id"], []):
            planned[r["exercise_id"]].append(r["name"])
    out = []
    for ex in q("SELECT * FROM exercises ORDER BY name"):
        main, also = areas(ex)
        needs = [n for n in ex["needs"].split(",") if n]
        where = possible(ex)
        gym_only = where == ["gym"]
        # what is in the way, counted against the place it belongs to: the gym's kit for a gym exercise, the house's and park's for the rest
        g, k = (gym_gear, gym_kinds) if gym_only else (gear, kinds)
        missing = [GEAR.get(n, n) for n in needs if n not in g]
        if ex["load"] in eng.KIND and eng.KIND[ex["load"]] not in k:
            missing.insert(0, LOADS[ex["load"]].lower())
        can = [p for p in where if p in mine and eng.usable(dict(ex), dict(u, id=0, areas="cardio:regular", focus="", legs="", spine_care=0), gym_gear if p == "gym" else gear, gym_kinds if p == "gym" else kinds, p)]
        kit = " or ".join(dict.fromkeys(bars[ex["load"]])) if bars.get(ex["load"]) and not gym_only else LOADS[ex["load"]]
        if ex["load"] == "db2" and bars.get("db2") and not gym_only:
            kit = "Both dumbbells"
        lad = ladders.L.get(ex["slug"])
        out.append(dict(ex=ex, name=ladders.name(u["id"], ex), main=main, also=also, kit=kit + ("".join(", " + GEAR.get(n, n) for n in needs)),
                        missing=[] if can else missing, gym=gym_only, where=where, can=can, can_text=eng.listing([words[p] for p in can]),
                        no_access=gym_only and "gym" not in mine, home="home" in can or "park" in can,
                        spine=bool(u["spine_care"] and ex["spine"]), cant=ex["slug"] in no, off=lv.get(eng.area_of(ex)) == "none", planned=planned.get(ex["id"], []), last=eng.last_date(u["id"], ex["id"]),
                        versions=[n for n, _, _ in lad[1]] if lad else [], unit="s" if ex["load"] == "time" else "min" if ex["load"] == "cardio" else "reps",
                        load="kb" if ex["load"] == "kb" else "band" if ex["load"] == "band" else ex["load"]))
        e = out[-1]
        e["state"] = "off" if e["off"] else "spine" if e["spine"] else "cant" if e["cant"] else "kit" if not can else "plan" if e["planned"] else "ok"
    return out


def view(u, part=None, kit=None, where=None):
    """Sections to show: [(heading, [entries])]. By area: main movers first, then the ones that also work it. By kit: grouped by area.
    where ('home' | 'park' | 'gym') keeps only what belongs to that place."""
    all_e, ks = entries(u), kits()
    if where:
        all_e = [e for e in all_e if where in e["where"]]
    tail = {"home": " at home", "park": " at the park", "gym": " at the gym"}.get(where, "")
    if part in AREA_NAME:
        main = [e for e in all_e if e["main"] == part]
        also = [e for e in all_e if part in e["also"]]
        return AREA_NAME[part] + " exercises" + tail, [(AREA_NAME[part], main)] + ([("Also works your " + AREA_NAME[part].lower(), also)] if also else [])
    k = next((k for k in ks if k["key"] == kit), None)
    if k:
        mine = [e for e in all_e if uses(e["ex"], k)]
        name = "no kit at all" if k["key"] == "none" else "the " + k["name"][0].lower() + k["name"][1:] if not k["key"].startswith("bar") else "the " + k["name"]
        return "With " + name + tail, [(n, [e for e in mine if e["main"] == a]) for a, n, _ in AREAS if any(e["main"] == a for e in mine)]
    if part == "all":
        return ("Every exercise" + tail) if where else "Every exercise", [(n, [e for e in all_e if e["main"] == a]) for a, n, _ in AREAS if any(e["main"] == a for e in all_e)]
    return None, []
