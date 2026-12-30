"""Variety: blocks that rotate the smaller exercises, one-tap swaps, and what new kit would unlock.
A block is counted in sessions: long enough to do each planned workout four times, however quickly or slowly that happens."""
from datetime import date, datetime
from . import engine as eng
from .db import q, x, one

MAIN = 3            # the first exercises of each day are the main lifts and stay put between blocks
BIG = {s for chains in [eng.CHAIN] + list(eng.PLACE_CHAIN.values()) for k, chain in chains.items() if not k.startswith("core") for s in chain} - {"superman"}   # exercises that can fill a big-lift slot
ROUNDS = 4          # times through every planned workout before the smaller exercises rotate


def primary(ex):
    return ex["muscles"].split(",")[0].strip().lower()


def alternative(u, item, avoid=()):
    """Another usable exercise for the same area, favouring the same muscle and whatever was done least recently."""
    cur = one("SELECT * FROM exercises WHERE id=?", (item["exercise_id"],))
    in_plan = {r["exercise_id"] for r in q("SELECT i.exercise_id FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE d.user_id=?", (u["id"],))}
    in_day = {r["exercise_id"] for r in q("SELECT exercise_id FROM plan_items WHERE day_id=?", (item["day_id"],))}
    last = {r["exercise_id"]: r["f"] for r in q("""SELECT s.exercise_id, MAX(w.finished) f FROM sets s JOIN workouts w ON w.id=s.workout_id
                                                 WHERE w.user_id=? AND w.finished IS NOT NULL GROUP BY s.exercise_id""", (u["id"],))}
    day = one("SELECT bonus, place FROM plan_days WHERE id=?", (item["day_id"],))
    place = "park" if day["bonus"] == 1 else day["place"] or "home"   # a workout only gets what its own place has
    ok = [e for e in eng.usable_exercises(u, place) if e["id"] != cur["id"] and e["id"] not in in_day and e["id"] not in avoid]
    # stay in the same body area where there is a choice (a back extra is replaced by a back exercise), then the same kind of movement
    area = eng.area_of(cur)
    pool = [e for e in ok if eng.area_of(e) == area and e["grp"] == cur["grp"]] or [e for e in ok if eng.area_of(e) == area] or [e for e in ok if e["grp"] == cur["grp"]]
    if not pool:
        return None
    pool.sort(key=lambda e: (primary(e) != primary(cur), e["id"] in in_plan, last.get(e["id"]) or "", e["id"]))
    return pool[0]


def set_cant(u, ex):
    """Take an exercise out of this person's sessions for good (until they say they can do it). Returns what replaced it."""
    if one("SELECT 1 FROM cant WHERE user_id=? AND slug=?", (u["id"], ex["slug"])):
        return []
    x("INSERT OR IGNORE INTO cant VALUES(?,?)", (u["id"], ex["slug"]))
    swapped = []
    for it in q("SELECT i.*, d.bonus FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE d.user_id=? AND i.exercise_id=?", (u["id"], ex["id"])):
        new = shuffle(u, it["id"])
        if new:
            swapped.append(new["name"])
        else:
            x("DELETE FROM plan_items WHERE id=?", (it["id"],))
    return swapped


def shuffle(u, item_id):
    item = one("SELECT i.* FROM plan_items i JOIN plan_days d ON d.id=i.day_id WHERE i.id=? AND d.user_id=?", (item_id, u["id"]))
    new = item and alternative(u, item)
    if new:
        x("UPDATE plan_items SET exercise_id=? WHERE id=?", (new["id"], item_id))
    return new


def block(u):
    start = u["block_started"] or u["created"] or date.today().isoformat()
    days = (date.today() - date.fromisoformat(start[:10])).days
    done = one("SELECT COUNT(*) c FROM workouts WHERE user_id=? AND bonus<>1 AND finished>=?", (u["id"], start))["c"]   # a start with a time counts only sessions after it
    total = ROUNDS * eng.STAGES[u["stage"]]["days"]
    return dict(n=u["block"] or 1, days=days, done=min(done, total), total=total, left=max(0, total - done), ready=done >= total, rounds=ROUNDS)


def next_block(u):
    """Keep the main lifts, swap the rest for something fresh. Returns [(old name, new name)]."""
    changes, used = [], set()
    for d in q("SELECT * FROM plan_days WHERE user_id=? AND bonus=0 ORDER BY place='home' DESC, place, idx", (u["id"],)):
        if d["place"] != "home":
            used = set()   # each place rotates on its own
        rows = q("SELECT i.*, e.slug FROM plan_items i JOIN exercises e ON e.id=i.exercise_id WHERE i.day_id=? ORDER BY i.ord", (d["id"],))
        lead = 0   # the big lifts come first and stay; a workout has fewer than three when an area is on low or none
        while lead < min(MAIN, len(rows)) and rows[lead]["slug"] in BIG:
            lead += 1
        for it in rows[lead:]:
            new = alternative(u, it, avoid=used)
            if new:
                old = one("SELECT name FROM exercises WHERE id=?", (it["exercise_id"],))["name"]
                x("UPDATE plan_items SET exercise_id=? WHERE id=?", (new["id"], it["id"]))
                used.add(new["id"])
                if d["place"] == "home":
                    changes.append((d["name"], old, new["name"]))
    x("UPDATE users SET block=COALESCE(block,1)+1, block_started=?, xp=xp+150 WHERE id=?", (datetime.now().isoformat(timespec="seconds"), u["id"]))
    return changes


def usable_slugs(u, gear=None, kinds=None):
    gear = eng.have_gear() if gear is None else gear
    kinds = eng.bar_kinds() if kinds is None else kinds
    return {e["slug"]: e["name"] for e in q("SELECT * FROM exercises ORDER BY id") if eng.usable(e, u, gear, kinds)}


def wishlist(u):
    """Kit you do not have, with the exercises each item would add."""
    gear, kinds = eng.have_gear(), eng.bar_kinds()
    have = usable_slugs(u, gear, kinds)
    out = []
    ideas = [("kettlebell", "A kettlebell", "Tap the Kettlebells tile on this page and add its weight.", gear, kinds | {"kettlebell"}),
             ("bands", "Resistance bands", "Tap its tile on this page.", gear | {"bands"}, kinds),
             ("pullup_bar", "A pull-up bar", "Tap its tile on this page, at home or at the park.", gear | {"pullup_bar"}, kinds),
             ("dip_bars", "Dip bars", "Tap its tile on this page, at home or at the park.", gear | {"dip_bars"}, kinds),
             ("bench", "An adjustable bench", "Tap the Bench tile on this page.", gear | {"bench", "bench_incline"}, kinds),
             ("rack", "A rack", "Tap the Rack tile on this page.", gear | {"rack"}, kinds)]
    for key, name, how, g2, k2 in ideas:
        if key in gear or key in kinds:
            continue
        gain = [n for s, n in usable_slugs(u, g2, k2).items() if s not in have]
        if gain:
            out.append(dict(name=name, how=how, gain=gain))
    notes = []
    if "safeties" not in gear and "rack" in gear:
        notes.append(("Rack safety bars", "No new exercises, but bench and squat sets could then be pushed closer to your limit. Tick it once they are set up and tested."))
    plates = {p["weight"] for p in q("SELECT weight FROM plates")}
    if 10 not in plates and plates:
        notes.append(("A pair of 10 kg plates", "No new exercises, but more barbell weights to choose from and smaller jumps between them."))
    return out, notes
