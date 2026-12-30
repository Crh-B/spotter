import re
import bisect
"""Loads you can actually build, plan generation, progression advice, XP and badges."""
import json, math
from datetime import date, timedelta
from itertools import product
from .db import q, x, one

from .seed import BENCH as _BENCH
INCLINE = {slug: angle for slug, angle in _BENCH.items() if angle in (30, 45)}   # exercises that need the backrest tilted part-way
KIND = {"barbell": "barbell", "ez": "ez", "db2": "dumbbell", "db1": "dumbbell", "kb": "kettlebell", "pkb": "park_kb", "psq": "park_squat", "mach": "machine", "cable": "cable"}
PLACES = {"home": "Home", "park": "Park", "gym": "Gym"}
# What a gym is assumed to have. Stacks and racks differ from gym to gym, so "Other weight" in a session covers anything not listed.
GYM_BAR, GYM_EZ = 20, 10
GYM_PLATES = [25, 20, 15, 10, 5, 2.5, 1.25]
GYM_DB = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12.5, 15, 17.5, 20, 22.5, 25, 27.5, 30, 32.5, 35, 37.5, 40]
GYM_KB = [4, 6, 8, 10, 12, 16, 20, 24, 28, 32]
GYM_AS = {"gym_rack": ("rack", "safeties"), "gym_bench": ("bench", "bench_incline"), "gym_pullup": ("pullup_bar",), "gym_dips": ("dip_bars",)}   # gym kit that does the job of home kit
CARDIO_MIN = {"low": 10, "regular": 15, "high": 20}   # minutes of cardio after a workout, by how much cardio the person asked for
PARK_SQUAT = [5, 10, 15, 20, 25, 30, 35, 40]   # the park squat machine: set on the machine in 5 kg steps
PARK_KB = [6, 9]   # the park's kettlebells, which slide on upright rails
STAGES = {1: dict(days=2, sets=2, acc=2, name="Foundation", need=8),
          2: dict(days=3, sets=3, acc=2, name="Build", need=18),
          3: dict(days=4, sets=3, acc=3, name="Push", need=None)}
CHAIN = {"squat": ["back_squat", "goblet_squat", "bw_squat"], "hinge": ["rdl", "db_rdl", "glute_bridge"],
         "lunge": ["split_squat", "goblet_squat", "bw_squat"], "hpush": ["bench_press", "db_bench", "pushup"],
         "hpush2": ["incline_db_press", "db_bench", "pushup"], "vpush": ["ohp", "db_shoulder_press", "pike_pushup"],
         "hpull": ["bb_row", "db_row", "db_pullover"], "hpull2": ["chest_row", "db_row", "bb_row", "db_pullover"],
         "core_a": ["plank"], "core_b": ["dead_bug"], "core_c": ["side_plank"], "core_d": ["leg_raise"]}
DAYS = [("Workout A", ["squat", "hpush", "hpull"], "core_a"), ("Workout B", ["hinge", "vpush", "hpull2"], "core_b"),
        ("Workout C", ["lunge", "hpush2", "hpull"], "core_c"), ("Workout D", ["hinge", "vpush", "hpull2"], "core_d")]
FOCUS = {"chest": ["incline_db_fly", "db_fly", "incline_db_press", "pushup"],
         "arms": ["ez_curl", "skullcrusher", "incline_db_curl", "oh_tri_ext", "hammer_curl", "db_curl"],
         "shoulders": ["lateral_raise", "incline_y_raise", "rear_delt_raise", "db_shoulder_press"],
         "core": ["leg_raise", "side_plank", "dead_bug", "bird_dog", "plank"],
         # every workout already has a row as one of its big lifts, so the back extras start with what rows leave out: the lower back
         "back": ["superman", "db_pullover", "good_morning", "chest_row", "db_row"], "legs": ["split_squat", "calf_raise", "glute_bridge"]}
LEG_SLOTS = ("squat", "lunge")   # dropped by "light leg work": the hip-hinge lift stays, as it is also the main lower-back and hamstring lift
MAX_LEVEL = 50
LEVEL_STEP = 50   # level 50 needs 61,250 XP: two to three years at two sessions a week, sooner at the later stages
TITLES = [(1, "Rookie"), (5, "Regular"), (10, "Grafter"), (15, "Lifter"), (20, "Machine"), (30, "Iron"), (40, "Titan"), (50, "Legend")]   # the level each title starts at
# One-off badges.
BADGES = {"first": ("First session", "Finished your first workout"),
          "team": ("Team week", "Everyone in the house hit their weekly target"),
          "stage2": ("Build unlocked", "Moved up to the Build stage"), "stage3": ("Push unlocked", "Moved up to the Push stage"),
          "kit_kettlebell": ("Kettlebell club", "Added a kettlebell to your kit"), "kit_bands": ("Banded together", "Added resistance bands to your kit"),
          "kit_safeties": ("Safety first", "Set up the rack's safety bars"), "kit_plates": ("Plate collector", "Added a new plate size"),
          # milestones: earned from what is logged in a finished session
          "pullup1": ("First pull-up", "Logged a full pull-up"), "pullup5": ("Five pull-ups", "5 full pull-ups in one set"),
          "dip1": ("First dip", "Logged a full dip"), "dip5": ("Five dips", "5 full dips in one set"),
          "pushup1": ("First push-up", "Logged a full push-up on the floor"), "pushup20": ("Twenty push-ups", "20 full push-ups in one set"),
          "plank60": ("One-minute plank", "Held a full plank for 60 seconds"), "plank120": ("Two-minute plank", "Held a full plank for 120 seconds"),
          "squat_bw": ("Squat your body weight", "Back squat with your body weight on the bar"),
          "bench_half": ("Bench half your body weight", "Bench press at half your body weight"), "bench_bw": ("Bench your body weight", "Bench press at your body weight"),
          "kb_first": ("Swing time", "Finished a session that used your kettlebell"),
          "full_session": ("Top to tail", "Warm-up, every exercise and cool-down in one session"),
          "partners": ("Training partners", "Two of you trained on the same day"),
          "comeback": ("Back at it", "Trained again after a pause or a gap of three weeks")}
# Achievements that count something come in four tiers. key: (name, what is counted, [bronze, silver, gold, platinum])
TIERS = ["Bronze", "Silver", "Gold", "Platinum"]
ACHIEVEMENTS = {"vol": ("Total lifted", "kg lifted in total", [1000, 10000, 50000, 150000]),
                "sessions": ("Sessions", "workouts done", [5, 25, 75, 150]),
                "prs": ("Personal bests", "personal bests set", [1, 10, 50, 150]),
                "streak": ("Week streak", "weeks in a row on target", [2, 4, 12, 26]),
                                "warm": ("Warm-ups", "warm-ups done", [5, 25, 75, 150]),       # one per session, so the same scale as Sessions
                "cool": ("Cool-downs", "cool-downs done", [5, 25, 75, 150]),
                "tried": ("Exercises tried", "different exercises tried", [0.1, 0.25, 0.5, 1]),   # shares of what your kit allows: see steps_for
                "blocks": ("Training blocks", "training blocks started", [2, 4, 8, 13]),
                "weigh": ("Weigh-ins", "weigh-ins logged", [4, 12, 26, 52]),
                "park": ("Park sessions", "park sessions done", [1, 5, 15, 40]),
                "heavy": ("Heaviest lift", "kg on the bar in one set", [20, 40, 60, 80]),
                "reps": ("Total reps", "reps logged", [500, 5000, 25000, 75000]),
                "climb": ("Moving up", "steps up in weight or difficulty", [3, 15, 50, 150]),
                "level": ("Level", "levels reached", [5, 15, 30, 50])}
for _k, (_n, _what, _steps) in ACHIEVEMENTS.items():
    for _i, _v in enumerate(_steps):
        BADGES["%s:%d" % (_k, _i + 1)] = ("%s: %s" % (_n, TIERS[_i]), "{:,} {}".format(_v, _what) if _v > 1 or _k != "tried" else "%d%% of the exercises your kit allows" % (_v * 100))
# Badge keys from before tiers existed, and the tier each one now counts as (None: no longer a badge of its own).
OLD_BADGES = {"ton1": "vol:1", "ton10": "vol:2", "ton100": "vol:3", "w5": "sessions:1", "w10": None, "w25": "sessions:2", "w50": None, "pr1": "prs:1", "pr10": "prs:2",
              "streak2": "streak:1", "streak4": "streak:2", "streak8": None, "weigh4": "weigh:1", "park": "park:1", "warm10": "warm:1", "cool10": "cool:1",
              "water7": None, "water30": None, "block2": "blocks:1", "block4": "blocks:2", "explorer": "tried:2", "explorer40": "tried:3"}
HABITS = [("sleep", "7+ hours of sleep last night"), ("protein", "Protein with every meal"), ("walk", "A walk of 10+ minutes")]


def water_goal(u, day=None):
    """Daily drinks target in ml: own setting, or 2.0 L (men) / 1.6 L (women), plus 500 ml on a training day."""
    day = day or date.today().isoformat()
    base = u["water_goal_ml"] or (2000 if u["sex"] == "m" else 1600)
    trained = one("SELECT 1 FROM workouts WHERE user_id=? AND started LIKE ?", (u["id"], day + "%"))
    return base + (500 if trained else 0), bool(trained)


def today(u, d=None):
    d = d or date.today().isoformat()
    x("INSERT OR IGNORE INTO daily(user_id,date) VALUES(?,?)", (u["id"], d))
    return one("SELECT * FROM daily WHERE user_id=? AND date=?", (u["id"], d))


def fmt(n):
    return ("%.2f" % n).rstrip("0").rstrip(".")


# ---------- loads ----------
def floor_bar():
    """The shorter, lighter straight bar, if there are two and the house has not switched this off on the Kit page.
    Lifts done away from the rack use it, so the long bar can stay set up in the rack."""
    bars = q("SELECT * FROM bars WHERE kind='barbell' ORDER BY weight")
    off = one("SELECT v FROM kv WHERE k='short_bar_off'")
    return bars[0] if len(bars) > 1 and bars[0]["weight"] < bars[-1]["weight"] and not (off and off["v"] == "1") else None


def _solid(kg, text, pair=False):
    return dict(kg=kg, bar=text, bar_kg=kg, pair=pair, solid=True, plates="", side="no plates", side_kg=0)


def gym_loads(load):
    """Weights at a gym: a 20 kg bar with plates down to 1.25 kg, a rack of dumbbells and a row of kettlebells."""
    kind = KIND[load]
    if kind in ("barbell", "ez"):
        bar, top, out = (GYM_BAR, 200, []) if kind == "barbell" else (GYM_EZ, 60, [])
        kg = bar
        while kg <= top:
            left, side = (kg - bar) / 2, []
            for p in GYM_PLATES:
                while left >= p - 0.001:
                    side.append(p)
                    left -= p
            out.append(dict(kg=kg, bar="%d kg %s" % (bar, "bar" if kind == "barbell" else "EZ bar"), bar_kg=bar, pair=False, plates=",".join(fmt(w) for w in side),
                            side=" + ".join("%d x %s kg" % (side.count(w), fmt(w)) for w in dict.fromkeys(side)) or "no plates", side_kg=sum(side)))
            kg += 2.5
        return out
    if kind == "dumbbell":
        return [_solid(w, "%s kg dumbbell%s" % (fmt(w), "s" if load == "db2" else ""), load == "db2") for w in GYM_DB]
    return [_solid(w, "%s kg kettlebell" % fmt(w)) for w in GYM_KB]


def loads(load, rack=True, place="home"):
    """Every weight you can build for this load type: [{kg, side, bar}] sorted by kg.
    rack=False: the lift is done away from the rack, so a shorter second straight bar is used if there is one.
    place: at the gym the weights are the gym's, not the house's."""
    kind = KIND.get(load)
    if not kind:
        return []
    if kind == "machine":   # a weight stack or plate-loaded machine: 5 kg steps
        return [_solid(w, "machine set to %s kg" % fmt(w)) for w in range(5, 155, 5)]
    if kind == "cable":
        return [_solid(w, "cable set to %s kg" % fmt(w)) for w in [2.5 * i for i in range(1, 25)]]
    if place == "gym" and kind in ("barbell", "ez", "dumbbell", "kettlebell"):
        return gym_loads(load)
    if kind == "park_squat":
        return [dict(kg=w, bar="squat machine set to %s kg" % fmt(w), bar_kg=w, pair=False, solid=True, plates="", side="no plates", side_kg=0) for w in PARK_SQUAT]
    if kind == "park_kb":
        return [dict(kg=w, bar="%s kg park kettlebell" % fmt(w), bar_kg=w, pair=False, solid=True, plates="", side="no plates", side_kg=0) for w in PARK_KB]
    if kind == "kettlebell":   # fixed weights: one option per kettlebell owned
        return [dict(kg=r["weight"], bar="%s kg kettlebell" % fmt(r["weight"]), bar_kg=r["weight"], pair=False, solid=True, plates="", side="no plates", side_kg=0)
                for r in q("SELECT DISTINCT weight FROM bars WHERE kind='kettlebell' ORDER BY weight")]
    fixed = []
    if kind == "dumbbell":   # fixed-weight dumbbells: one option per weight owned (a pair needs two of them)
        fixed = [dict(kg=r["weight"], bar="%s kg dumbbell%s" % (fmt(r["weight"]), "s" if load == "db2" else ""), bar_kg=r["weight"], pair=load == "db2", solid=True, plates="", side="no plates", side_kg=0)
                 for r in q("SELECT weight, SUM(count) n FROM bars WHERE kind='fixed_db' GROUP BY weight ORDER BY weight") if r["n"] >= (2 if load == "db2" else 1)]
    bar = one("SELECT * FROM bars WHERE kind=? ORDER BY weight DESC", (kind,))
    if not bar or (load == "db2" and bar["count"] < 2):
        return fixed
    if kind == "barbell" and not rack:
        bar = floor_bar() or bar
    div = 4 if load == "db2" else 2  # a pair of dumbbells needs 4 of a plate per step
    pl = [(p["weight"], p["count"] // div) for p in q("SELECT * FROM plates ORDER BY weight DESC")
          if p["count"] // div and (not bar["max_plate"] or p["weight"] <= bar["max_plate"])]
    best = {}
    for combo in product(*[range(n + 1) for _, n in pl]):
        kg = round(bar["weight"] + 2 * sum(w * k for (w, _), k in zip(pl, combo)), 2)
        if kg not in best or sum(combo) < best[kg][0]:
            best[kg] = (sum(combo), [(w, k) for (w, _), k in zip(pl, combo) if k])
    out = []
    for kg in sorted(best):
        side = best[kg][1]   # [(plate kg, how many per side)]
        out.append(dict(kg=kg, bar=bar["name"], bar_kg=bar["weight"], pair=load == "db2",
                        plates=",".join(fmt(w) for w, k in side for _ in range(k)),
                        side=" + ".join("%d x %s kg" % (k, fmt(w)) for w, k in side) or "no plates",
                        side_kg=sum(w * k for w, k in side)))
    if fixed:   # a fixed dumbbell is quicker to pick up than building the same weight
        have = {f["kg"] for f in fixed}
        out = sorted([o for o in out if o["kg"] not in have] + fixed, key=lambda o: o["kg"])
    return out


def snap(opts, kg):
    lower = [o["kg"] for o in opts if o["kg"] <= kg + 0.01]
    return lower[-1] if lower else (opts[0]["kg"] if opts else 0)


# ---------- plan ----------
def bar_kinds(place=None):
    """Kinds of weight available: the bars and kettlebells in the house, plus the park's rail kettlebells if that station is ticked.
    place='gym': what the gym has instead."""
    if place == "gym":
        g = {r["key"] for r in q("SELECT key FROM gear WHERE have=1 AND key LIKE 'gym_%'")}
        return {"machine", "cable"} | ({"barbell", "ez"} if "gym_barbell" in g else set()) | ({"dumbbell"} if "gym_db" in g else set()) | ({"kettlebell"} if "gym_kb" in g else set())
    kinds = {b["kind"] for b in q("SELECT kind FROM bars")}
    if "fixed_db" in kinds:
        kinds.add("dumbbell")
    kinds |= {g["key"] for g in q("SELECT key FROM gear WHERE have=1 AND key IN ('park_kb', 'park_squat')")}
    return kinds


def have_gear(place=None):
    """Kit keys the house has. 'bench_incline' is added when the bench's backrest tilts (kv bench_adjust is anything but '0').
    place='gym': the gym's kit instead, with its rack, benches and bars standing in for the home ones."""
    if place == "gym":
        g = {r["key"] for r in q("SELECT key FROM gear WHERE have=1 AND key LIKE 'gym_%'")}
        return g | {k for key in g for k in GYM_AS.get(key, ())}
    gear = {g["key"] for g in q("SELECT key FROM gear WHERE have=1 AND key NOT LIKE 'gym_%'")}
    if "bench" in gear and (one("SELECT v FROM kv WHERE k='bench_adjust'") or {"v": "1"})["v"] != "0":
        gear.add("bench_incline")
    return gear


def usable(ex, u, gear, kinds, place=None):
    """Can this person do this exercise? place narrows it to one place: at home nothing that needs the park, at the park only its own kit
    and moves that need none. With no place, it is 'anywhere the house can reach': home or park, as before gyms were added."""
    if place == "home" and at_park(ex, gear):
        return False
    if place == "park" and not (at_park(ex, gear) or (ex["load"] in ("body", "time", "cardio") and not ex["needs"])):
        return False
    if any(n and n not in gear for n in ex["needs"].split(",")):
        return False
    if ex["load"] in KIND and KIND[ex["load"]] not in kinds:
        return False
    if u["spine_care"] and ex["spine"]:
        return False
    if INCLINE.get(ex["slug"]) and "bench_incline" not in gear:   # lying back at an angle needs a bench whose backrest tilts
        return False
    lv = levels(u)
    if lv.get(area_of(ex)) == "none":   # a body area this person has switched off (cardio is off until asked for)
        return False
    if ex["load"] == "cardio" and lv["legs"] == "none" and "legs" in ex["muscles"].lower():
        return False
    return ex["slug"] not in cant(u["id"])


LEVELS = ("none", "low", "regular", "high")
AREA_KEYS = ("chest", "back", "shoulders", "arms", "legs", "core")
SLOT_AREAS = {"squat": "legs", "hinge": "legs", "lunge": "legs", "hpush": "chest", "hpush2": "chest", "vpush": "shoulders", "hpull": "back", "hpull2": "back"}


def slot_area(slot):
    return SLOT_AREAS.get(slot, "core")


def levels(u):
    """How much of each body area this person wants: none, low, regular or high. Profiles from before this choice existed are read from their old focus areas."""
    out = {a: "regular" for a in AREA_KEYS}
    out["cardio"] = "none"   # cardio is an add-on: off unless the person asks for it
    if u["areas"]:
        for part in u["areas"].split(","):
            a, _, l = part.partition(":")
            if a in out and l in LEVELS:
                out[a] = l
    else:
        for a in (u["focus"] or "").split(","):
            if a in out:
                out[a] = "high"
        if u["legs"] == "light" and out["legs"] != "high":
            out["legs"] = "low"
    return out


def area_of(ex):
    """The one body area an exercise mainly trains, from the first muscle it lists."""
    if ex["load"] == "cardio":
        return "cardio"
    first = ex["muscles"].split(",")[0].strip().lower()
    return next((k for k, _, words in DAY_AREAS if any(w in first for w in words)), None)


def weigh_xp(uid, day):
    """15 XP for a weigh-in, once per person per day however many times that day is entered."""
    if one("SELECT 1 FROM weigh_xp WHERE user_id=? AND date=?", (uid, day)):
        return False
    x("INSERT INTO weigh_xp VALUES(?,?)", (uid, day))
    x("UPDATE users SET xp=xp+15 WHERE id=?", (uid,))
    return True


def cant(uid):
    """Exercises this person has said they cannot do. They stay in the catalogue but are never planned."""
    return {r["slug"] for r in q("SELECT slug FROM cant WHERE user_id=?", (uid,))}


def at_park(ex, gear=None):
    """Needs something that only exists at the park: its machines and kettlebells, or a pull-up bar or dip bars that the house does not have at home."""
    gear = have_gear() if gear is None else gear
    home = {"pullup_bar": "pullup_home", "dip_bars": "dips_home"}
    return ex["slug"].startswith(("pk_", "psq_", "park_")) or any(n.startswith("park_") or (n in home and home[n] not in gear) for n in ex["needs"].split(","))


def add_to_plan(u, ex):
    """Add an exercise to the home workout that has the least in it. Returns that day, or None if it is already planned at home."""
    days = [d for d in plan(u["id"]) if not d["day"]["bonus"]]
    if not days or any(i["slug"] == ex["slug"] for d in days for i in d["items"]):
        return None
    d = min(days, key=lambda d: (sum(i["sets"] for i in d["items"]), d["day"]["idx"]))
    x("INSERT INTO plan_items(day_id,ord,exercise_id,sets) VALUES(?,?,?,?)",
      (d["day"]["id"], (one("SELECT MAX(ord) m FROM plan_items WHERE day_id=?", (d["day"]["id"],))["m"] or 0) + 1, ex["id"], STAGES[u["stage"]]["sets"]))
    name_days(u["id"])
    return one("SELECT * FROM plan_days WHERE id=?", (d["day"]["id"],))


# ---------- a workout the person builds for today, instead of the planned one ----------
LIMITS = {"all": "Everything at home", "norack": "No rack today", "dumbbells": "Dumbbells and bodyweight only", "body": "Bodyweight only, no kit", "park": "At the park", "gym": "At the gym"}
SIZES = {"short": ("Short", 4, "about 25 minutes"), "normal": ("Normal", 6, "about 40 minutes"), "long": ("Long", 8, "about 55 minutes")}
COMPOUND = ("squat", "hinge", "push", "vpush", "pull")


def fits(ex, limit, gear):
    needs = {n for n in ex["needs"].split(",") if n}
    park = at_park(ex, gear)
    if limit == "gym":
        return True   # the list it is given is already what the gym has
    if limit == "park":
        return park or (ex["load"] in ("body", "time", "cardio") and not needs)
    if park:
        return False
    if limit == "norack":
        return "rack" not in needs
    if limit == "dumbbells":
        return ex["load"] in ("db1", "db2", "body", "time", "cardio") and needs <= {"bench"}
    if limit == "body":
        return ex["load"] in ("body", "time", "cardio") and not needs
    return True


def build_choice(u, areas, limit="all", size="normal"):
    """Make a one-off workout for the chosen body areas from what is available today. It replaces the person's previous one-off.
    Returns the plan day, or None when nothing fits."""
    from . import catalogue
    order = [k for k, _, _ in catalogue.AREAS]
    areas = [a for a in order if a in areas] or [a for a in order if a != "cardio"]
    gear, n = have_gear(), SIZES.get(size, SIZES["normal"])[1]
    done = {r["exercise_id"]: r["f"] for r in q("SELECT s.exercise_id, MAX(w.finished) f FROM sets s JOIN workouts w ON w.id=s.workout_id WHERE w.user_id=? AND w.finished IS NOT NULL GROUP BY s.exercise_id", (u["id"],))}
    pools = {a: [] for a in areas}
    place = limit if limit in ("park", "gym") else "home"
    for ex in usable_exercises(u, "gym" if place == "gym" else None):
        main = catalogue.areas(ex)[0]
        if main in pools and fits(ex, limit if limit in LIMITS else "all", gear):
            pools[main].append(ex)
    turn = date.today().toordinal()
    if pools.get("cardio"):   # one block of cardio to finish a mixed session; two or three kinds when cardio is all that was asked for
        want = PLACE_CARDIO[place]
        pools["cardio"].sort(key=lambda e: ((want.index(e["slug"]) - turn) % len(want) if e["slug"] in want else 99))
        pools["cardio"] = pools["cardio"][:1 if len(areas) > 1 else 3 if n > 6 else 2]
        if len(areas) == 1:
            n = len(pools["cardio"])
    cardio_pool = pools.pop("cardio", [])
    asked, areas = areas, [a for a in areas if a != "cardio"]
    for a in pools:   # big lifts first, then ones this person already knows, varied a little from day to day; holds such as a dead hang come last
        pools[a].sort(key=lambda e: (e["grp"] not in COMPOUND, e["load"] == "time" and a != "core", e["muscles"].lower().startswith("lower back"), e["id"] not in done,
                                     {"barbell": 0, "db2": 1, "db1": 1, "mach": 1, "cable": 1}.get(e["load"], 2), (e["id"] * 7 + turn) % 11))
    picked, seen, spare, used = [], {}, [], {a: set() for a in areas}
    while len(picked) < n and any(pools.values()):
        for a in areas:
            while pools[a]:
                # within an area, reach for a muscle not picked yet (biceps as well as triceps, hamstrings as well as quads)
                first = lambda e: e["muscles"].split(",")[0].strip().lower()
                new = next((i for i, e in enumerate(pools[a]) if first(e) not in used[a]), 0)
                ex = pools[a].pop(new)
                used[a].add(first(ex))
                key = (ex["grp"], ex["muscles"].split(",")[0].strip().lower())
                if seen.get(key, 0) >= 2:   # not three versions of the same movement, unless there is nothing else
                    spare.append(ex)
                    continue
                seen[key] = seen.get(key, 0) + 1
                picked.append(ex)
                break
            if len(picked) >= n:
                break
    picked += spare[:n - len(picked)]
    if cardio_pool:
        picked = picked[:max(0, n - len(cardio_pool))] + cardio_pool
    if not picked:
        return None
    picked.sort(key=lambda e: (e["load"] == "cardio", e["grp"] == "core", e["load"] == "time", e["grp"] not in COMPOUND))   # heavy work while fresh, core last, cardio to finish
    for d in q("SELECT id FROM plan_days WHERE user_id=? AND bonus=2 AND fav=0", (u["id"],)):
        x("DELETE FROM plan_items WHERE day_id=?", (d["id"],))
        x("DELETE FROM plan_days WHERE id=?", (d["id"],))
    labels = dict((k, nme) for k, nme, _ in catalogue.AREAS)
    areas = [a for a in asked if a != "cardio" or cardio_pool] or asked
    name = "Full body" if len([a for a in areas if a != "cardio"]) >= 5 else listing([labels[a] for a in areas]).capitalize() if len(areas) > 1 else labels[areas[0]]
    idx = (one("SELECT MAX(idx) m FROM plan_days WHERE user_id=?", (u["id"],))["m"] or 0) + 100
    day = x("INSERT INTO plan_days(user_id,idx,name,bonus,fav,place) VALUES(?,?,?,2,0,?)", (u["id"], idx, "%s focus" % name if areas != ["cardio"] else "Cardio session", place))
    for i, ex in enumerate(picked):
        x("INSERT INTO plan_items(day_id,ord,exercise_id,sets) VALUES(?,?,?,?)", (day, i, ex["id"], 1 if ex["load"] == "cardio" else STAGES[u["stage"]]["sets"]))
    return one("SELECT * FROM plan_days WHERE id=?", (day,))


def use_next(u, ex):
    """Put an exercise into this person's next session, in place of the one most like it. Returns (day, name of what it replaced or None)."""
    day = next_day(u["id"])
    if not day:
        return None, None
    items = q("SELECT i.id, i.ord, e.* , i.id item_id FROM plan_items i JOIN exercises e ON e.id=i.exercise_id WHERE i.day_id=? ORDER BY i.ord", (day["id"],))
    if any(i["slug"] == ex["slug"] for i in items):
        return day, ""
    first = lambda e: e["muscles"].split(",")[0].strip().lower()
    same = [i for i in items if i["grp"] == ex["grp"]]
    same.sort(key=lambda i: (first(i) != first(ex), i["ord"]))
    if same:
        x("UPDATE plan_items SET exercise_id=? WHERE id=?", (ex["id"], same[0]["item_id"]))
        return day, same[0]["name"]
    x("INSERT INTO plan_items(day_id,ord,exercise_id,sets) VALUES(?,?,?,?)", (day["id"], max([i["ord"] for i in items] or [0]) + 1, ex["id"], STAGES[u["stage"]]["sets"]))
    return day, None


def fresh(uid):
    """Exercises that new kit has made possible and this person has not yet been asked about."""
    r = one("SELECT v FROM kv WHERE k=?", ("fresh:%d" % uid,))
    slugs = [s for s in (r["v"] if r else "").split(",") if s]
    u = one("SELECT * FROM users WHERE id=?", (uid,))
    ok = {e["slug"]: e for e in usable_exercises(u)}
    planned = {r["slug"] for r in q("SELECT e.slug FROM plan_items i JOIN plan_days d ON d.id=i.day_id JOIN exercises e ON e.id=i.exercise_id WHERE d.user_id=?", (uid,))}
    return [ok[s] for s in slugs if s in ok and s not in planned]


def set_fresh(uid, slugs):
    x("INSERT OR REPLACE INTO kv VALUES(?,?)", ("fresh:%d" % uid, ",".join(slugs)))


def seed_fresh():
    """One-off for the update that added the question: offer kettlebell exercises nobody has been asked about yet."""
    if one("SELECT 1 FROM kv WHERE k='fresh_seeded'"):
        return
    for u in q("SELECT * FROM users"):
        done = {r["slug"] for r in q("SELECT DISTINCT e.slug FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id WHERE w.user_id=?", (u["id"],))}
        set_fresh(u["id"], [e["slug"] for e in usable_exercises(u) if e["load"] == "kb" and e["slug"] not in done])
    x("INSERT OR REPLACE INTO kv VALUES('fresh_seeded','1')")


# Body areas someone can say are sore, and the muscle words (from each exercise's muscle list) that belong to them.
PARTS = [("legs", "Legs (thighs and calves)", ("quads", "hamstrings", "calves")), ("glutes", "Glutes and hips", ("glutes", "hip flexors")),
         ("chest", "Chest", ("chest",)), ("back", "Upper back", ("lats", "upper back")), ("lower_back", "Lower back", ("lower back",)),
         ("shoulders", "Shoulders", ("shoulders",)), ("arms", "Arms", ("biceps", "triceps", "forearms")), ("core", "Abs and core", ("abs", "core", "obliques"))]
PART_WORDS = dict(legs="legs", glutes="glutes", chest="chest", back="upper back", lower_back="lower back", shoulders="shoulders", arms="arms", core="abs")
HELPERS = ("core", "grip", "cardio")   # along for the ride: listed after the main muscle, they do not make an exercise a "core" one


def listing(words):
    return ", ".join(words[:-1]) + (" and " if len(words) > 1 else "") + words[-1] if words else ""


def parts(ex):
    """Which body areas an exercise works hard enough to matter when one of them is sore."""
    words = [w.strip().lower() for w in ex["muscles"].split(",")]
    out = []
    for i, w in enumerate(words):
        if i and w in HELPERS:
            continue
        for key, _, names in PARTS:
            if key not in out and any(n in w for n in names):
                out.append(key)
    return out


def clean_skips(raw, eids):
    """Skips sent by a phone or browser, cut down to what is safe to store: [{eid, reason, parts}]."""
    try:
        raw = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except ValueError:
        return []
    keys, out = {p[0] for p in PARTS}, []
    for s in raw if isinstance(raw, list) else []:
        if isinstance(s, dict) and str(s.get("eid", "")).isdigit() and int(s["eid"]) in eids and not any(o["eid"] == int(s["eid"]) for o in out):
            out.append(dict(eid=int(s["eid"]), reason=str(s.get("reason") or "")[:20], parts=[p for p in (s.get("parts") or []) if p in keys] if isinstance(s.get("parts"), list) else []))
    return out


BENCH_WORDS = {0: "flat", 30: "a low incline, about 30°", 45: "halfway up, about 45°", 90: "upright"}


def bench_notches():
    """Which notch of the bench's backrest each angle is, as entered on the Kit page: {30: 4, 45: 5, 90: 9}."""
    out = {}
    for r in q("SELECT k, v FROM kv WHERE k LIKE 'bench_%'"):
        if r["k"][6:].isdigit() and str(r["v"]).isdigit() and int(r["v"]) > 0:
            out[int(r["k"][6:])] = int(r["v"])
    return out


def bench_text(ex, notches=None):
    """How to set the bench for an exercise ('notch 4 (a low incline, about 30°)'), or None if it does not lie or sit on one."""
    from .seed import BENCH
    angle = BENCH.get(ex["slug"])
    if angle is None:
        return None
    n = (bench_notches() if notches is None else notches).get(angle)
    return "notch %d (%s)" % (n, BENCH_WORDS[angle]) if n and angle else BENCH_WORDS[angle]


def usable_exercises(u, place=None):
    gear, kinds = have_gear(place), bar_kinds(place)
    return [e for e in q("SELECT * FROM exercises ORDER BY id") if usable(e, u, gear, kinds, place)]


def park_kit():
    return bool(one("SELECT 1 FROM gear WHERE have=1 AND (key LIKE 'park_%' OR key IN ('pullup_park', 'dips_park'))"))


def gym_set():
    """Has anyone said what the gym has? Until then a gym session asks first."""
    r = one("SELECT v FROM kv WHERE k='gym_set'")
    return bool(r and r["v"] == "1")


def my_places(u):
    """The places this person has said they can train at. Before they have said: home, and the park if park kit is ticked."""
    if u and u["places"]:
        got = [p for p in PLACES if p in u["places"].split(",")]
        if got:
            return got
    return ["home"] + (["park"] if park_kit() else [])


def places(u=None):
    """Where this person can do a session: [(key, name, ready)]. The park is only ready once park kit is ticked."""
    park = park_kit()
    return [(k, PLACES[k], k != "park" or park) for k in (my_places(u) if u else PLACES)]


def migrate_gym():
    """Version 1.42.0 ticked every piece of gym kit. Nothing is assumed now: an untouched all-ticked list is cleared so the first gym session asks,
    and a list someone has already edited is kept as their answer."""
    if one("SELECT 1 FROM kv WHERE k='gym_set'"):
        return
    rows = q("SELECT have FROM gear WHERE key LIKE 'gym_%'")
    edited = any(r["have"] for r in rows) and not all(r["have"] for r in rows)
    if not edited:
        x("UPDATE gear SET have=0 WHERE key LIKE 'gym_%'")
    x("INSERT OR REPLACE INTO kv VALUES('gym_set',?)", ("1" if edited else "0",))
    for u in q("SELECT id FROM users"):
        if one("SELECT 1 FROM plan_days WHERE user_id=? AND bonus=0", (u["id"],)):
            build_place(u["id"], "gym")


def last_place(uid):
    r = one("SELECT place FROM workouts WHERE user_id=? AND finished IS NOT NULL ORDER BY finished DESC, id DESC", (uid,))
    return r["place"] if r and r["place"] in PLACES else "home"


# What fills each slot away from home, best first. Anything the place or the person cannot do is passed over, and the home list is the fallback.
PLACE_CHAIN = {
    "gym": {"squat": ["back_squat", "leg_press", "goblet_squat", "bw_squat"], "hinge": ["rdl", "db_rdl", "back_ext", "glute_bridge"],
            "lunge": ["leg_press", "split_squat", "goblet_squat", "bw_squat"], "hpush": ["bench_press", "chest_press_m", "db_bench", "pushup"],
            "hpush2": ["incline_db_press", "chest_press_m", "db_bench", "pushup"], "vpush": ["ohp", "shoulder_press_m", "db_shoulder_press", "pike_pushup"],
            "hpull": ["lat_pulldown", "cable_row", "bb_row", "db_row"], "hpull2": ["cable_row", "chest_row", "lat_pulldown", "db_row"],
            "core_a": ["plank"], "core_b": ["cable_crunch", "dead_bug"], "core_c": ["side_plank"], "core_d": ["leg_raise"]},
    "park": {"squat": ["psq_squat", "pk_squat", "bw_squat"], "hinge": ["pk_deadlift", "glute_bridge"], "lunge": ["pk_lunge", "pk_thruster", "bw_squat"],
             "hpush": ["dips", "pushup"], "hpush2": ["pushup", "dips"], "vpush": ["pk_press", "pike_pushup"],
             "hpull": ["pullup", "pk_row", "superman"], "hpull2": ["pk_row", "pullup", "superman"],
             "core_a": ["park_knee_raise", "hang_knee_raise", "plank"], "core_b": ["park_situp", "dead_bug"], "core_c": ["side_plank"], "core_d": ["hang_knee_raise", "leg_raise"]}}
PLACE_FOCUS = {
    "gym": {"chest": ["pec_deck", "cable_fly", "incline_db_press", "db_fly"], "arms": ["tri_pushdown", "cable_curl", "ez_curl", "skullcrusher", "hammer_curl"],
            "shoulders": ["lateral_raise", "face_pull", "cable_lateral", "rear_delt_raise"], "core": ["cable_crunch", "leg_raise", "side_plank", "dead_bug", "plank"],
            "back": ["back_ext", "lat_pulldown", "face_pull", "cable_row", "superman"], "legs": ["leg_ext", "leg_curl", "hip_abduction", "calf_raise", "split_squat"]},
    "park": {"chest": ["pushup", "dips", "diamond_pushup"], "arms": ["pk_tri", "dips", "diamond_pushup"], "shoulders": ["pk_press", "pike_pushup", "park_spinner"],
             "core": ["park_knee_raise", "park_situp", "leg_raise", "side_plank", "dead_bug", "plank"], "back": ["dead_hang", "superman", "pk_row", "pullup"],
             "legs": ["pk_lunge", "calf_raise", "glute_bridge", "wall_sit"]}}
PLACE_CARDIO = {"home": ["c_march", "c_boxing", "c_steps", "c_jacks", "c_walk", "c_run", "c_cycle"],
                "gym": ["c_treadmill", "c_bike", "c_rower", "c_xtrainer", "c_stairs", "c_march", "c_boxing"],
                "park": ["c_park_runner", "c_run", "c_walk", "c_park_armbike", "c_jacks", "c_boxing"]}


def _build_days(u, place):
    """Write this person's planned workouts for one place. The slots are the same everywhere (Workout A is squat, press, row wherever it is done);
    what fills them is whatever that place has."""
    uid, st = u["id"], STAGES[u["stage"]]
    ok = {e["slug"]: e for e in usable_exercises(u, place)}
    chain = dict(CHAIN, **{k: v + [c for c in CHAIN[k] if c not in v] for k, v in PLACE_CHAIN.get(place, {}).items()})
    pools = dict(FOCUS, **{k: v + [c for c in FOCUS[k] if c not in v] for k, v in PLACE_FOCUS.get(place, {}).items()})
    lv = levels(u)
    # extras go to the high-focus areas; with none marked high they are shared round the regular ones. Core is last in line: it has its own slot.
    focus = [a for a in FOCUS if lv[a] == "high"] or [a for a in FOCUS if lv[a] == "regular"]
    focus.sort(key=lambda f: f == "core")
    ptr = {f: 0 for f in focus}
    turn = 0
    met = {}   # how many times each area's big lift has come up so far this week
    total = {}
    for _, slots, core in DAYS[:st["days"]]:
        for s in slots + [core]:
            total[slot_area(s)] = total.get(slot_area(s), 0) + 1

    def keep(slot):
        """Does this big-lift slot stay? Low focus keeps every second one (always at least one a week); none drops them all."""
        a = slot_area(slot)
        met[a] = met.get(a, 0) + 1
        return lv[a] in ("high", "regular") or (lv[a] == "low" and (total[a] == 1 or met[a] % 2 == 0))

    cardio = [c for c in PLACE_CARDIO[place] if c in ok]
    for idx, (name, slots, core) in enumerate(DAYS[:st["days"]]):
        day = x("INSERT INTO plan_days(user_id,idx,name,place) VALUES(?,?,?,?)", (uid, idx, name, place))
        picked = []
        kept = [s for s in slots if keep(s)]
        core_on = keep(core)
        extra = len(slots) - len(kept) + (0 if core_on else 1)   # a dropped slot goes to the areas that are wanted more
        for s in kept:
            c = next((sl for sl in chain[s] if sl in ok and sl not in picked), None)
            if c:
                picked.append(c)
        main = len(picked)
        tries = 0
        while focus and len(picked) < main + st["acc"] + extra and tries < 30:
            f = focus[turn % len(focus)]
            turn += 1
            tries += 1
            pool = pools[f]
            for k in range(len(pool)):
                c = pool[(ptr[f] + k) % len(pool)]
                if c in ok and c not in picked and c not in chain[core]:
                    picked.append(c)
                    ptr[f] = (ptr[f] + k + 1) % len(pool)
                    break
        if core_on:
            picked += [c for c in chain[core] if c in ok and c not in picked][:1 if place != "home" else None]
        rows = [(slug, st["sets"] if o < main or u["stage"] == 3 else 2) for o, slug in enumerate(picked)]
        # cardio to finish: every workout on regular or high, every second one on low
        if cardio and (lv["cardio"] in ("regular", "high") or (lv["cardio"] == "low" and idx % 2 == 1)):
            rows.append((cardio[idx % len(cardio)], 1))
        for o, (slug, sets) in enumerate(rows):
            x("INSERT INTO plan_items(day_id,ord,exercise_id,sets) VALUES(?,?,?,?)", (day, o, ok[slug]["id"], sets))


def _clear(uid, where, args=()):
    for d in q("SELECT id FROM plan_days WHERE user_id=? AND " + where, (uid,) + tuple(args)):
        x("DELETE FROM plan_items WHERE day_id=?", (d["id"],))
        x("DELETE FROM plan_days WHERE id=?", (d["id"],))


def build_plan(uid):
    """Rebuild every planned workout, for each place. Workouts the person built themselves (bonus=2) are theirs to keep."""
    u = one("SELECT * FROM users WHERE id=?", (uid,))
    _clear(uid, "bonus<>2")
    for place in PLACES:
        _build_days(u, place)


def build_place(uid, place):
    """Rebuild the planned workouts for one place only, so the others and any swaps made in them are left alone."""
    u = one("SELECT * FROM users WHERE id=?", (uid,))
    _clear(uid, "(bonus=1 OR (bonus=0 AND place=?))", (place,))
    _build_days(u, place)


def build_park(uid):
    build_place(uid, "park")


def refresh_park():
    """After an update: give everyone who has a plan the park and gym versions of it, and retire the old stand-alone Park session."""
    for u in q("SELECT * FROM users"):
        if not one("SELECT 1 FROM plan_days WHERE user_id=? AND bonus=0", (u["id"],)):
            continue
        for place in ("park", "gym"):
            if not one("SELECT 1 FROM plan_days WHERE user_id=? AND bonus=0 AND place=?", (u["id"], place)) or (place == "park" and one("SELECT 1 FROM plan_days WHERE user_id=? AND bonus=1", (u["id"],))):
                build_place(u["id"], place)


DAY_AREAS = [("chest", "Chest", ("chest",)), ("back", "Back", ("lats", "upper back", "lower back")), ("shoulders", "Shoulders", ("shoulders",)),
             ("arms", "Arms", ("biceps", "triceps", "forearms", "grip")), ("legs", "Legs", ("quads", "hamstrings", "glutes", "calves", "legs")), ("core", "Core", ("abs", "core", "obliques"))]


def name_days(uid):
    """Name each workout after what it mostly trains ('Chest Day', 'Legs and Back Day'), from the sets in it. Called whenever the plan is read, so a swap renames it."""
    for place in PLACES:
        _name_days(uid, place)


def _name_days(uid, place):
    days = q("SELECT * FROM plan_days WHERE user_id=? AND bonus=0 AND place=? ORDER BY idx", (uid, place))
    names = []
    for d in days:
        tally = {}
        for it in q("SELECT i.sets, e.muscles FROM plan_items i JOIN exercises e ON e.id=i.exercise_id WHERE i.day_id=? ORDER BY i.ord", (d["id"],)):
            first = it["muscles"].split(",")[0].strip().lower()
            key = next((n for _, n, words in DAY_AREAS if any(w in first for w in words)), None)
            if key:
                tally[key] = tally.get(key, 0) + it["sets"]
        total = sum(tally.values())
        top = sorted(tally, key=lambda k: -tally[k])   # ties keep the order the exercises come in
        if not total:
            name = "Workout"
        elif tally[top[0]] >= 0.45 * total or len(top) == 1:
            name = "%s Day" % top[0]
        elif len(top) > 2 and tally[top[1]] == tally[top[2]] and tally[top[0]] == tally[top[1]]:
            name = "Full Body Day"
        else:
            name = "%s and %s Day" % (top[0], top[1])
        names.append(name)
    for i, d in enumerate(days):
        name = names[i]
        if names.count(name) > 1:   # two workouts with the same emphasis: tell them apart
            name = "%s %s" % (name, chr(65 + names[:i + 1].count(name) - 1))
        if d["name"] != name:
            x("UPDATE plan_days SET name=? WHERE id=?", (name, d["id"]))


def plan(uid, place=None):
    """Plan days with their exercises. With no place: the home workouts plus the ones the person built themselves (how it was before places).
    place='home' | 'park' | 'gym': the planned workouts for that place only. place='all': everything."""
    name_days(uid)
    out = []
    where = {None: " AND (bonus<>0 OR place='home')", "all": ""}.get(place, " AND bonus=0 AND place='%s'" % place if place in PLACES else "")
    for d in q("SELECT * FROM plan_days WHERE user_id=?" + where + " ORDER BY idx, id", (uid,)):
        items = q("SELECT i.id item_id, i.sets, e.* FROM plan_items i JOIN exercises e ON e.id=i.exercise_id WHERE day_id=? ORDER BY ord", (d["id"],))
        out.append(dict(day=d, items=items))
    return out


def next_day(uid, place="home"):
    """The planned workout that is next in the rotation, as it is done at this place. The rotation is shared: Workout B follows Workout A wherever A was done."""
    name_days(uid)
    days = q("SELECT * FROM plan_days WHERE user_id=? AND bonus=0 AND place=? ORDER BY idx", (uid, place if place in PLACES else "home"))
    if not days:
        return None
    last = one("SELECT day_idx FROM workouts WHERE user_id=? AND bonus=0 AND finished IS NOT NULL ORDER BY id DESC", (uid,))
    return days[((last["day_idx"] + 1) if last else 0) % len(days)]


def cycles(uid):
    """Kept for older copies of the phone app: trips round the plan."""
    first = one("SELECT MIN(idx) i FROM plan_days WHERE user_id=? AND bonus=0 AND place='home'", (uid,))["i"] or 0
    return first, one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND bonus=0 AND day_idx=? AND finished IS NOT NULL", (uid, first))["c"]


def slot(no, done, tgt):
    """Where a session sits in a training week: 'Week 2 · Day 1', or 'Week 2 · Bonus day 1' once the week's target is already met."""
    return "Week %d · %s" % (no, "Day %d" % (done + 1) if done < tgt else "Bonus day %d" % (done - tgt + 1))


def label(uid, d):
    """The next session's name: its place in the person's training week, then which workout it is ('Week 2 · Day 1 · Workout A').
    Weeks are the 7-day training weeks, so extra sessions inside a week are bonus days and never start the next week early."""
    if d["bonus"] == 1:
        return d["name"]
    u = one("SELECT * FROM users WHERE id=?", (uid,))
    wk = week(u)
    return "%s · %s" % (slot(wk["no"], wk["done"] if wk["active"] else 0, wk["target"]), d["name"])


def session_no(uid):
    return one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND finished IS NOT NULL", (uid,))["c"] + 1


def relabel(uid=None):
    """Name every finished session by the training week it fell in. Safe to run again: only rows whose name is out of date are written."""
    for u in q("SELECT * FROM users" + (" WHERE id=?" if uid else ""), (uid,) if uid else ()):
        rows = q("SELECT id, day_idx, day_name, bonus, stage, finished FROM workouts WHERE user_id=? AND finished IS NOT NULL ORDER BY finished, id", (u["id"],))
        if not rows:
            continue
        days, ps = [date.fromisoformat(r["finished"][:10]) for r in rows], pauses(u["id"])
        name_days(u["id"])
        now_names = {d["idx"]: d["name"] for d in q("SELECT idx, name FROM plan_days WHERE user_id=? AND bonus<>1 AND (bonus<>0 OR place='home')", (u["id"],))}
        start, no, tgt_now = days[0], 0, target(u)
        while True:   # the same walk as week(), one step per training week
            no += 1
            end = start + timedelta(days=7)
            for s, e in ps:
                if s < end and e > start:
                    end += e - max(s, start)
            i, j = bisect.bisect_left(days, start), bisect.bisect_left(days, end)
            for pos, r in enumerate(rows[i:j]):
                if r["bonus"] == 1:
                    continue   # park sessions keep their own name, but still take a place in the week
                # the workout's own name is whatever it was called on the day; sessions from before workouts had names take today's
                old = r["day_name"].split(" · ")[-1] if r["day_name"] and r["day_name"].count(" · ") >= 2 else ""
                if not old or re.fullmatch(r"Workout [A-D]", old):
                    old = now_names.get(r["day_idx"] or 0, "Your choice" if r["bonus"] == 2 else "Workout %s" % chr(65 + (r["day_idx"] or 0)))
                name = "%s · %s" % (slot(no, pos, STAGES.get(r["stage"], STAGES[1])["days"]), old)
                if r["day_name"] != name:
                    x("UPDATE workouts SET day_name=? WHERE id=?", (name, r["id"]))
            if j >= len(days):
                break
            start = end if j - i >= tgt_now else days[j]


# ---------- progression ----------
def history(uid, eid, n=3, lvl=None, default=None):
    """Recent sessions' sets for an exercise. For ladder moves, only sets done at the given rung count."""
    f, args = "", [uid, eid]
    if lvl is not None:
        f, args = " AND COALESCE(s.lvl, ?)=?", [uid, eid, default, lvl]
    ws = q("""SELECT DISTINCT w.id FROM workouts w JOIN sets s ON s.workout_id=w.id
              WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0%s
              ORDER BY w.id DESC LIMIT ?""" % f, args + [n])
    f2, args2 = ("", []) if lvl is None else (" AND COALESCE(lvl, ?)=?", [default, lvl])
    return [q("SELECT * FROM sets WHERE workout_id=? AND exercise_id=? AND reps>0%s ORDER BY set_no" % f2, [w["id"], eid] + args2) for w in ws]


def unit(ex):
    return "sec" if ex["load"] == "time" else "min" if ex["load"] == "cardio" else "reps"


def suggest(u, ex, safeties, place="home"):
    """What to do this session and why. Returns dict(kg, target, note, tone)."""
    lo, hi, un = ex["lo"], ex["hi"], unit(ex)
    if ex["load"] == "cardio":
        mins = CARDIO_MIN.get(levels(u)["cardio"], 15)
        last = history(u["id"], ex["id"], 1)
        was = "Last time: %d minutes. " % max(s["reps"] for s in last[0]) if last else ""
        return dict(kg=0, target=str(mins), tone="info", note="%sAim for about %d minutes at a steady effort: breathing hard, but able to speak in short sentences. "
                    "Press Start to time it, or type the minutes in." % (was, mins))
    weighted = ex["load"] in KIND
    opts = loads(ex["load"], "rack" in ex["needs"], place) if weighted else []
    risky = ex["solo"] and not safeties
    from . import ladders
    lad = ladders.info(u["id"], ex)
    hist = history(u["id"], ex["id"], 3, lad["level"], ladders.L[ex["slug"]][0]) if lad else history(u["id"], ex["id"])
    tail = " Stop each set with 2 reps left in you: there are no safety bars to catch a failed rep." if risky else ""
    if not hist:
        kg = snap(opts, ex["start_m"] if u["sex"] == "m" else ex["start_f"]) if weighted else 0
        note = ("Do as many good reps as you can up to %d, stopping 2 or 3 short of your limit. If you cannot reach the bottom of the range, that is fine: the app builds your reps from whatever you log."
                % hi if weighted and len(opts) == 1 else
                "First time: this is a starting guess. Pick a weight you could lift %d times with 2 or 3 left, and the app will take it from there." % hi
                if weighted else ("First time%s: hold for as long as you can with good form, stopping a few seconds short of your limit." if un == "sec"
                                  else "First time%s: do as many good reps as you can, stopping 1 or 2 short of your limit.") % (" at this version" if lad else ""))
        return dict(kg=kg, target="%d-%d" % (lo, hi), note=note + tail, tone="info")
    last = hist[0]
    kg = max(s["weight"] or 0 for s in last)
    reps = [s["reps"] for s in last]
    rirs = [s["rir"] for s in last if s["rir"] is not None]
    rir = sum(rirs) / len(rirs) if rirs else 2
    top, low = min(reps) >= hi, min(reps) < lo
    if not weighted:
        if top:
            more = "tap \"Too easy\" below for the next version up" if lad and lad["level"] < len(lad["steps"]) - 1 else (ex["harder"] or "add a set")
            return dict(kg=0, target="%d+" % hi, tone="up", note="You hit the top of the range on every set. Make it harder: %s." % more)
        if low and lad and lad["level"] > 0:
            return dict(kg=0, target="%d-%d" % (lo, hi), tone="down", note="Last time: %s %s, under the target of %d. Tap \"Too hard\" below for an easier version; that builds the strength for this one." % (", ".join(map(str, reps)), un, lo))
        return dict(kg=0, target="%d-%d" % (lo, hi), tone="hold", note="Last time: %s %s. Beat that by one on at least one set." % (", ".join(map(str, reps)), un))
    ups = [o["kg"] for o in opts if o["kg"] > kg + 0.01]
    downs = [o["kg"] for o in opts if o["kg"] < kg - 0.01]
    nxt = ups[0] if ups else None
    big = nxt and nxt / max(kg, 1) > 1.12
    was = "Last time: %s kg for %s." % (fmt(kg), ", ".join(map(str, reps)))
    if low and downs:
        twice = len(hist) > 1 and min(s["reps"] for s in hist[1]) < lo
        if reps[0] < lo or twice:
            return dict(kg=downs[-1], target="%d-%d" % (lo, hi), tone="down",
                        note="%s That is under %d reps, so it is too heavy for now. Drop to %s kg and build back up.%s" % (was, lo, fmt(downs[-1]), tail))
        return dict(kg=kg, target="%d-%d" % (lo, hi), tone="hold", note="%s Later sets dipped under %d. Stay here and rest longer between sets.%s" % (was, lo, tail))
    if (top or (rir >= 4 and min(reps) >= lo)) and nxt:
        if big and min(reps) < hi + 2 and rir < 4:
            return dict(kg=kg, target="%d-%d" % (hi, hi + 2), tone="hold",
                        note="%s Top of the range, but the next weight you can build is %s kg, a big jump. Get %d reps on every set first.%s" % (was, fmt(nxt), hi + 2, tail))
        if rir < 1 and not rir >= 4:
            return dict(kg=kg, target="%d-%d" % (lo, hi), tone="hold", note="%s You got there but with nothing left. Repeat it with a rep to spare, then go up.%s" % (was, tail))
        why = "it felt easy" if rir >= 4 and not top else "you hit %d on every set" % hi
        return dict(kg=nxt, target="%d-%d" % (lo, hi), tone="up", note="%s Go up to %s kg because %s. Expect fewer reps at first.%s" % (was, fmt(nxt), why, tail))
    if top and not nxt:
        return dict(kg=kg, target="%d+" % hi, tone="up",
                    note="%s That is the heaviest you can build for this. Add a set, or lower each rep for 3 seconds. Heavier kit would be the next step.%s" % (was, tail))
    if len(hist) == 3 and all(max(s["weight"] or 0 for s in h) == kg for h in hist) and \
            sum(reps) <= sum(s["reps"] for s in hist[2]) and downs:
        easy = snap(opts, kg * 0.9) if snap(opts, kg * 0.9) < kg else downs[-1]
        return dict(kg=easy, target="%d-%d" % (lo, hi), tone="down",
                    note="%s No progress for three sessions. Take a lighter session at %s kg, then come back to %s kg.%s" % (was, fmt(easy), fmt(kg), tail))
    return dict(kg=kg, target="%d-%d" % (lo, hi), tone="hold", note="%s Same weight. Add one rep to at least one set.%s" % (was, tail))


def e1rm(ex, s):
    if ex["load"] in KIND:
        return round((s["weight"] or 0) * (1 + s["reps"] / 30), 1)
    return s["reps"]


def best_before(uid, ex, wid):
    rows = q("""SELECT s.* FROM sets s JOIN workouts w ON w.id=s.workout_id
                WHERE w.user_id=? AND s.exercise_id=? AND w.id<? AND w.finished IS NOT NULL AND s.reps>0""", (uid, ex["id"], wid))
    return max([e1rm(ex, s) for s in rows], default=None)


# ---------- game ----------
def level_xp(lv):
    """XP needed to reach a level. Each level takes LEVEL_STEP XP more than the one before."""
    return LEVEL_STEP * lv * (lv - 1) // 2


def level(xp):
    lv = min(MAX_LEVEL, int((1 + math.sqrt(1 + 8 * xp / LEVEL_STEP)) / 2))
    base, nxt = level_xp(lv), level_xp(lv + 1)
    top = lv >= MAX_LEVEL
    title = [t for at, t in TITLES if at <= lv][-1]
    ahead = next(((at, t) for at, t in TITLES if at > lv), None)
    return dict(n=lv, max=MAX_LEVEL, top=top, title=title, next_title=ahead, xp=xp, into=xp - base, span=nxt - base, pct=100 if top else int(100 * (xp - base) / (nxt - base)),
                to_max=max(0, level_xp(MAX_LEVEL) - xp), titles=TITLES)


def outlook(u):
    """How far off the next level, the next title and the top level are at this person's recent pace (XP from sessions over the last 4 weeks)."""
    lv = level(u["xp"])
    since = (date.today() - timedelta(days=28)).isoformat()
    first = one("SELECT MIN(finished) f FROM workouts WHERE user_id=? AND finished IS NOT NULL", (u["id"],))["f"]
    # someone who started a week ago has one week of history, not four: do not spread their XP over weeks before they began
    weeks = max(1.0, min(4.0, ((date.today() - date.fromisoformat(first[:10])).days + 1) / 7)) if first else 4.0
    per_week = (one("SELECT COALESCE(SUM(xp),0) c FROM workouts WHERE user_id=? AND finished>=?", (u["id"], since))["c"] or 0) / weeks
    if lv["top"] or per_week < 1:
        return dict(per_week=round(per_week), rows=[])
    def when(xp_needed):
        w = math.ceil(xp_needed / per_week)
        return "about %d week%s" % (w, "" if w == 1 else "s") if w < 9 else "about %d months" % round(w / 4.35) if w < 100 else "about %.1f years" % (w / 52)
    rows = [("Level %d" % (lv["n"] + 1), when(lv["span"] - lv["into"]))]
    if lv["next_title"] and lv["next_title"][0] > lv["n"] + 1:
        rows.append(("%s (level %d)" % (lv["next_title"][1], lv["next_title"][0]), when(level_xp(lv["next_title"][0]) - u["xp"])))
    if MAX_LEVEL > lv["n"] + 1 and not (lv["next_title"] and lv["next_title"][0] == MAX_LEVEL and len(rows) > 1):
        rows.append(("Level %d, the top" % MAX_LEVEL, when(lv["to_max"])))
    return dict(per_week=round(per_week), rows=rows, weeks=weeks)


def monday(d=None):
    d = d or date.today()
    return d - timedelta(days=d.weekday())


def week_count(uid, start):
    return one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND finished>=? AND finished<?",
               (uid, start.isoformat(), (start + timedelta(days=7)).isoformat()))["c"]


def target(u):
    return STAGES[u["stage"]]["days"]


def pauses(uid):
    """Stretches when this person's weekly clock is stopped (injury, holiday, life): [(first day, day it runs again)]."""
    return [(date.fromisoformat(r["start"]), date.fromisoformat(r["end"])) for r in q("SELECT start, end FROM pauses WHERE user_id=? ORDER BY start", (uid,)) if r["end"] > r["start"]]


def week(u, today=None):
    """Each person's training week is personal: it starts on the day of their first session and runs 7 days.
    Hit the target inside it and the next week follows straight on. Days inside a pause do not count towards the 7.
    A missed week never wipes the streak by itself: it is held until the person chooses to keep it or reset it
    (pending says which week is waiting for that choice). After a miss, the next week starts on the day they come back."""
    today = today or date.today()
    tgt = target(u)
    days = [date.fromisoformat(r["finished"][:10]) for r in
            q("SELECT finished FROM workouts WHERE user_id=? AND finished IS NOT NULL ORDER BY finished", (u["id"],))]
    ps = pauses(u["id"])
    calls = {date.fromisoformat(r["week_start"]): r["choice"] for r in q("SELECT week_start, choice FROM streak_calls WHERE user_id=?", (u["id"],))}
    now = next((p for p in ps if p[0] <= today < p[1]), None)
    out = dict(active=False, start=None, end=None, done=0, target=tgt, streak=0, paused=now[1] if now else None, pending=None, no=1)
    if not days:
        return out
    start, run, pending, no = days[0], 0, None, 0
    while True:   # one step per training week since the first session; bisect keeps each step cheap however long the history
        no += 1
        end = start + timedelta(days=7)
        for s, e in ps:   # a pause that touches the week pushes its end back by the days paused
            if s < end and e > start:
                end += e - max(s, start)
        i, j = bisect.bisect_left(days, start), bisect.bisect_left(days, end)
        cnt = j - i
        if today < end:
            out.update(active=True, start=start, end=end, done=cnt, streak=run + (1 if cnt >= tgt else 0), pending=pending, no=no)
            return out
        if cnt >= tgt:
            run, start = run + 1, end
            continue
        choice = calls.get(start)   # a missed week
        if choice == "reset":
            run, pending = 0, None
        elif run and choice is None:
            pending = dict(week=start, streak=run)   # held until they choose
        if j >= len(days):
            out.update(streak=run, pending=pending, no=no + 1)   # the next session opens a new week
            return out
        start = days[j]


def decide_streak(u, choice):
    """Keep or reset after a missed week. Applies to every missed week still waiting for an answer."""
    for _ in range(200):
        p = week(u)["pending"]
        if not p:
            break
        x("INSERT OR REPLACE INTO streak_calls VALUES(?,?,?)", (u["id"], p["week"].isoformat(), "reset" if choice == "reset" else "keep"))
        if choice == "reset":
            break


def streak(u):
    return week(u)["streak"]


def ago(ts):
    """'today', 'yesterday', '5 days ago' from an ISO timestamp."""
    if not ts:
        return None
    d = (date.today() - date.fromisoformat(ts[:10])).days
    return "today" if d <= 0 else "yesterday" if d == 1 else "%d days ago" % d


def last_date(uid, eid):
    r = one("""SELECT MAX(w.finished) f FROM workouts w JOIN sets s ON s.workout_id=w.id
               WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0""", (uid, eid))
    return date.fromisoformat(r["f"][:10]).strftime("%-d %b") if r and r["f"] else None


def last_done(uid, eid, before=None):
    r = one("""SELECT MAX(w.finished) f FROM workouts w JOIN sets s ON s.workout_id=w.id
               WHERE w.user_id=? AND s.exercise_id=? AND w.finished IS NOT NULL AND s.reps>0 AND w.id<>?""", (uid, eid, before or 0))
    return ago(r["f"]) if r else None


def award(uid, key):
    if key in BADGES and not one("SELECT 1 FROM badges WHERE user_id=? AND key=?", (uid, key)):
        x("INSERT INTO badges VALUES(?,?,?)", (uid, key, date.today().isoformat()))
        return BADGES[key][0]


def counts(u):
    """The running totals behind the tiered achievements."""
    uid = u["id"]
    c = lambda sql: one(sql, (uid,))["c"]
    return dict(
        vol=int(one("SELECT COALESCE(SUM(s.weight*s.reps),0) c FROM sets s JOIN workouts w ON w.id=s.workout_id WHERE w.user_id=? AND w.finished IS NOT NULL", (uid,))["c"]),
        sessions=c("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND finished IS NOT NULL"),
        prs=sum(len(json.loads(w["summary"] or "{}").get("prs", [])) for w in q("SELECT summary FROM workouts WHERE user_id=?", (uid,))),
        streak=streak(u),
        water=c("SELECT COUNT(*) c FROM daily WHERE user_id=? AND water_xp=1"),
        warm=c("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND warm=1 AND finished IS NOT NULL"),
        cool=c("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND cool=1 AND finished IS NOT NULL"),
        tried=c("SELECT COUNT(DISTINCT s.exercise_id) c FROM sets s JOIN workouts w ON w.id=s.workout_id WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0"),
        blocks=u["block"] or 1,
        weigh=c("SELECT COUNT(*) c FROM metrics WHERE user_id=?"),
        park=c("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND (bonus=1 OR place='park') AND finished IS NOT NULL"),
        heavy=int(one("""SELECT COALESCE(MAX(s.weight),0) c FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id
                         WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND e.load IN ('barbell','ez')""", (uid,))["c"]),
        reps=int(one("""SELECT COALESCE(SUM(s.reps),0) c FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id
                        WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND e.load<>'time'""", (uid,))["c"]),
        climb=climbs(uid),
        level=level(u["xp"])["n"])


def climbs(uid):
    """Times this person stepped up: a harder version of a move, or a heavier top weight on an exercise than the session before."""
    n, last = 0, {}
    for w in q("SELECT summary FROM workouts WHERE user_id=? AND finished IS NOT NULL AND summary LIKE '%moved%'", (uid,)):
        n += sum(1 for m in json.loads(w["summary"] or "{}").get("moved", []) if len(m) > 1 and m[1] == "harder")
    for r in q("""SELECT s.exercise_id e, MAX(s.weight) m FROM sets s JOIN workouts w ON w.id=s.workout_id
                  WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND s.weight>0 GROUP BY w.id, s.exercise_id ORDER BY w.finished, w.id""", (uid,)):
        if r["e"] in last and r["m"] > last[r["e"]] + 0.01:
            n += 1
        last[r["e"]] = r["m"]
    return n


def milestones(u):
    """One-off badges earned from what is logged. Returns {key: (earned, where you stand now, how far along from 0 to 1)}."""
    from . import ladders
    uid = u["id"]
    def best(slug, rung, col="s.reps"):   # best set at the full version of a move (rung) or harder
        d = ladders.L[slug][0] if slug in ladders.L else 0
        return one("""SELECT COALESCE(MAX(%s),0) c FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id
                      WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND e.slug=? AND COALESCE(s.lvl, ?)>=?""" % col, (uid, slug, d, rung))["c"] or 0
    def rung_now(slug):
        lad = ladders.L[slug][1]
        return "you are on \"%s\", version %d of %d" % (lad[ladders.level(uid, slug)][0], ladders.level(uid, slug) + 1, len(lad))
    out = {}
    for key1, keyn, n, slug, rung, word in [("pullup1", "pullup5", 5, "pullup", 2, "pull-up"), ("dip1", "dip5", 5, "dips", 2, "dip"), ("pushup1", "pushup20", 20, "pushup", 3, "push-up")]:
        b = best(slug, rung)
        out[key1] = (b >= 1, "Log one full %s in a session: %s." % (word, rung_now(slug)), ladders.level(uid, slug) / (rung + 1))
        out[keyn] = (b >= n, "Best set so far: %d of %d." % (b, n) if b else "Needs %d full %ss in one set." % (n, word), b / n)
    p = best("plank", 1)
    out["plank60"], out["plank120"] = (p >= 60, "Longest full plank so far: %d of 60 seconds." % p, p / 60), (p >= 120, "Longest full plank so far: %d of 120 seconds." % p, p / 120)
    bw = one("SELECT weight FROM metrics WHERE user_id=? AND weight IS NOT NULL ORDER BY date DESC", (uid,))
    sq, bp = best("back_squat", 0, "s.weight"), best("bench_press", 0, "s.weight")
    for key, lift, kg, share in [("squat_bw", "squat", sq, 1.0), ("bench_half", "bench press", bp, 0.5), ("bench_bw", "bench press", bp, 1.0)]:
        if not bw:
            out[key] = (False, "Log a weigh-in on the Body page so this can be worked out.", 0)
        else:
            goal = bw["weight"] * share
            out[key] = (kg >= goal - 0.01, "Heaviest %s so far: %s kg of %s kg." % (lift, fmt(kg), fmt(round(goal, 1))), kg / goal)
    c = lambda sql, *a: one(sql, (uid,) + a)["c"]
    out["kb_first"] = (c("""SELECT COUNT(*) c FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id
                            WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND e.load='kb'""") > 0, "Log any kettlebell exercise at home.", 0.5)
    full = False
    for w in q("SELECT id, plan FROM workouts WHERE user_id=? AND finished IS NOT NULL AND warm=1 AND cool=1 AND COALESCE(skipped,'') IN ('','[]')", (uid,)):
        planned = {i["eid"] for i in json.loads(w["plan"] or "[]")}
        done = {r["exercise_id"] for r in q("SELECT DISTINCT exercise_id FROM sets WHERE workout_id=? AND reps>0", (w["id"],))}
        if planned and planned <= done:
            full = True
            break
    out["full_session"] = (full, "Tick the warm-up and cool-down as done and log at least one set of every exercise, with nothing skipped.", 0.5)
    out["partners"] = (c("""SELECT COUNT(*) c FROM workouts a JOIN workouts b ON substr(a.finished,1,10)=substr(b.finished,1,10) AND b.user_id<>a.user_id
                            WHERE a.user_id=? AND a.finished IS NOT NULL AND b.finished IS NOT NULL""") > 0, "Both finish a session on the same day.", 0.5)
    days = [date.fromisoformat(r["d"]) for r in q("SELECT DISTINCT substr(finished,1,10) d FROM workouts WHERE user_id=? AND finished IS NOT NULL ORDER BY d", (uid,))]
    gap = any((b - a).days >= 21 for a, b in zip(days, days[1:]))
    paused = c("SELECT COUNT(*) c FROM pauses p WHERE p.user_id=? AND EXISTS(SELECT 1 FROM workouts w WHERE w.user_id=p.user_id AND w.finished IS NOT NULL AND substr(w.finished,1,10)>=p.end)") > 0
    out["comeback"] = (gap or paused, "Nothing to chase here: it is waiting for you if life ever gets in the way.", 0)
    return out


def badge_hints(u):
    """For badges not yet earned: how far off they are, in a line."""
    ms = milestones(u)
    up, hints, far = can_level_up(u), {k: v[1] for k, v in ms.items()}, {k: v[2] for k, v in ms.items()}
    if u["stage"] == 1 and up:
        hints["stage2"] = "%d of %d Foundation sessions done. Build is 3 sessions a week with 3 sets of each exercise." % (up["done"], up["need"])
        far["stage2"] = up["done"] / up["need"]
        hints["stage3"] = "Comes after Build: %d sessions there, then Push is 4 sessions a week." % STAGES[2]["need"]
    elif u["stage"] == 2 and up:
        hints["stage3"] = "%d of %d Build sessions done. Push is 4 sessions a week." % (up["done"], up["need"])
        far["stage3"] = up["done"] / up["need"]
    hints["first"], far["first"] = "Finish any session.", 0.9
    users = q("SELECT * FROM users")
    hints["team"] = "This week: " + listing(["%s %d of %d" % (p["name"], min(week(p)["done"], target(p)), target(p)) for p in users]) + "." if len(users) > 1 else "Needs a second person in the house."
    for k in ("kit_kettlebell", "kit_bands", "kit_safeties", "kit_plates"):
        hints[k] = "Add it on the Kit page when you have it."
    if len(users) > 1:
        far["team"] = sum(min(week(p)["done"], target(p)) for p in users) / max(1, sum(target(p) for p in users))
    return {k: (hints[k], max(0, min(99, round(100 * far.get(k, 0))))) for k in hints}


def steps_for(u, key):
    """Tier thresholds. Exercises tried is a share of the exercises this person can do with the kit in the house: 10%, 25%, 50%, all."""
    steps = ACHIEVEMENTS[key][2]
    if key != "tried":
        return steps
    total = max(1, len(usable_exercises(u)))
    return [max(1, math.ceil(total * f)) for f in steps]


def check_badges(u):
    uid, new = u["id"], []
    for old, now in OLD_BADGES.items():   # badges earned before tiers existed keep their date
        row = one("SELECT * FROM badges WHERE user_id=? AND key=?", (uid, old))
        if row:
            if now and not one("SELECT 1 FROM badges WHERE user_id=? AND key=?", (uid, now)):
                x("INSERT INTO badges VALUES(?,?,?)", (uid, now, row["earned"]))
            x("DELETE FROM badges WHERE user_id=? AND key=?", (uid, old))
    have = counts(u)
    checks = [("first", have["sessions"] >= 1), ("stage2", u["stage"] >= 2), ("stage3", u["stage"] >= 3)]
    checks += [(k, v[0]) for k, v in milestones(u).items()]
    users = q("SELECT * FROM users")
    checks.append(("team", len(users) > 1 and all(week(p)["done"] >= target(p) for p in users)))
    for k in ACHIEVEMENTS:
        checks += [("%s:%d" % (k, i + 1), have[k] >= v) for i, v in enumerate(steps_for(u, k))]
    for k, cond in checks:
        if cond:
            b = award(uid, k)
            if b:
                new.append(b)
    top = {}   # earning two tiers at once (or a higher one): announce the highest only
    for b in new:
        fam = b.split(": ")[0] if b.split(": ")[-1] in TIERS else b
        top[fam] = b
    return list(top.values())


def achievements(u):
    """Each tiered achievement with where the person stands: tier held (0-4), the count, and what the next tier needs."""
    have = counts(u)
    held = {b["key"]: b["earned"] for b in q("SELECT key, earned FROM badges WHERE user_id=?", (u["id"],))}
    out = []
    for k, (name, what, _) in ACHIEVEMENTS.items():
        steps = steps_for(u, k)
        tier = max([i + 1 for i in range(4) if "%s:%d" % (k, i + 1) in held] or [0])
        nxt = steps[tier] if tier < 4 else None
        base = steps[tier - 1] if tier else 0
        now = have[k]
        out.append(dict(key=k, name=name, what=what, tier=tier, date=held.get("%s:%d" % (k, tier), "") if tier else "", date_nice=nice_day(held.get("%s:%d" % (k, tier), "")) if tier else "",
                        dates=[nice_day(held["%s:%d" % (k, i + 1)]) if "%s:%d" % (k, i + 1) in held else "" for i in range(4)], tier_name=TIERS[tier - 1] if tier else "", now=now, next=nxt, next_name=TIERS[tier] if tier < 4 else "",
                        pct=100 if nxt is None else max(0, min(100, round(100 * (now - base) / (nxt - base)))) if now >= base else round(100 * now / nxt), steps=steps))
    return out


def can_level_up(u):
    need = STAGES[u["stage"]]["need"]
    if not need:
        return None
    done = one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND stage=? AND bonus<>1 AND finished IS NOT NULL", (u["id"], u["stage"]))["c"]
    return dict(done=done, need=need, ready=done >= need, next=STAGES[u["stage"] + 1])


def finish(u, wid, when=None):
    out = _finish(u, wid, when)
    relabel(u["id"])   # a session synced late can change which day of the week the ones after it were
    return out


def _finish(u, wid, when=None):
    """Close a session. `when` (ISO timestamp) is used for sessions recorded offline and synced later."""
    w = one("SELECT * FROM workouts WHERE id=? AND user_id=?", (wid, u["id"]))
    sets = q("SELECT * FROM sets WHERE workout_id=? AND reps>0", (wid,))
    prs = []
    for eid in {s["exercise_id"] for s in sets}:
        ex = one("SELECT * FROM exercises WHERE id=?", (eid,))
        best = max(e1rm(ex, s) for s in sets if s["exercise_id"] == eid)
        prev = best_before(u["id"], ex, wid)
        if prev is not None and best > prev:
            prs.append(ex["name"])
    from datetime import datetime
    from . import ladders
    when = when or datetime.now().isoformat(timespec="seconds")
    before = week(u, date.fromisoformat(when[:10]))["done"]   # sessions already banked in that personal week (0 if this one starts a new week)
    cardio = {e["id"] for e in q("SELECT id FROM exercises WHERE load='cardio'")}   # a block of cardio is worth three sets
    xp = 50 + 10 * len(sets) + 20 * sum(1 for s in sets if s["exercise_id"] in cardio) + 25 * len(prs) + 10 * (w["warm"] or 0) + 10 * (w["cool"] or 0)
    hit = before + 1 == target(u)
    if hit:
        xp += 100
    x("UPDATE workouts SET finished=?, xp=?, summary=? WHERE id=?", (when, xp, json.dumps(dict(prs=prs, week_hit=hit)), wid))
    x("UPDATE users SET xp=xp+? WHERE id=?", (xp, u["id"]))
    moved = ladders.adjust(u, wid)
    if moved:
        x("UPDATE workouts SET summary=? WHERE id=?", (json.dumps(dict(prs=prs, week_hit=hit, moved=moved)), wid))
    for p in q("SELECT * FROM users"):
        nb = check_badges(p)
        if p["id"] == u["id"]:
            new = nb
    return dict(xp=xp, prs=prs, week_hit=hit, badges=new, sets=len(sets), moved=moved)


def nice_day(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
        return "%d %s %d" % (d.day, d.strftime("%b"), d.year)
    except ValueError:
        return str(iso)


def thin(points, keep=90, best=max):
    """A long series cut down to at most `keep` points for drawing: each stretch of time becomes one point (its best, or its last
    when best is None), so ten years of sessions still draw as a readable line. The first and last entries are kept as they are."""
    points = [p for p in points if p[1] is not None]
    if len(points) <= keep:
        return points
    inner, out = points[1:-1], [points[0]]
    step = len(inner) / float(keep - 2)
    for b in range(keep - 2):
        chunk = inner[int(b * step):int((b + 1) * step)]
        if chunk:
            out.append(best(chunk, key=lambda p: p[1]) if best else chunk[-1])
    return out + [points[-1]]


def svg_line(points, unit="", w=340, h=120):
    """points: [(ISO date or label, value)] in time order -> small inline SVG line chart."""
    pts = [(nice_day(l), v) for l, v in points if v is not None]
    if len(pts) < 2:
        return '<p class="muted">Needs at least two entries to draw a trend.</p>'
    vs = [v for _, v in pts]
    lo, hi = min(vs), max(vs)
    span = (hi - lo) or 1
    xy = [(12 + i * (w - 24) / (len(pts) - 1), h - 22 - (v - lo) / span * (h - 44)) for i, (_, v) in enumerate(pts)]
    path = " ".join("%.1f,%.1f" % p for p in xy)
    r = 3 if len(pts) <= 40 else 1.8
    dots = "".join('<circle cx="%.1f" cy="%.1f" r="%s"><title>%s: %s%s</title></circle>' % (px, py, r, l, fmt(v), unit) for (px, py), (l, v) in zip(xy, pts))
    return ('<svg viewBox="0 0 %d %d" class="chart" role="img"><polyline points="%s"/>%s'
            '<text x="12" y="%d">%s</text><text x="%d" y="%d" text-anchor="end">%s</text>'
            '<text x="12" y="12">%s%s</text><text x="%d" y="12" text-anchor="end">%s%s</text></svg>') % (
        w, h, path, dots, h - 4, pts[0][0], w - 12, h - 4, pts[-1][0], fmt(pts[0][1]), unit, w - 12, fmt(pts[-1][1]), unit)


SPANS = [("3m", "3 months", 92), ("1y", "1 year", 366), ("all", "All time", None)]


def since(span):
    """ISO date a chart starts from for a span key ('3m', '1y', 'all'); '' for everything."""
    days = dict((k, d) for k, _, d in SPANS).get(span)
    return (date.today() - timedelta(days=days)).isoformat() if days else ""
