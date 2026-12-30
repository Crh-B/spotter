"""The exercise catalogue: every exercise the app knows, browsable by body area or by piece of kit."""
from . import engine as eng, ladders
from .db import q

AREAS = [("chest", "Chest", ("chest",)), ("back", "Back", ("lats", "upper back", "lower back")), ("shoulders", "Shoulders", ("shoulders",)),
         ("arms", "Arms", ("biceps", "triceps", "forearms", "grip")), ("legs", "Legs", ("quads", "hamstrings", "glutes", "calves", "hip flexors")),
         ("core", "Core", ("abs", "core", "obliques"))]
AREA_NAME = {k: n for k, n, _ in AREAS}
LOADS = dict(barbell="Straight bar", ez="EZ curl bar", db2="Pair of dumbbells", db1="One dumbbell", body="Bodyweight", time="Bodyweight", kb="Kettlebell", band="Resistance band", pkb="Park kettlebell (6 or 9 kg)", psq="Park squat machine")
GEAR = dict(park_kb="the park kettlebell station", park_squat="the park squat machine", park_knee="the park knee-raise station", park_situp="the park sit-up bench",
            park_runner="the park Free Runner", park_armbike="the park arm bike", park_spinner="the park tai chi spinner", park_balance="the park balance board", rack="rack", bench="bench", pullup_bar="pull-up bar", dip_bars="dip bars", bands="resistance bands", safeties="safety bars")
BAR_LOADS = dict(barbell=("barbell",), ez=("ez",), dumbbell=("db1", "db2"), kettlebell=("kb",))


def areas(ex):
    """(main area, [other areas it also works]) from the exercise's muscle list."""
    out = []
    for i, w in enumerate(x.strip().lower() for x in ex["muscles"].split(",")):
        if i and w in eng.HELPERS:
            continue
        for key, _, names in AREAS:
            if key not in out and any(n in w for n in names):
                out.append(key)
    return (out[0] if out else "core"), out[1:]


def kits():
    """The things you can browse by: each bar you own by name, then the rest of the kit."""
    out = [dict(key="bar%d" % b["id"], name=b["name"], loads=BAR_LOADS.get(b["kind"], ()), need=None, own=True) for b in q("SELECT * FROM bars ORDER BY id")]
    gear = eng.have_gear()
    kinds = eng.bar_kinds()
    out += [dict(key="bench", name="Bench", loads=(), need="bench", own="bench" in gear), dict(key="rack", name="Rack", loads=(), need="rack", own="rack" in gear),
            dict(key="pullup_bar", name="Pull-up bar", loads=(), need="pullup_bar", own="pullup_bar" in gear), dict(key="dip_bars", name="Dip bars", loads=(), need="dip_bars", own="dip_bars" in gear),
            dict(key="bands", name="Resistance bands", loads=("band",), need="bands", own="bands" in gear),
            dict(key="park", name="Everything at the park", loads=("pkb", "psq"), need="park", own=True),
            dict(key="none", name="No kit at all", loads=("body", "time"), need="", own=True)]
    if "kettlebell" not in kinds:   # owned kettlebells are already listed by name above
        out.insert(-2, dict(key="kb", name="Kettlebell", loads=("kb",), need=None, own=False))
    return out


def uses(ex, kit):
    needs = [n for n in ex["needs"].split(",") if n]
    if kit["key"] == "park":   # one chip for the whole park
        return ex["load"] in kit["loads"] or any(n.startswith("park_") or n in ("pullup_bar", "dip_bars") for n in needs)
    if kit["key"] == "none":
        return ex["load"] in kit["loads"] and not needs
    return ex["load"] in kit["loads"] or (kit["need"] and kit["need"] in needs)


def entries(u):
    gear, kinds, no, lv = eng.have_gear(), eng.bar_kinds(), eng.cant(u["id"]), eng.levels(u)
    bars = {}
    for b in q("SELECT * FROM bars ORDER BY id"):
        for load in BAR_LOADS.get(b["kind"], ()):
            bars.setdefault(load, []).append(b["name"])
    planned = {}
    for r in q("SELECT i.exercise_id, d.name FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE d.user_id=? ORDER BY d.idx", (u["id"],)):
        planned.setdefault(r["exercise_id"], []).append(r["name"])
    out = []
    for ex in q("SELECT * FROM exercises ORDER BY name"):
        main, also = areas(ex)
        needs = [n for n in ex["needs"].split(",") if n]
        missing = [GEAR.get(n, n) for n in needs if n not in gear]
        if ex["load"] in eng.KIND and eng.KIND[ex["load"]] not in kinds:
            missing.insert(0, LOADS[ex["load"]].lower())
        kit = " or ".join(dict.fromkeys(bars[ex["load"]])) if bars.get(ex["load"]) else LOADS[ex["load"]]
        if ex["load"] == "db2" and bars.get("db2"):
            kit = "Both dumbbells"
        lad = ladders.L.get(ex["slug"])
        out.append(dict(ex=ex, name=ladders.name(u["id"], ex), main=main, also=also, kit=kit + ("".join(", " + GEAR.get(n, n) for n in needs)),
                        missing=missing, spine=bool(u["spine_care"] and ex["spine"]), cant=ex["slug"] in no, off=lv.get(eng.area_of(ex)) == "none", planned=planned.get(ex["id"], []), last=eng.last_date(u["id"], ex["id"]),
                        versions=[n for n, _, _ in lad[1]] if lad else [], unit="s" if ex["load"] == "time" else "reps",
                        load="kb" if ex["load"] == "kb" else "band" if ex["load"] == "band" else ex["load"]))
    return out


def view(u, part=None, kit=None):
    """Sections to show: [(heading, [entries])]. By area: main movers first, then the ones that also work it. By kit: grouped by area."""
    all_e, ks = entries(u), kits()
    if part in AREA_NAME:
        main = [e for e in all_e if e["main"] == part]
        also = [e for e in all_e if part in e["also"]]
        return AREA_NAME[part] + " exercises", [(AREA_NAME[part], main)] + ([("Also works your " + AREA_NAME[part].lower(), also)] if also else [])
    k = next((k for k in ks if k["key"] == kit), None)
    if k:
        mine = [e for e in all_e if uses(e["ex"], k)]
        return "With " + ("no kit at all" if k["key"] == "none" else "the " + k["name"][0].lower() + k["name"][1:] if not k["key"].startswith("bar") else "the " + k["name"]), \
            [(n, [e for e in mine if e["main"] == a]) for a, n, _ in AREAS if any(e["main"] == a for e in mine)]
    if part == "all":
        return "Every exercise", [(n, [e for e in all_e if e["main"] == a]) for a, n, _ in AREAS]
    return None, []
