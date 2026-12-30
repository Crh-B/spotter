"""Difficulty ladders for bodyweight moves: each person sits on their own rung and moves up or down it."""
from .db import q, x, one

# slug: (default rung, [(name, how, diagram slug)]) from easiest to hardest. how=None means "use the exercise's own text".
L = {
 "pushup": (3, [
    ("Wall push-up", "Stand an arm's length from a wall, hands on it at chest height. Bend your elbows to bring your chest to the wall, body in one straight line, then push back.", "pushup_wall"),
    ("Push-up, hands on the bench", "Hands on the bench, feet on the floor, body in one straight line. Lower your chest to the bench and press up.", "pushup_bench"),
    ("Knee push-up", "Knees on the mat, hands just wider than shoulders, straight line from knees to head. Lower your chest to the floor and press up.", "pushup_knee"),
    ("Push-up", None, "pushup"),
    ("Feet-raised push-up", "Feet on the bench, hands on the floor. Lower your chest to the floor and press up, keeping hips level.", "pushup_feet")]),
 "diamond_pushup": (2, [
    ("Close-hand push-up, hands on the bench", "Hands close together on the bench, elbows brushing your ribs. Lower your chest to your hands and press up.", "pushup_bench"),
    ("Close-hand knee push-up", "Knees on the mat, hands close together under your chest. Lower and press up with elbows tucked in.", "pushup_knee"),
    ("Close-hand push-up", None, "pushup"),
    ("Close-hand push-up, feet raised", "Feet on the bench, hands close together. Lower and press up with elbows tucked in.", "pushup_feet")]),
 "pike_pushup": (1, [
    ("Pike push-up, hands on the bench", "Hands on the bench, hips high in an upside-down V. Bend your elbows to lower your head towards the bench, press back up.", "pike_bench"),
    ("Pike push-up", None, "pike_pushup"),
    ("Pike push-up, feet on the bench", "Feet on the bench, hips high. Lower the top of your head towards the floor and press up.", "pike_feet")]),
 "bw_squat": (1, [
    ("Sit to stand from the bench", "Stand in front of the bench. Sit back until you touch it lightly, then stand up without using your hands.", "squat_bench"),
    ("Bodyweight squat", None, "bw_squat"),
    ("Slow squat", "Take 3 seconds to lower, pause for a second at the bottom, then stand.", "bw_squat")]),
 "plank": (1, [
    ("Knee plank", "On your forearms and knees, straight line from knees to head, glutes and abs tight. Log seconds held.", "plank_knee"),
    ("Plank", None, "plank"),
    ("Plank, one foot lifted", "Hold a plank with one foot an inch off the floor. Swap feet halfway. Log seconds held.", "plank_lift")]),
 "side_plank": (1, [
    ("Knee side plank", "On one elbow with knees bent and stacked, hips lifted so knees, hips and shoulders line up. Log seconds held per side.", "side_plank_knee"),
    ("Side plank", None, "side_plank"),
    ("Side plank, top leg raised", "Hold a side plank and lift the top leg. Log seconds held per side.", "side_plank_leg")]),
 "glute_bridge": (0, [
    ("Glute bridge", None, "glute_bridge"),
    ("Single-leg glute bridge", "One foot on the floor, the other leg straight out. Drive through the heel to lift the hips. All reps one side, then switch.", "glute_bridge_single")]),
 "leg_raise": (1, [
    ("Bent-knee leg raise", "On your back, knees bent. Bring your knees up over your hips, then lower your feet slowly without letting your back arch.", "leg_raise_bent"),
    ("Lying leg raise", None, "leg_raise")]),
 "dead_bug": (1, [
    ("Dead bug, legs only", "On your back, hands by your sides, knees over hips. Slowly straighten one leg towards the floor, bring it back, switch. Count reps per side.", "dead_bug_legs"),
    ("Dead bug", None, "dead_bug"),
    ("Dead bug with a light plate", "As a normal dead bug, holding a 1.25 or 2.5 kg plate in both hands above your chest.", "dead_bug_plate")]),
 "hollow_hold": (1, [
    ("Hollow hold, knees bent", "On your back, lower back pressed into the mat, knees bent over hips, shoulders just off the floor. Log seconds held.", "hollow_knee"),
    ("Hollow hold", None, "hollow_hold")]),
 "pullup": (2, [
    ("Hanging shoulder shrug", "For when a pull-up is a long way off. Hang from the bar with straight arms. Without bending your elbows, pull your shoulders down away from your ears so your body rises a few centimetres, pause, relax. Each one is a rep. Keep your feet on a step or the ground if hanging is too much.", "pullup"),
    ("Slow lowering from the top", "Jump or step up so your chin is over the bar, then lower yourself as slowly as you can. Each lowering is one rep.", "pullup"),
    ("Pull-up", None, "pullup"),
    ("Pull-up with a pause", "Pull your chest to the bar, hold for 2 seconds at the top, lower all the way.", "pullup")]),
 "dips": (2, [
    ("Support shrug on the bars", "For when a dip is a long way off. Hold yourself on straight arms, or keep your toes on the ground to take some weight. Let your shoulders rise towards your ears, then press them down hard, pause, repeat. Each one is a rep.", "dips"),
    ("Slow lowering dips", "Jump up to straight arms, then lower yourself as slowly as you can. Step down and repeat.", "dips"),
    ("Dips", None, "dips"),
    ("Slow dips", "Take 3 seconds to lower on every rep.", "dips")]),
 "calf_raise": (0, [
    ("Calf raise", None, "calf_raise"),
    ("Single-leg calf raise", "One leg at a time, holding the rack for balance. All reps one side, then switch.", "calf_raise_single")]),
}


def clamp(slug, n):
    return max(0, min(len(L[slug][1]) - 1, int(n)))


def level(uid, slug):
    if slug not in L:
        return None
    r = one("SELECT level FROM user_levels WHERE user_id=? AND slug=?", (uid, slug))
    if r:
        return clamp(slug, r["level"])
    return guess(uid, slug)[0] if slug in BODYWEIGHT_TEST else L[slug][0]


# Moves where you lift your whole body with your arms. Until someone has chosen a rung, the starting one is judged from their
# body weight against what they lift in the nearest weighted exercise: (those exercises, share of body weight for the full move, for slow lowering).
BODYWEIGHT_TEST = {"pullup": (("bb_row", "chest_row", "db_row", "band_pulldown"), 0.9, 0.5), "dips": (("bench_press", "db_bench", "close_grip_bench"), 1.0, 0.6)}


def guess(uid, slug):
    """(starting rung, why) for pull-ups or dips when the person has not set one."""
    lifts, full, part = BODYWEIGHT_TEST[slug]
    bw = one("SELECT weight FROM metrics WHERE user_id=? AND weight IS NOT NULL ORDER BY date DESC", (uid,))
    best = 0.0
    for s in q("""SELECT s.weight, s.reps, e.load, e.per_side FROM sets s JOIN workouts w ON w.id=s.workout_id JOIN exercises e ON e.id=s.exercise_id
                  WHERE w.user_id=? AND w.finished IS NOT NULL AND s.reps>0 AND e.slug IN (%s)""" % ",".join("?" * len(lifts)), (uid,) + lifts):
        kg = (s["weight"] or 0) * (2 if s["load"] == "db2" or s["per_side"] == 2 else 1)   # a pair of dumbbells, or one arm at a time, is half the job
        best = max(best, kg * (1 + s["reps"] / 30))
    move = "pull-up" if slug == "pullup" else "dip"
    if not bw or not best:
        return 0, "A full %s means lifting your whole body weight with your arms, which very few people can do at first. This is the first step towards it. Press Too easy if it is." % move
    ratio = best / bw["weight"]
    lv = 2 if ratio >= full else 1 if ratio >= part else 0
    return lv, "A full %s means lifting your whole body weight, about %d kg. Your best %s works out at about %d kg, so this is the sensible place to start. Press Too easy or Too hard to change it." % (
        move, round(bw["weight"]), "row" if slug == "pullup" else "press", round(best))


def migrate():
    """Pull-ups and dips each gained an easier first rung, so rungs chosen before then move up one to stay the same exercise."""
    if one("SELECT 1 FROM kv WHERE k='ladder_shift_1'"):
        return
    for slug in BODYWEIGHT_TEST:
        x("UPDATE user_levels SET level=level+1 WHERE slug=?", (slug,))
        x("UPDATE sets SET lvl=lvl+1 WHERE lvl IS NOT NULL AND exercise_id IN (SELECT id FROM exercises WHERE slug=?)", (slug,))
        x("UPDATE sets SET lvl=2 WHERE lvl IS NULL AND exercise_id IN (SELECT id FROM exercises WHERE slug=?)", (slug,))
    x("INSERT OR REPLACE INTO kv VALUES('ladder_shift_1','1')")


def set_level(uid, slug, n):
    if slug in L:
        x("INSERT OR REPLACE INTO user_levels(user_id,slug,level) VALUES(?,?,?)", (uid, slug, clamp(slug, n)))


def levels(uid):
    return {s: level(uid, s) for s in L}


def info(uid, ex, offset=0):
    """Everything a page needs to show one exercise at this person's rung. None if the exercise has no ladder."""
    slug = ex["slug"]
    if slug not in L:
        return None
    lv = level(uid, slug)
    steps = [dict(name=n, how=h or ex["cues"], slug=d) for n, h, d in L[slug][1]]
    note = None
    if slug in BODYWEIGHT_TEST and not one("SELECT 1 FROM user_levels WHERE user_id=? AND slug=?", (uid, slug)):
        note = guess(uid, slug)[1]
    return dict(slug=slug, level=lv, offset=offset, steps=steps, shown=max(0, min(len(steps) - 1, lv + offset)), name=steps[lv]["name"], note=note)


def name(uid, ex):
    i = info(uid, ex)
    return i["name"] if i else ex["name"]


def adjust(u, wid):
    """After a session: step down a rung if a move was too hard, up if it was comfortably done. Returns [(name, 'easier'|'harder', new name)]."""
    out = []
    for r in q("SELECT DISTINCT e.* FROM sets s JOIN exercises e ON e.id=s.exercise_id WHERE s.workout_id=? AND s.reps>0", (wid,)):
        if r["slug"] not in L:
            continue
        lv = level(u["id"], r["slug"])
        sets = [s for s in q("SELECT * FROM sets WHERE workout_id=? AND exercise_id=? AND reps>0 ORDER BY set_no", (wid, r["id"]))
                if (s["lvl"] if s["lvl"] is not None else L[r["slug"]][0]) == lv]
        if not sets:
            continue
        reps = [s["reps"] for s in sets]
        rirs = [s["rir"] for s in sets if s["rir"] is not None]
        new = lv
        if reps[0] < r["lo"] and lv > 0:
            new = lv - 1
        elif min(reps) >= r["hi"] and (not rirs or sum(rirs) / len(rirs) >= 1) and lv < len(L[r["slug"]][1]) - 1:
            new = lv + 1
        if new != lv:
            set_level(u["id"], r["slug"], new)
            out.append((L[r["slug"]][1][lv][0], "easier" if new < lv else "harder", L[r["slug"]][1][new][0]))
    return out
