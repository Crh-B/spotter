"""Suggestions: which muscles the current plan works least, what would fill the gaps (with the kit in the house, or with new kit),
and how all of it fits the room the kit lives in."""
import re

from . import engine as eng, ladders
from .db import q, one

# Finer than the catalogue's areas. Order matters: "rear shoulders" must be tested before "shoulders".
MUSCLES = [("chest", "Chest", ("chest",)), ("back", "Upper back and lats", ("lats", "upper back")), ("lower_back", "Lower back", ("lower back",)),
           ("rear_delts", "Rear shoulders", ("rear shoulders",)), ("shoulders", "Shoulders", ("shoulders",)),
           ("biceps", "Biceps", ("biceps",)), ("triceps", "Triceps", ("triceps",)), ("forearms", "Forearms and grip", ("forearms", "grip")),
           ("quads", "Quads (front of thigh)", ("quads",)), ("hamstrings", "Hamstrings (back of thigh)", ("hamstrings",)), ("glutes", "Glutes", ("glutes",)),
           ("calves", "Calves", ("calves",)), ("abs", "Abs and core", ("abs", "core", "obliques"))]
NAME = {k: n for k, n, _ in MUSCLES}
AREA_OF = {"chest": "chest", "back": "back", "lower_back": "back", "rear_delts": "shoulders", "shoulders": "shoulders", "biceps": "arms", "triceps": "arms",
           "forearms": "arms", "quads": "legs", "hamstrings": "legs", "glutes": "legs", "calves": "legs", "abs": "core"}   # which focus area each muscle belongs to
LIGHT, GOOD = 3, 6   # weekly sets: under 3 is light, 6 or more is solidly covered

# Kit that could be added: what it is, the floor it takes (square metres in use, 0 = none to speak of), and what to know.
KIT = {
    "kettlebell": ("A kettlebell", 0, "Sits in a corner about 25 cm square. Swings need about 2 m of clear space in front of you."),
    "bands": ("Resistance bands", 0, "No floor space. Loop them round the rack for pulldowns, face pulls and pushdowns."),
    "pullup_bar": ("A pull-up bar", 0, "No floor space, but a doorway bar needs a solid frame. A bar that bolts across the top of the rack avoids the door."),
    "dip_bars": ("Dip bars", 0.8, "A free-standing dip station takes about 1 m by 0.8 m of floor and has to stay out."),
    "bench": ("An adjustable bench", 1.0, "About 1.3 m by 0.5 m, and it has to stay out."),
    "rack": ("A rack", 1.5, "About 1.2 m by 1.2 m plus room for the bar either side."),
}
# Moves that want more room than a mat's worth.
ROOMY = {"kb_swing": "about 2 m clear in front of you", "kb_carry": "a clear run to walk (march on the spot if not)", "mountain_climber": "a 2 m strip of floor",
         "reverse_lunge": "a long step back, about 1.5 m", "w_starjump": "arms out wide, about 1.8 m across"}


# What a muscle gets without being trained directly: said under a gap so "not trained" is not read as "neglected".
INDIRECT = {"forearms": "They still work every time you grip a bar or dumbbell: rows, Romanian deadlifts and curls all load them.",
            "calves": "They get a little from squats, lunges and deadlifts, but nothing takes them through their full range.",
            "rear_delts": "Rows work them indirectly, as they pull the arm back.",
            "lower_back": "It works hard holding you steady in squats, rows and Romanian deadlifts, without moving much itself.",
            "hamstrings": "Squats and glute bridges use them a little.", "glutes": "Squats, lunges and deadlifts all use them.",
            "biceps": "Every row and pull-up bends the elbow, so they get indirect work.", "triceps": "Every press straightens the elbow, so they get indirect work.",
            "abs": "They brace in every standing lift.", "quads": "", "chest": "", "back": "", "shoulders": "Pressing works the front of them."}


def muscles(ex):
    """[(muscle key, share)]: the first-listed muscle gets full credit for a set, the others half."""
    out = []
    for i, w in enumerate(x.strip().lower() for x in ex["muscles"].split(",")):
        for key, _, names in MUSCLES:
            if any(n in w for n in names):
                if key not in [k for k, _ in out]:
                    out.append((key, 1.0 if not out else 0.5))
                break
    return out


def space():
    kv = {r["k"]: r["v"] for r in q("SELECT k, v FROM kv WHERE k LIKE 'space_%'")}
    def f(k):
        try:
            return float(kv.get(k) or 0) or None
        except ValueError:
            return None
    return dict(w=f("space_w"), l=f("space_l"), open=kv.get("space_open") == "1")


def bar_cm(name):
    m = re.search(r"(\d{2,3})\s*cm", name or "")
    return int(m.group(1)) if m else None


def report(u):
    plan = eng.plan(u["id"])
    main_days = [d for d in plan if not d["day"]["bonus"]]
    in_plan = {i["id"] for d in plan for i in d["items"]}
    week = {k: 0.0 for k, _, _ in MUSCLES}
    by = {k: [] for k in week}
    for d in main_days:
        for it in d["items"]:
            for key, share in muscles(it):
                week[key] += it["sets"] * share
                if it["name"] not in by[key]:
                    by[key].append(it["name"])
    top = max(week.values()) or 1
    cover = [dict(key=k, name=n, sets=round(week[k], 1), pct=round(100 * week[k] / top), by=by[k],
                  level="none" if week[k] == 0 else "light" if week[k] < LIGHT else "ok" if week[k] < GOOD else "good") for k, n, _ in MUSCLES]
    off = {k for k, part in AREA_OF.items() if eng.levels(u)[part] == "none"}   # areas switched off are not gaps, and are shown as off
    for c in cover:
        if c["key"] in off:
            c["level"] = "off"
    gaps = sorted([c for c in cover if c["level"] in ("none", "light")], key=lambda c: c["sets"])

    gear, kinds = eng.have_gear(), eng.bar_kinds()
    per_day = round(sum(len(d["items"]) for d in main_days) / max(1, len(main_days)))
    from . import variety
    st, left, lv = eng.STAGES[u["stage"]], variety.block(u)["left"], eng.levels(u)
    high = [a for a in eng.AREA_KEYS if lv[a] == "high"]
    focus = eng.listing(high)
    sp = space()
    area = sp["w"] * sp["l"] if sp["w"] and sp["l"] else None
    small = bool(area and area < 10)
    exs = q("SELECT * FROM exercises ORDER BY name")
    now, later, park, cannot, no = {}, {}, {}, {}, eng.cant(u["id"])
    for ex in exs:
        m = muscles(ex)
        if not m or ex["id"] in in_plan or (u["spine_care"] and ex["spine"]):
            continue
        key = m[0][0]
        if ex["slug"] in no:
            cannot.setdefault(key, []).append(ex)
        elif eng.usable(ex, u, gear, kinds):
            (park if eng.at_park(ex, gear) else now).setdefault(key, []).append(ex)
        else:
            need = [n for n in ex["needs"].split(",") if n and n not in gear]
            if ex["load"] in eng.KIND and eng.KIND[ex["load"]] not in kinds:
                need.insert(0, eng.KIND[ex["load"]])
            if len(need) == 1 and need[0] in KIT:   # one purchase away
                later.setdefault(key, {}).setdefault(need[0], []).append(ex)
    for g in gaps:
        g["now"] = [dict(name=ladders.name(u["id"], e), id=e["id"], slug=e["slug"], roomy=ROOMY.get(e["slug"])) for e in now.get(g["key"], [])[:6]]
        g["park"] = [e["name"] for e in park.get(g["key"], [])]
        g["cannot"] = [e["name"] for e in cannot.get(g["key"], [])]
        g["indirect"] = INDIRECT.get(g["key"], "")
        # three short answers: why it is not in the plan, when it would be, and how to get it in now
        part = AREA_OF[g["key"]]
        level = lv[part]
        chosen = level == "high"
        slots, nf = st["acc"] * st["days"], len(high)
        nxt = eng.STAGES.get(u["stage"] + 1)
        if chosen:
            g["why"] = "%s is on high focus, but %d high-focus area%s share %d extra slot%s a week, and %s." % (
                part.capitalize(), nf, "" if nf == 1 else "s", slots, "" if slots == 1 else "s",
                "none went to this part of it" if g["level"] == "none" else "this part only got a little")
            g["when"] = "It can rotate in when your next block starts%s." % (", after %d more session%s" % (left, "" if left == 1 else "s") if left else "")
            if nxt:
                g["when"] += " Moving up to the %s stage also adds a workout a week, so more extras fit." % nxt["name"]
        elif level == "low":
            g["why"] = "You set %s to low focus, so it gets its big lift in every other workout and no extras." % part
            g["when"] = "When you raise %s to regular or high in your profile." % part
        else:
            g["why"] = "%s is on regular focus: it gets its big lift%s, but extras only go to high-focus areas%s." % (
                part.capitalize(), "" if part != "arms" else " indirectly, through presses and rows", " (%s)" % focus if focus else "")
            g["when"] = "Never on its own. It comes in if you set %s to high, or add an exercise yourself." % part
        g["how"] = ("Press Add to plan on one of these." if g.get("now") else "") + (
            "" if chosen else " Or set %s to high in your profile%s." % (part.capitalize(), ", and lower one you care less about" if nf >= slots else ""))
        if not g["now"]:
            g["blocked"] = ("Nothing more can be done for this at home with the kit you have." + (" See the kit suggestions below." if later.get(g["key"]) else "")) if not g["cannot"] \
                else "The remaining exercises for this are ones you said you can't do."
        g["later"] = [(KIT[k][0], [e["name"] for e in es]) for k, es in later.get(g["key"], {}).items()]

    kit = []
    for k, (name, floor, note) in KIT.items():
        if k in gear or k in kinds:
            continue
        adds = [e for es in later.values() for kk, lst in es.items() if kk == k for e in lst]
        helps = [NAME[g["key"]] for g in gaps if k in later.get(g["key"], {})]
        if not adds:
            continue
        fits = not (small and floor >= 0.8)
        kit.append(dict(key=k, name=name, note=note, adds=[e["name"] for e in adds], helps=helps, fits=fits, score=(len(helps), len(adds))))
    kit.sort(key=lambda x: (not x["fits"], -x["score"][0], -x["score"][1]))
    extras = []
    plates = {p["weight"] for p in q("SELECT weight FROM plates")}
    if plates and 10 not in plates:
        extras.append(("A pair of 10 kg plates", "No floor space. No new exercises, but more barbell weights to choose from and smaller jumps between them."))
    if "rack" in gear and "safeties" not in gear:
        extras.append(("Rack safety bars, set up and tested", "No floor space. Lets bench and squat sets be pushed closer to your limit when training alone."))

    room = []
    if sp["w"] and sp["l"]:
        bars = sorted([(bar_cm(b["name"]), b["name"]) for b in q("SELECT name FROM bars WHERE kind='barbell'") if bar_cm(b["name"])], reverse=True)
        for cm, name in bars:
            side = round((sp["w"] * 100 - cm) / 2)
            if side < 45:
                room.append("Across the %s m width, the %s leaves about %d cm each side: enough to lift, tight for sliding plates on and off. Along the %s m length it has plenty."
                            % (eng.fmt(sp["w"]), name, max(side, 0), eng.fmt(sp["l"])))
            else:
                room.append("The %s has about %d cm each side across the width, which is comfortable." % (name, side))
        if eng.floor_bar():
            room.append("Lifts done away from the rack already use the %s, the easier one to handle in a narrow room." % eng.floor_bar()["name"])
        roomy = [(i["name"], ROOMY[i["slug"]]) for d in plan for i in d["items"] if i["slug"] in ROOMY]
        if small and roomy:
            room.append("In your plan, these want the most room: " + "; ".join("%s (%s)" % r for r in dict(roomy).items()) + "."
                        + (" Good ones to take to your open space." if sp["open"] else ""))
        if sp["open"]:
            free = sum(1 for e in exs if eng.usable(e, u, gear, kinds) and e["load"] in ("body", "time") and not [n for n in e["needs"].split(",") if n])
            room.append("%d exercises need no kit at all, so they, the warm-up and the cool-down can move to your open space whenever the room feels cramped. Dumbbell and kettlebell work is easy to carry through too." % free)
    return dict(cover=cover, gaps=gaps, kit=kit, extras=extras, room=room, space=sp, area=area, small=small, days=len(main_days),
                sets=sum(i["sets"] for d in main_days for i in d["items"]))
