"""Warm-up, cool-down and warm-up sets, picked to match what is in the session."""
import re
from .engine import loads, snap, fmt

# key: (name, dose, how, diagram slug or "")
M = {
 "w_march": ("March or jog on the spot", "1 minute", "Get slightly warm and a little out of breath. Knees up, arms swinging.", "w_march"),
 "w_armcircle": ("Arm circles", "10 each way", "Arms straight, big slow circles forwards then backwards.", "w_armcircle"),
 "w_catcow": ("Cat-cow", "8 slow", "On the mat on hands and knees. Round your back up to the ceiling, then let your chest drop and look up.", "w_catcow"),
 "w_legswing": ("Leg swings", "10 each leg", "Hold the rack for balance. Swing one leg forward and back, a little higher each time.", "w_legswing"),
 "w_bwsquat": ("Slow bodyweight squats", "8", "No weight. Three seconds down, pause, stand. This rehearses the squat before loading it.", "bw_squat"),
 "w_pushup": ("Easy push-ups, hands on the bench", "8", "Hands on the bench to make them easy. Warms up chest, shoulders and elbows.", "pushup_bench"),
 "w_roller": ("Upper-back extension over the roller", "6 slow", "Roller across your upper back, hands behind your head, hips on the floor. Lean back over it, then curl up. Keep it between the shoulder blades, never the lower back.", "w_roller"),
 "s_child": ("Child's pose", "30 seconds", "Kneel on the mat, sit back on your heels and walk your hands forward. Stretches the back and lats.", "s_child"),
 "s_chest": ("Doorway chest stretch", "30 seconds each side", "Forearm on a door frame, elbow at shoulder height. Step through and turn your chest away.", "s_chest"),
 "s_shoulder": ("Cross-body shoulder stretch", "30 seconds each side", "Pull one straight arm across your chest with the other hand. Keep the shoulder down.", "s_shoulder"),
 "s_triceps": ("Overhead triceps stretch", "30 seconds each side", "Elbow up by your ear, hand down between the shoulder blades. Gently press the elbow back with the other hand.", "s_triceps"),
 "s_hipflexor": ("Kneeling hip flexor stretch", "30 seconds each side", "One knee on the mat, other foot forward. Squeeze the glute on the kneeling side and push the hips forward.", "s_hipflexor"),
 "s_quad": ("Standing quad stretch", "30 seconds each side", "Hold the rack with one hand. With the other, pull one heel to your backside, knees close together, hips pushed forward.", "s_quad"),
 "s_hamstring": ("Seated hamstring stretch", "30 seconds", "Sit on the mat with legs straight. Hinge forward from the hips with a long back and reach for your feet.", "s_hamstring"),
 "s_glute": ("Lying glute stretch", "30 seconds each side", "On your back. Hug one knee towards the opposite shoulder, other leg long.", "s_glute"),
 "s_cobra": ("Cobra", "30 seconds", "Face down on the mat, hands under shoulders. Press your chest up and leave your hips down. Stretches the abs.", "s_cobra"),
 "r_upperback": ("Foam roll: upper back", "45 seconds", "Roller across the upper back, hands behind your head, hips lifted. Roll slowly from mid-back to the top of the shoulder blades. Never the lower back or neck.", "r_upperback"),
 "r_quads": ("Foam roll: quads", "45 seconds", "Face down on your forearms, roller under the thighs. Roll slowly from hip to just above the knee. With a short roller, do one leg at a time.", "r_quads"),
 "r_glutes": ("Foam roll: glutes", "30 seconds each side", "Sit on the roller, cross one ankle over the other knee and lean onto that side. Small slow rolls.", "r_glutes"),
 "r_calves": ("Foam roll: calves", "30 seconds each side", "Sit with the roller under one calf, hands behind you. Roll ankle to knee. Cross the other leg on top for more pressure.", "r_calves"),
 # --- before anything else
 "w_water": ("Drink some water", "a glass", "Have a glass of water now and put a bottle within reach. Take a few sips between exercises: you will lift better and feel better afterwards.", None),
 "w_weigh": ("Weigh in", "if it is a weigh-in day", "Step on the scale now, before you warm up, so every reading is taken at the same point in a session. Once or twice a week is plenty. Your session stays open while you log it.", None),
 # --- the park's machines, used to warm up for a Park session
 "w_machine": ("Easy cardio machine", "3 minutes", "Treadmill, bike, cross-trainer or rower at an easy pace, until you feel warm and are breathing a little harder.", None),
 "w_runner": ("Free Runner", "3 minutes", "Stride at an easy pace on the park's cross-trainer, pushing and pulling the handles, until you feel warm.", None),
 "w_armbike": ("Arm bike", "1 minute each way", "Turn the handles in smooth circles, a minute forwards then a minute backwards. Wakes up the shoulders before pull-ups and dips.", None),
 "w_spinner": ("Tai chi spinner", "30 seconds each arm", "Slow, full circles of the wheel with one hand, then the other. Let the shoulder and upper back loosen.", None),
 # --- more warm-up moves
 "w_starjump": ("Star jumps", "1 minute", "Jump your feet wide as your arms go overhead, then back together. Easy pace: it is only to get warm. Step it side to side instead if jumping is not for you.", "w_starjump"),
 "w_buttkick": ("Heel flicks on the spot", "1 minute", "Jog on the spot, bringing each heel up towards your backside. Stay light on your feet.", "w_buttkick"),
 "w_armhug": ("Arm swings", "10", "Arms out wide, then swing them across your chest in a loose hug, swapping which arm is on top each time. Open the chest fully on the way back.", "w_armhug"),
 "w_goodmorning": ("Good mornings", "8 slow", "Hands behind your head, knees soft. Push your hips back and tip forward with a flat back until your hamstrings feel tight, then stand.", "w_goodmorning"),
 "w_birddog": ("Bird dog", "6 each side", "On hands and knees. Reach the opposite arm and leg out long, pause, return. Keep your hips level.", "bird_dog"),
 "w_lunge": ("Reverse lunges, no weight", "6 each leg", "Hands on hips. Step one foot back and lower the back knee towards the floor, then stand. Easy and controlled.", "w_lunge"),
 "w_bridge": ("Glute bridges", "10", "On your back, knees bent. Lift your hips until knees, hips and shoulders line up, squeeze, lower. Wakes up the glutes before leg work.", "glute_bridge"),
 "w_ylift": ("Floor Y-lifts", "8 slow", "Face down on the mat, arms out in a Y, thumbs up. Lift your chest and arms a little, squeeze the shoulder blades, lower. Feet stay down.", "w_ylift"),
 # --- more stretches and roller work
 "s_dog": ("Downward dog", "30 seconds", "Hands and feet on the mat, hips high in an upside-down V. Press your chest towards your thighs and your heels towards the floor. Bend the knees if the hamstrings are tight.", "s_dog"),
 "s_knees": ("Knees to chest", "30 seconds", "On your back. Hug both knees in to your chest and let the lower back relax into the mat.", "s_knees"),
 "s_chestback": ("Hands-behind-back chest stretch", "30 seconds", "Standing tall, clasp your hands behind you. Lift them away from your body and open the chest. Stretches the chest, front shoulders and biceps.", "s_chestback"),
 "s_lat": ("Lat stretch on the rack", "30 seconds", "Hold a rack upright at about hip height with both hands. Sit your hips back and let your chest sink between your arms until you feel it down your sides.", "s_lat"),
 "s_prayer": ("Bench prayer stretch", "30 seconds", "Kneel in front of the bench with your hands or elbows on it. Sink your chest towards the floor. Stretches the triceps, lats and upper back.", "s_prayer"),
 "s_calf": ("Calf stretch on a wall", "30 seconds each side", "Hands on a wall, one foot back with the leg straight and the heel down. Lean in until the back calf pulls.", "s_calf"),
 "s_fold": ("Standing forward fold", "30 seconds", "Knees soft. Fold forward from the hips, hold your elbows and let your head and arms hang. Do not bounce.", "s_fold"),
 "s_sphinx": ("Sphinx", "30 seconds", "Face down, propped on your forearms with elbows under shoulders, hips on the mat. A gentler version of the cobra.", "s_sphinx"),
 "r_hamstrings": ("Foam roll: hamstrings", "45 seconds", "Sit with the roller under the backs of your thighs, hands behind you taking some weight. Roll slowly from backside to just above the knee.", "r_hamstrings"),
}
LOWER, PRESS, UPPER = {"squat", "legs", "hinge"}, {"push", "chest", "vpush"}, {"push", "chest", "vpush", "pull", "arms", "shoulders"}


def secs(dose):
    m = re.match(r"(\d+) (second|minute)", dose)
    return int(m.group(1)) * (60 if m.group(2) == "minute" else 1) if m else 0


# Warm-up and cool-down moves that are leg work or done on your feet. Left out for anyone who has switched legs off.
LEGS = {"w_machine", "w_march", "w_legswing", "w_bwsquat", "w_starjump", "w_buttkick", "w_goodmorning", "w_lunge", "w_bridge", "w_runner",
        "s_hipflexor", "s_quad", "s_hamstring", "s_glute", "s_calf", "s_fold", "s_dog", "r_quads", "r_glutes", "r_calves", "r_hamstrings"}


def without_legs(items):
    return [i for i in items if i["key"] not in LEGS]


def eng_gear():
    from . import engine
    return engine.have_gear()


def items(keys):
    if "roller" not in eng_gear():   # no foam roller in the house: leave its moves out
        keys = [k for k in keys if not (k.startswith("r_") or k == "w_roller")]
    return [dict(key=k, name=M[k][0], dose=M[k][1], how=M[k][2], slug=M[k][3], secs=secs(M[k][1]), sides=2 if "each side" in M[k][1] else 1) for k in keys]


def turn(pool, n, k=1):
    """k items from pool, starting from a different place each session."""
    return [pool[(n + i) % len(pool)] for i in range(min(k, len(pool)))]


def warmup(groups, n=0, legs=2, park=None):
    """About five minutes, matched to the session. n counts sessions (a day number), so the mix changes each time.
    legs: how many leg exercises the session has. With only one, the leg share of the warm-up is one move, not two."""
    park = park or set()   # at the park, its machines do the first part of the warm-up
    gym, park = ("gym" in park and park), (set() if "gym" in park else park)   # a gym has mats and room like home, plus machines to get warm on
    first = [k for k in ("gym_treadmill", "gym_bike", "gym_xtrainer", "gym_rower") if gym and k in gym]
    keys = ["w_water"] + ([] if park or gym else ["w_weigh"]) + (["w_runner"] if "park_runner" in park else ["w_machine"] if first else turn(["w_march", "w_starjump", "w_buttkick"], n)) \
        + (["w_armbike"] if "park_armbike" in park else []) + (["w_spinner"] if "park_spinner" in park else turn(["w_armcircle", "w_armhug"], n)) \
        + ([] if park else turn(["w_catcow", "w_goodmorning", "w_birddog"], n))
    if groups & LOWER:
        if legs > 1:
            keys += turn(["w_legswing", "w_lunge", "w_bridge"], n)
        keys += ["w_bwsquat"] if groups & {"squat", "legs"} else turn(["w_bridge", "w_legswing", "w_goodmorning"], n)   # rehearse the squat before squatting
    if groups & UPPER:
        keys += [] if park else turn(["w_roller", "w_ylift"], n)   # no roller or mat at the park
    if groups & PRESS:
        keys += ["w_pushup"]   # always: it rehearses the pressing to come
    return items(list(dict.fromkeys(keys)))


def cooldown(groups, n=0, legs=2, park=None):
    if park and "gym" in park:
        park = None   # mats and space, as at home
    if park:   # no mat, bench or roller at the park: standing stretches only, using any upright post where the text says rack or wall
        keys = ["s_fold"] + (["s_lat"] if groups & UPPER else []) + (turn(["s_chestback", "s_shoulder"], n) if groups & PRESS else []) \
            + (["s_triceps"] if groups & {"arms", "push", "vpush"} else []) + (["s_quad", "s_calf"] if groups & LOWER else [])
        return items(list(dict.fromkeys(keys)))
    keys = turn(["s_child", "s_dog", "s_knees"], n)
    if legs <= 1:   # one leg exercise: one stretch and one roller for the legs, the one that matches it
        lower = ["s_hamstring", "s_fold"] if "hinge" in groups else ["s_quad", "s_hipflexor"]
        roll = ["r_hamstrings", "r_glutes"] if "hinge" in groups else ["r_quads", "r_glutes"]
        pick = [({"push", "chest"}, ["s_chest", "s_chestback"]), ({"vpush", "shoulders"}, ["s_shoulder", "s_lat"]), ({"arms"}, ["s_triceps", "s_prayer"]),
                ({"pull"}, ["s_lat", "s_prayer"]), (LOWER, lower), ({"core"}, ["s_cobra", "s_sphinx"])]
        keys += [turn(pool, n)[0] for g, pool in pick if groups & g][:6]
        if groups & UPPER:
            keys.append("r_upperback")
        if groups & LOWER:
            keys += turn(roll, n)
        return items(list(dict.fromkeys(keys)))
    pick = [({"push", "chest"}, ["s_chest", "s_chestback"]), ({"vpush", "shoulders"}, ["s_shoulder", "s_lat"]), ({"arms"}, ["s_triceps", "s_prayer"]),
            ({"squat", "legs"}, ["s_hipflexor"]), ({"squat", "legs"}, ["s_quad", "s_calf"]), ({"hinge"}, ["s_hamstring", "s_fold"]),
            ({"squat", "hinge"}, ["s_glute", "s_knees"]), ({"core"}, ["s_cobra", "s_sphinx"])]
    keys += [turn(pool, n)[0] for g, pool in pick if groups & g][:6]
    if groups & UPPER:
        keys.append("r_upperback")
    if groups & LOWER:
        keys += turn(["r_quads", "r_glutes", "r_hamstrings", "r_calves"], n, 2)
    return items(list(dict.fromkeys(keys)))


def ramp(ex, kg, place="home"):
    """Lighter build-up sets before the first working set of a barbell lift."""
    if ex["load"] != "barbell" or ex["grp"] not in ("squat", "hinge", "push", "vpush", "pull") or not kg:
        return []
    opts = loads("barbell", "rack" in ex["needs"], place)
    if not opts:
        return []
    out, seen = [], set()
    for frac, reps in ((0, 8), (0.5, 5), (0.75, 3)):
        w = max(snap(opts, kg * frac), opts[0]["kg"])
        if w < kg - 0.01 and w not in seen:
            seen.add(w)
            out.append("%s kg x %d" % (fmt(w), reps))
    return out
