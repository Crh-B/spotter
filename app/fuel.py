"""Daily food targets: calories, protein, fat and carbohydrate, from height, weight, age, sex, how active the day is, and the goal.
They are estimates. The page says so, shows them as ranges, and nudges the calories from the weigh-in trend, which is what actually corrects them."""
from datetime import date, timedelta

from . import engine as eng
from .db import q, one, x

ACTIVITY = {"desk": ("Mostly sitting", "desk job, little walking", 1.2), "light": ("Some movement", "on your feet part of the day, or regular walks", 1.35),
            "feet": ("On your feet", "standing or walking most of the day", 1.5), "physical": ("Physical work", "manual job or very active days", 1.7)}
# goal: (change to calories as a share, protein g per kg, weekly weight change aimed for as % of body weight (low, high), what it is called)
GOALS = {"fat_loss": (-0.20, 2.0, (-0.75, -0.25), "losing fat"), "recomp": (-0.10, 2.0, (-0.4, 0.0), "losing fat while building muscle"),
         "muscle": (0.10, 1.8, (0.1, 0.35), "building muscle"), "fitness": (0.0, 1.4, (-0.15, 0.15), "staying as you are")}
SESSION_KCAL = 250   # a rough figure for one strength session


def trend(uid):
    """Weight change per week over the last four weeks, from a straight line through the weigh-ins. None until there are 3 over at least 14 days."""
    since = (date.today() - timedelta(days=28)).isoformat()
    pts = [(date.fromisoformat(r["date"]).toordinal(), r["weight"]) for r in q("SELECT date, weight FROM metrics WHERE user_id=? AND weight IS NOT NULL AND date>=? ORDER BY date", (uid, since))]
    if len(pts) < 3 or pts[-1][0] - pts[0][0] < 14:
        return None
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    return dict(per_week=7 * sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0.0, n=n, days=pts[-1][0] - pts[0][0])


def report(u):
    last = one("SELECT weight, fat_pct, date FROM metrics WHERE user_id=? AND weight IS NOT NULL ORDER BY date DESC", (u["id"],))
    missing = [w for w, ok in (("your weight (log a weigh-in on the Body page)", last), ("your height", u["height_cm"]), ("your age", u["birth_year"]), ("how active your days are", u["activity"])) if not ok]
    out = dict(missing=missing, activity=ACTIVITY, goal=GOALS.get(u["goal"], GOALS["recomp"])[3])
    if missing:
        return out
    kg, cm, age = last["weight"], u["height_cm"], date.today().year - int(u["birth_year"])
    bmr = 10 * kg + 6.25 * cm - 5 * age + (5 if u["sex"] == "m" else -161)   # Mifflin-St Jeor
    sessions = eng.target(u)
    burn = bmr * ACTIVITY[u["activity"]][2] + sessions * SESSION_KCAL / 7
    shift, protein_per_kg, aim, _ = GOALS.get(u["goal"], GOALS["recomp"])
    bmi = kg / (cm / 100) ** 2
    ref = min(kg, 25 * (cm / 100) ** 2 * 1.1)   # protein is set from a weight near the healthy range, so it is not inflated at a high body weight

    # the weigh-in trend corrects the estimate, at most once a fortnight and never by more than 300 either way
    adj, t, note = u["kcal_adj"] or 0, trend(u["id"]), None
    if t:
        pct = 100 * t["per_week"] / kg
        fresh = not u["kcal_adj_on"] or (date.today() - date.fromisoformat(u["kcal_adj_on"])).days >= 14
        step = -100 if pct > aim[1] + 0.05 else 100 if pct < aim[0] - 0.05 else 0
        if step and fresh and abs(adj + step) <= 300:
            adj += step
            x("UPDATE users SET kcal_adj=?, kcal_adj_on=? WHERE id=?", (adj, date.today().isoformat(), u["id"]))
        way = "up" if t["per_week"] > 0.02 else "down" if t["per_week"] < -0.02 else "flat"
        note = dict(per_week=round(t["per_week"], 2), way=way, n=t["n"], days=t["days"], on_track=step == 0, aim=(round(aim[0] * kg / 100, 2), round(aim[1] * kg / 100, 2)))
    floor = max(bmr * 0.9, 1500 if u["sex"] == "m" else 1200)   # never suggest eating below this
    kcal = max(floor, burn * (1 + shift) + adj)
    kcal = min(kcal, burn + 500) if shift <= 0 else kcal
    protein = protein_per_kg * ref
    fat = max(0.6 * ref, 0.27 * kcal / 9)
    carbs = max(0, (kcal - protein * 4 - fat * 9) / 4)
    r5 = lambda v: int(round(v / 5.0) * 5)
    r50 = lambda v: int(round(v / 50.0) * 50)
    out.update(kg=kg, weighed=last["date"], cm=cm, age=age, bmi=round(bmi, 1), bmi_band="under the usual range" if bmi < 18.5 else "in the usual range" if bmi < 25 else "above the usual range" if bmi < 30 else "well above the usual range",
               bmr=r50(bmr), burn=r50(burn), kcal=r50(kcal), kcal_lo=r50(kcal * 0.95), kcal_hi=r50(kcal * 1.05), adj=adj, trend=note, sessions=sessions, at_floor=kcal <= floor + 1,
               macros=[("Protein", r5(protein), r5(protein * 0.9), r5(protein * 1.1), "Builds and keeps muscle. The one to hit most days.", "chicken, fish, eggs, Greek yoghurt, tofu, beans, lentils"),
                       ("Fat", r5(fat), r5(fat * 0.85), r5(fat * 1.15), "Needed for hormones and for absorbing vitamins. Do not go much below this.", "olive oil, nuts, avocado, oily fish, eggs"),
                       ("Carbohydrate", r5(carbs), r5(carbs * 0.85), r5(carbs * 1.15), "Fuel for training. This is the flexible one: whatever calories are left after protein and fat.", "oats, rice, potatoes, bread, fruit, pasta")],
               share=[round(100 * protein * 4 / kcal), round(100 * fat * 9 / kcal), round(100 * carbs * 4 / kcal)])
    return out
