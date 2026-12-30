"""Animated stick-figure diagrams for every exercise, stretch and roller move, drawn as inline SVG.
Each move is two poses; the figure is animated between them (SMIL, so no image files, no JS, no CDN).
Side-view poses are absolute limb angles in degrees: 0 = pointing right, 90 = up, 180 = left, 270 = down.
The figure faces right. Limbs ending in 2 are the far-side arm/leg, drawn dimmer."""
import math
from functools import lru_cache

LEN = dict(torso=34, thigh=27, shin=27, uarm=19, farm=19, foot=8)
W, GROUND, H = 220, 146, 172
FLOOR = GROUND - 4          # where the centre of a limb sits when it rests on the floor
ROLLER_R = 5                # foam roller, to scale with the figure (13 cm across)
ROLLER_Y = GROUND - ROLLER_R - 1.75
BODY, FAR, KIT, FRAME, TXT, BG = "#e8ecf1", "#6b7686", "#7ee081", "#4a5464", "#8d98a8", "#161a20"
ANGLES = ("torso", "head", "thigh", "shin", "foot", "uarm", "farm", "thigh2", "shin2", "foot2", "uarm2", "farm2")
HOLD, MOVE, STEPS = 0.8, 1.3, 11


def vec(a, l):
    r = math.radians(a)
    return (l * math.cos(r), -l * math.sin(r))


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def joints(p):
    """Joint positions with the hip at the origin."""
    j = {"hip": (0, 0)}
    j["sh"] = vec(p["torso"], LEN["torso"])
    j["head"] = add(j["sh"], vec(p["head"], 12))
    for s in ("", "2"):
        if "thigh" + s in p:
            j["knee" + s] = add(j["hip"], vec(p["thigh" + s], LEN["thigh"]))
            j["ankle" + s] = add(j["knee" + s], vec(p["shin" + s], LEN["shin"]))
            if p.get("foot" + s) is not None:
                j["toe" + s] = add(j["ankle" + s], vec(p["foot" + s], LEN["foot"]))
        if "uarm" + s in p:
            j["elbow" + s] = add(j["sh"], vec(p["uarm" + s], LEN["uarm"]))
            j["hand" + s] = add(j["elbow" + s], vec(p["farm" + s], LEN["farm"]))
    return j


def ln(a, b, col=BODY, w=4):
    return dict(tag="line", a=dict(x1=a[0], y1=a[1], x2=b[0], y2=b[1]), s='stroke="%s" stroke-width="%s"' % (col, w))


def circ(c, r, fill, stroke=None, sw=0):
    return dict(tag="circle", a=dict(cx=c[0], cy=c[1]), s='r="%s" fill="%s"' % (r, fill) + (' stroke="%s" stroke-width="%s"' % (stroke, sw) if stroke else ""))


def limb(j, names, col, w=4):
    return [ln(j[a], j[b], col, w) for a, b in zip(names, names[1:]) if a in j and b in j]


def plate(c):
    return [circ(c, 8, "#12151a", KIT, 3), circ(c, 1.8, KIT)]


def spot(spec, j, j0):
    if isinstance(spec, str):
        return j[spec]
    if len(spec) == 4:   # x from one joint, y from another: (joint, dx, joint, dy)
        return (j0[spec[0]][0] + spec[1], j0[spec[2]][1] + spec[3])
    return (j0[spec[0]][0] + spec[1], j0[spec[0]][1] + spec[2])


def side_prims(p, j, j0=None):
    o = []
    o += limb(j, ["hip", "knee2", "ankle2", "toe2"], FAR, 5.5) + limb(j, ["sh", "elbow2", "hand2"], FAR, 4.5)
    if p.get("db") == 2 and "hand2" in j:
        o.append(circ(j["hand2"], 4.5, KIT))
    o += limb(j, ["hip", "knee", "ankle", "toe"], BG, 9) + limb(j, ["hip", "knee", "ankle", "toe"], BODY, 6)
    mid = ((j["hip"][0] + j["sh"][0]) / 2, (j["hip"][1] + j["sh"][1]) / 2)
    n = vec(p["torso"] + 90, p.get("arch", 0) * 2)   # arch bends the spine: + rounds the back, - lets it dip
    d = "M%.1f %.1f Q%.1f %.1f %.1f %.1f" % (j["hip"][0], j["hip"][1], mid[0] + n[0], mid[1] + n[1], j["sh"][0], j["sh"][1])
    o.append(dict(tag="path", a=dict(d=d), s='fill="none" stroke="%s" stroke-width="12"' % BG))
    o.append(dict(tag="path", a=dict(d=d), s='fill="none" stroke="%s" stroke-width="9"' % BODY))
    o.append(circ(j["head"], 7, BODY, BG, 1.5))
    if p.get("bar") == "back":
        o += plate(add(j["sh"], (-3, 1)))
    if p.get("bar") == "hip":
        o += plate(add(j["hip"], (2, -8)))
    o += limb(j, ["sh", "elbow", "hand"], BG, 8.5) + limb(j, ["sh", "elbow", "hand"], BODY, 5)
    if p.get("bar") == "hand":
        o += plate(j["hand"])
    if p.get("db") in ("perp", "along"):   # a dumbbell seen side-on: two ends and a handle, across the forearm (palm facing in) or in line with it (held by one end)
        fx, fy = j["hand"][0] - j["elbow"][0], j["hand"][1] - j["elbow"][1]
        fl = math.hypot(fx, fy) or 1
        ux, uy = (fx / fl, fy / fl) if p["db"] == "along" else (-fy / fl, fx / fl)
        c = add(j["hand"], (ux * 5, uy * 5)) if p["db"] == "along" else j["hand"]
        e1, e2 = (c[0] - ux * 6, c[1] - uy * 6), (c[0] + ux * 6, c[1] + uy * 6)
        o += [ln(e1, e2, BG, 5), ln(e1, e2, KIT, 2.5), circ(e1, 3.6, KIT, BG, 1), circ(e2, 3.6, KIT, BG, 1)]
    elif p.get("db"):
        o.append(circ(j["hand"], 4.5, KIT, BG, 1))
    if p.get("kb"):
        o += [circ(add(j["hand"], (0, 5)), 6.5, KIT, BG, 1)]
    if p.get("headfront"):   # hands behind the head: the head is drawn over them
        o.append(circ(j["head"], 7, BODY, BG, 1.5))
    if p.get("band"):   # a resistance band between two points; a (joint, dx, dy) end stays where it was in the first frame
        o.append(ln(spot(p["band"][0], j, j0 or j), spot(p["band"][1], j, j0 or j), KIT, 1.8))
    return o


def side_props(p, j, jend):
    """Things that do not move: bench, roller, bars. j = first frame, jend = last frame."""
    o, b = [], p.get("bench")
    if b == "flat":
        x1, x2, y = j["sh"][0] - 18, j["hip"][0] + 6, j["hip"][1] + 4
        o += [ln((x1, y + 2), (x2, y + 2), FRAME, 5), ln((x1 + 6, y + 4), (x1 + 6, GROUND), FRAME, 3), ln((x2 - 6, y + 4), (x2 - 6, GROUND), FRAME, 3)]
    elif b == "back":
        back, along = vec(p["torso"] + 90, 5), vec(p["torso"], 1)
        a = add(add(j["hip"], back), (-along[0] * 2, -along[1] * 2))
        c = add(add(j["sh"], back), (along[0] * 9, along[1] * 9))
        y = j["hip"][1] + 5
        o += [ln(a, c, FRAME, 5), ln((a[0], y), (j["hip"][0] + 20, y), FRAME, 5), ln((j["hip"][0] + 6, y + 2), (j["hip"][0] + 6, GROUND), FRAME, 3)]
    elif b == "hands":   # bench under the hands
        x1, x2, y = j["hand"][0] - 14, j["hand"][0] + 16, j["hand"][1] + 3
        o += [ln((x1, y), (x2, y), FRAME, 5), ln((x1 + 5, y + 2), (x1 + 5, GROUND), FRAME, 3), ln((x2 - 5, y + 2), (x2 - 5, GROUND), FRAME, 3)]
    elif b == "feet":    # bench under the feet
        x1, x2, y = j["toe"][0] - 16, j["toe"][0] + 14, j["toe"][1] + 3
        o += [ln((x1, y), (x2, y), FRAME, 5), ln((x1 + 5, y + 2), (x1 + 5, GROUND), FRAME, 3), ln((x2 - 5, y + 2), (x2 - 5, GROUND), FRAME, 3)]
    elif b == "seat":    # bench to sit back onto
        x1, x2, y = jend["hip"][0] - 18, jend["hip"][0] + 8, jend["hip"][1] + 5
        o += [ln((x1, y), (x2, y), FRAME, 5), ln((x1 + 5, y + 2), (x1 + 5, GROUND), FRAME, 3), ln((x2 - 5, y + 2), (x2 - 5, GROUND), FRAME, 3)]
    elif b == "prop":
        x1, x2, y = j["hand2"][0] - 34, j["hand2"][0] + 8, j["hand2"][1] + 3
        o += [ln((x1, y), (x2, y), FRAME, 5), ln((x1 + 5, y + 2), (x1 + 5, GROUND), FRAME, 3), ln((x2 - 5, y + 2), (x2 - 5, GROUND), FRAME, 3)]
    if p.get("roller"):
        ja, jb, t = p["roller"]
        rx = sum(q[ja][0] + (q[jb][0] - q[ja][0]) * t for q in (j, jend)) / 2
        o.append(circ((rx, ROLLER_Y), ROLLER_R, "#12301a", KIT, 2.5))
    h = j["hand"] if "hand" in j else (0, 0)
    if p.get("rig") == "dip":
        o += [ln((h[0] - 20, h[1] + 2), (h[0] + 20, h[1] + 2), KIT, 3), ln((h[0] - 18, h[1] + 2), (h[0] - 18, GROUND), FRAME, 3), ln((h[0] + 18, h[1] + 2), (h[0] + 18, GROUND), FRAME, 3)]
    if p.get("rig") == "pullup":
        o.append(ln((h[0] - 18, h[1] - 2), (h[0] + 18, h[1] - 2), KIT, 3))
    if p.get("rig") == "rail":   # the park's kettlebell rail: an upright the kettlebell slides on
        rx = (j["hand"][0] + jend["hand"][0]) / 2
        o += [ln((rx, GROUND), (rx, min(j["head"][1], jend["head"][1], j["hand"][1], jend["hand"][1]) - 26), FRAME, 2.5)]
    if p.get("rig") == "post":   # a door frame or rack upright to hold
        e = jend["hand"]
        o.append(ln((e[0] - 3, e[1] - 26), (e[0] - 3, GROUND), FRAME, 4))
    if p.get("rig") == "anchor":   # rack upright a band is looped round, in front of the figure
        o.append(ln((h[0] + 4, h[1] - 30), (h[0] + 4, GROUND), FRAME, 4))
    if p.get("rig") == "high":     # band looped over the top of the rack
        o += [ln((h[0] + 6, j["head"][1] - 22), (h[0] + 6, GROUND), FRAME, 4)]   # the band itself is drawn with the figure so it follows the hands
    if p.get("rig") == "wallfront":
        o.append(ln((h[0] + 4, j["head"][1] - 16), (h[0] + 4, GROUND), FRAME, 4))
    if p.get("rig") == "wall":
        o.append(ln((j["sh"][0] - 7, j["head"][1] - 14), (j["sh"][0] - 7, GROUND), FRAME, 4))
    return o


def sideplank_prims(p):
    """A side plank seen from the front: shoulders, hips and legs stacked one above the other, propped on the lower forearm."""
    knee, lift = p.get("knee"), math.radians(p.get("lift", 0))
    reach = 27 if knee else 54          # hip to whatever is on the floor: knee, or feet
    th = 0.0
    for _ in range(60):                 # tilt of the body that puts the lower shoulder exactly one upper arm above the floor
        u, n = (math.cos(th), -math.sin(th)), (-math.sin(th), -math.cos(th))
        rise = -(u[1] * (reach + 34) + n[1] * 4 - n[1] * 9)   # floor contact -> lower hip -> hip centre -> shoulder centre -> lower shoulder
        th += (19 - rise) * 0.01
    u, n = (math.cos(th), -math.sin(th)), (-math.sin(th), -math.cos(th))
    pt = lambda a, v, k: (a[0] + v[0] * k, a[1] + v[1] * k)
    f1 = (W / 2 - 52, FLOOR)            # lower foot (or knee)
    h1 = pt(f1, u, reach); hc = pt(h1, n, 4); h2 = pt(hc, n, 4)
    mc = pt(hc, u, 34); s1 = pt(mc, n, -9); s2 = pt(mc, n, 9)
    up = (math.cos(th - lift), -math.sin(th - lift))
    f2 = pt(h2, up, -54 if not knee else -27)
    elbow = (s1[0], s1[1] + 19)
    mid = ((s2[0] + h2[0]) / 2, (s2[1] + h2[1]) / 2)
    el2 = pt(pt(mid, u, 3), n, 11)                                                                          # top arm: hand on the hip, elbow up
    o = []
    o += [ln(h2, f2, BG, 9), ln(h2, f2, BODY, 6), ln(h1, f1, BG, 9), ln(h1, f1, BODY, 6)]
    if knee:   # shins fold back, away from the viewer
        o += [ln(f1, (f1[0] - 9, f1[1]), BODY, 6), ln(f2, (f2[0] - 9, f2[1] + 1), BODY, 6)]
    o += [ln(hc, mc, BG, 12), ln(hc, mc, BODY, 9), ln(h1, h2, BODY, 7), ln(s1, s2, BODY, 7)]
    o += [ln(s1, elbow, BG, 8.5), ln(s1, elbow, BODY, 5), ln(elbow, (elbow[0] + 8, elbow[1]), BODY, 5)]      # propped on the lower forearm, which points at the viewer
    o += [ln(s2, el2, BG, 8.5), ln(el2, h2, BG, 8.5), ln(s2, el2, BODY, 5), ln(el2, h2, BODY, 5)]
    head = pt(mc, u, 13)
    o.append(circ(head, 7, BODY, BG, 1.5))
    o += [circ(pt(pt(head, u, 0.5), n, k), 1.1, BG) for k in (-2.6, 2.6)]                                   # eyes: the figure is facing you
    return o


def front_prims(p):
    cx, o = W / 2, []
    mode = p.get("mode", "stand")
    if mode == "sideplank":
        return sideplank_prims(p)
    if mode == "fly":   # seen from behind the head, lying on the bench
        sy, hy = 100, 96
    else:
        hipy = GROUND - 2 - 52
        sy = hipy - (12 if mode == "hinge" else 34)
        hy = sy - (-2 if mode == "hinge" else 11)
        st = p.get("stance", 9)
        o += [ln((cx - 5, hipy), (cx - st, GROUND - 2), BODY, 6), ln((cx + 5, hipy), (cx + st, GROUND - 2), BODY, 6), ln((cx - 5, hipy), (cx + 5, hipy), BODY, 6), ln((cx, hipy), (cx, sy), BODY, 9)]
    o.append(ln((cx - 12, sy), (cx + 12, sy), BODY, 7))
    al, hands = 19 * p.get("reach", 1), []
    for s, k in ((-1, "_l"), (1, "_r")):
        th = math.radians(p.get("arms" + k, p.get("arms", 8)))
        th2 = th - math.radians(p.get("bend" + k, p.get("bend", 0)))
        sh = (cx + s * 12, sy)
        el = (sh[0] + s * al * math.sin(th), sh[1] + al * math.cos(th))
        hd = (el[0] + s * al * math.sin(th2), el[1] + al * math.cos(th2))
        hands.append(hd)
        o += [ln(sh, el, BG, 8.5), ln(el, hd, BG, 8.5), ln(sh, el, BODY, 5), ln(el, hd, BODY, 5)] + ([] if p.get("db") is False else [circ(hd, 4.5, KIT, BG, 1)])
    o.append(circ((cx, hy), 7, BODY, BG, 1.5))
    if p.get("band"):
        o.append(ln(hands[0], hands[1], KIT, 2.2))
    return o


def front_props(p):
    cx = W / 2
    if p.get("mode") == "fly":
        return [dict(tag="rect", a={}, s='x="%.1f" y="104" width="22" height="6" rx="2" fill="%s"' % (cx - 11, FRAME)),
                ln((cx, 110), (cx, GROUND), FRAME, 3), ln((cx - 12, GROUND - 1), (cx + 12, GROUND - 1), FRAME, 3)]
    return []


def lerp(a, b, t, key, raw):
    if a is None or b is None:
        return None
    if key in ANGLES and key not in raw:
        d = (b - a + 180) % 360 - 180   # shortest way round
        return a + d * t
    return a + (b - a) * t


def normal(a, b):
    """Fill in whatever one pose leaves out so the two can be blended."""
    a, b = dict(a), dict(b)
    for p, q in ((a, b), (b, a)):
        for k in ("thigh", "shin", "uarm", "farm"):
            if k + "2" in q and k + "2" not in p:
                p[k + "2"] = p[k]          # far limb starts hidden behind the near one
        for s in ("", "2"):
            p.setdefault("foot" + s, p.get("foot", 0) if s else 0)
        p.setdefault("head", p["torso"])
        for k in ("arch", "dx"):
            p.setdefault(k, 0)
    for s in ("", "2"):
        if a["foot" + s] is None or b["foot" + s] is None:
            a["foot" + s] = b["foot" + s] = None
    return a, b


LIMBS = {"hand": ("sh", "elbow", "uarm", "farm"), "hand2": ("sh", "elbow2", "uarm", "farm"),
         "ankle": ("hip", "knee", "thigh", "shin"), "ankle2": ("hip", "knee2", "thigh", "shin")}


def ease(u):
    return (1 - math.cos(math.pi * u)) / 2


def ik(root, target, l1, l2, hint, prefer=None):
    """Two-bone limb: where the elbow/knee goes so the hand/foot lands on target. hint picks which way it bends."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy) or 0.01
    reach = max(abs(l1 - l2) + 0.01, min(l1 + l2 - 0.01, d))
    end = (root[0] + dx / d * reach, root[1] + dy / d * reach)
    base = math.atan2(dy, dx)
    bend = math.acos(max(-1, min(1, (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach))))
    cands = [(root[0] + l1 * math.cos(base + sgn * bend), root[1] + l1 * math.sin(base + sgn * bend)) for sgn in (1, -1)]
    if prefer:   # a direction the joint should point in, e.g. elbows back towards the feet
        mid = max(cands, key=lambda c: (c[0] - root[0]) * prefer[0] + (c[1] - root[1]) * prefer[1])
    else:
        mid = min(cands, key=lambda c: (c[0] - hint[0]) ** 2 + (c[1] - hint[1]) ** 2)
    return mid, end


def side_frames(a, b, n):
    """Blend two poses into n frames.
    One point of the body (the anchor) stays exactly where it is for the whole move: feet for standing lifts,
    hands for hangs, hips for moves done lying down. Limbs listed in pin travel in a straight line between their
    start and end positions (a bar path); limbs in hold do not move at all (hands in a push-up, the back foot in a lunge)."""
    a, b = normal(a, b)
    raw = a.get("raw", ())
    ts = [ease(i / (n - 1)) if n > 1 else 0 for i in range(n)]
    if a.get("cycle"):
        ts = [i / (n - 1) for i in range(n)]
    ps = []
    for t in ts:
        p = dict(a)
        for k in set(ANGLES + ("arch", "dx")) & set(a) & set(b):
            p[k] = lerp(a[k], b[k], t, k, raw)
        ps.append(p)
    js = [joints(p) for p in ps]
    j0, j1 = js[0], js[-1]
    floor0, floor1 = max(v[1] for v in j0.values()), max(v[1] for v in j1.values())
    chosen = "hang" in a or bool(a.get("anchor"))
    if chosen:
        anchor = a.get("anchor", "hand")
    else:   # something touching the floor at both ends of the move; failing that, the hips
        order = ["toe", "ankle", "toe2", "ankle2", "knee", "knee2", "hand", "hip", "sh", "elbow"]
        anchor = next((k for k in order if k in j0 and j0[k][1] >= floor0 - 1.5 and j1[k][1] >= floor1 - 1.5), "hip")
    dy0 = (a["hang"] - j0["hand"][1]) if "hang" in a else FLOOR - floor0
    home = (j0[anchor][0], j0[anchor][1] + dy0)
    out = []
    for p, j in zip(ps, js):
        dx, dy = home[0] - j[anchor][0] + p["dx"], home[1] - j[anchor][1]
        if not chosen:
            dy -= max(0, max(v[1] for v in j.values()) + dy - FLOOR)   # never sink through the floor
        out.append({k: (v[0] + dx, v[1] + dy) for k, v in j.items()})
    for key, fixed in [(k, False) for k in a.get("pin", ())] + [(k, True) for k in a.get("hold", ())]:
        if key not in out[0]:
            continue
        root, mid, up, low = LIMBS[key]
        t0, t1 = out[0][key], (out[0][key] if fixed else out[-1][key])
        for t, p, j in zip(ts, ps, out):
            target = (t0[0] + (t1[0] - t0[0]) * t, t0[1] + (t1[1] - t0[1]) * t)
            j[mid], j[key] = ik(j[root], target, LEN[up], LEN[low], j[mid], (a.get("bend") or {}).get(key))
            if key.startswith("ankle"):
                toe = "toe" + key[5:]
                f = p.get("foot" + key[5:])
                if toe in j and f is not None:
                    j[toe] = add(j[key], vec(f, LEN["foot"]))
    for key in a.get("plant", ()):   # stays on the floor at the middle of a sliding move: the body moves over it
        mean = lambda k: ((out[0][k][0] + out[-1][k][0]) / 2, (out[0][k][1] + out[-1][k][1]) / 2)
        if key == "elbow":           # resting on the forearms
            e, h = mean("elbow"), mean("hand")
            for j in out:
                j["elbow"], j["hand"] = e, h
        else:
            root, mid, up, low = LIMBS[key]
            t = mean(key)
            for j in out:
                j[mid], j[key] = ik(j[root], t, LEN[up], LEN[low], j[mid], (a.get("bend") or {}).get(key))
    xs = [v[0] for j in out for v in j.values()]
    cx = W / 2 - (min(xs) + max(xs)) / 2
    return ps, [{k: (v[0] + cx, v[1]) for k, v in j.items()} for j in out]


def num(v):
    return v if isinstance(v, str) else ("%.1f" % v).rstrip("0").rstrip(".")


def emit(frames, times, dur):
    """frames: list of prim lists with identical structure -> animated SVG elements."""
    out = []
    kt = ";".join(("%.3f" % t).rstrip("0").rstrip(".") for t in times)
    for prims in zip(*frames):
        first = prims[0]
        attrs = "".join(' %s="%s"' % (k, num(v)) for k, v in first["a"].items())
        anim = ""
        for k in first["a"]:
            vals = [num(q["a"][k]) for q in prims]
            if len(set(vals)) > 1:
                anim += '<animate attributeName="%s" dur="%ss" repeatCount="indefinite" keyTimes="%s" values="%s"/>' % (k, dur, kt, ";".join(vals))
        out.append("<%s%s %s>%s</%s>" % (first["tag"], attrs, first["s"], anim, first["tag"]) if anim else "<%s%s %s/>" % (first["tag"], attrs, first["s"]))
    return "".join(out)


def S(**k):
    return k


STAND = dict(torso=90, thigh=270, shin=270)
SQUAT = dict(thigh=358, shin=250)
HINGE = dict(torso=30, thigh=310, shin=258)
LYING_BENCH = dict(torso=180, thigh=350, shin=265, bench="flat")
PUSH_TOP = dict(torso=20, thigh=200, shin=200, foot=270, uarm=270, farm=270)
HANG = dict(torso=90, thigh=270, shin=270, foot=300, uarm=90, farm=90, hang=16, rig="pullup")

# slug: [(label, pose), ...]
P = {
 "back_squat": [("Stand tall, bar on upper back", S(**STAND, uarm=262, farm=100, bar="back")),
                ("Hips back and down, chest up", S(torso=55, **SQUAT, uarm=238, farm=72, bar="back"))],
 "goblet_squat": [("Dumbbell at your chest", S(**STAND, uarm=280, farm=80, db=1)),
                  ("Squat between your knees", S(torso=66, thigh=352, shin=243, uarm=285, farm=80, db=1))],
 "bw_squat": [("Stand tall", S(**STAND, uarm=260, farm=285)), ("Sit back and down", S(torso=58, **SQUAT, uarm=8, farm=8))],
 "split_squat": [("Long stance", S(torso=90, thigh=295, shin=268, thigh2=240, shin2=240, foot2=300, uarm=262, farm=282, db=1)),
                 ("Back knee straight down", S(torso=90, thigh=355, shin=270, thigh2=268, shin2=180, foot2=300, uarm=262, farm=282, db=1))],
 "rdl": [("Stand, bar at thighs", S(**STAND, uarm=262, farm=282, bar="hand")),
         ("Hips back, flat back", S(**HINGE, uarm=265, farm=265, bar="hand"))],
 "db_rdl": [("Stand, dumbbells at thighs", S(**STAND, uarm=262, farm=282, db=1)),
            ("Hips back, flat back", S(**HINGE, uarm=265, farm=265, db=1))],
 "glute_bridge": [("Knees bent, feet flat", S(torso=180, thigh=55, shin=280, uarm=0, farm=0)),
                  ("Lift hips, squeeze", S(torso=210, thigh=15, shin=275, uarm=0, farm=0))],
 "bench_press": [("Arms straight over chest", S(**LYING_BENCH, uarm=90, farm=90, bar="hand")),
                 ("Lower to lower chest", S(**LYING_BENCH, uarm=325, farm=90, bar="hand"))],
 "db_bench": [("Arms straight over chest", S(**LYING_BENCH, uarm=90, farm=90, db=1)),
              ("Lower beside the chest", S(**LYING_BENCH, uarm=325, farm=90, db=1))],
 "incline_db_press": [("Press straight up", S(torso=150, thigh=0, shin=270, bench="back", uarm=90, farm=90, db=1)),
                      ("Lower to upper chest", S(torso=150, thigh=0, shin=270, bench="back", uarm=300, farm=90, db=1))],
 "pushup": [("Straight line, arms locked", S(**PUSH_TOP)),
            ("Chest to the floor", S(torso=3, thigh=183, shin=183, foot=270, uarm=160, farm=290))],
 "db_fly": [("Dumbbells together above chest", dict(view="front", mode="fly", arms=172)),
            ("Open wide, slight elbow bend", dict(view="front", mode="fly", arms=80, bend=-25))],
 "ohp": [("Bar at collarbone", S(**STAND, uarm=290, farm=85, bar="hand")), ("Press overhead", S(**STAND, uarm=90, farm=90, bar="hand"))],
 "db_shoulder_press": [("Dumbbells at ear height", S(torso=98, thigh=0, shin=270, bench="back", uarm=300, farm=90, db=1)),
                       ("Press overhead", S(torso=98, thigh=0, shin=270, bench="back", uarm=90, farm=90, db=1))],
 "pike_pushup": [("Hips high, arms straight", S(torso=315, thigh=245, shin=245, foot=270, uarm=300, farm=300, head=300)),
                 ("Head towards the floor", S(torso=300, thigh=240, shin=240, foot=270, uarm=200, farm=285, head=290))],
 "bb_row": [("Hinge forward, arms hanging", S(**HINGE, uarm=270, farm=270, bar="hand")),
            ("Pull bar to lower ribs", S(**HINGE, uarm=190, farm=275, bar="hand"))],
 "db_row": [("Hand on bench, back flat", S(torso=10, thigh=275, shin=265, uarm2=295, farm2=295, bench="prop", uarm=270, farm=270, db=1)),
            ("Pull dumbbell to hip", S(torso=10, thigh=275, shin=265, uarm2=295, farm2=295, bench="prop", uarm=195, farm=275, db=1))],
 "db_pullover": [("Dumbbell over chest", S(**LYING_BENCH, uarm=90, farm=90, db=1)),
                 ("Lower in an arc behind head", S(**LYING_BENCH, uarm=165, farm=185, db=1))],
 "pullup": [("Full hang", S(**HANG)), ("Chest to the bar", S(torso=90, thigh=275, shin=255, foot=300, uarm=280, farm=95, hang=16, rig="pullup"))],
 "dips": [("Arms locked", S(torso=85, thigh=270, shin=200, foot=200, uarm=270, farm=270, hang=78, rig="dip")),
          ("Lower until arms are level", S(torso=72, thigh=270, shin=200, foot=200, uarm=200, farm=270, hang=78, rig="dip"))],
 "ez_curl": [("Arms straight, elbows in", S(**STAND, uarm=260, farm=285, bar="hand")), ("Curl up, no swinging", S(**STAND, uarm=275, farm=65, bar="hand"))],
 "db_curl": [("Arms straight, palms forward", S(**STAND, uarm=260, farm=285, db=1)), ("Curl up, elbows still", S(**STAND, uarm=270, farm=80, db=1))],
 "hammer_curl": [("Palms facing in", S(**STAND, uarm=260, farm=285, db=1)), ("Curl up, elbows still", S(**STAND, uarm=270, farm=80, db=1))],
 "skullcrusher": [("Arms straight over forehead", S(**LYING_BENCH, uarm=95, farm=95, bar="hand")),
                  ("Bend elbows only", S(**LYING_BENCH, uarm=100, farm=200, bar="hand"))],
 "oh_tri_ext": [("Dumbbell overhead", S(**STAND, uarm=90, farm=90, db=1)), ("Lower behind head", S(**STAND, uarm=85, farm=215, db=1))],
 "lateral_raise": [("Arms by your sides", dict(view="front", arms=8)), ("Raise to shoulder height", dict(view="front", arms=88))],
 "rear_delt_raise": [("Bent over (seen from the front)", dict(view="front", mode="hinge", arms=6)),
                     ("Raise out to the sides", dict(view="front", mode="hinge", arms=85))],
 "plank": [("Hold a straight line, elbows under shoulders", S(torso=7, thigh=187, shin=187, foot=270, uarm=270, farm=0))],
 "side_plank": [("Seen from the front: on your side, hips high", dict(view="front", mode="sideplank"))],
 "dead_bug": [("Arms up, knees over hips", S(torso=180, thigh=90, shin=0, thigh2=90, shin2=0, uarm=90, farm=90, uarm2=90, farm2=90, foot=90, head=180)),
              ("Lower opposite arm and leg", S(torso=180, thigh=90, shin=0, thigh2=12, shin2=6, uarm=172, farm=176, uarm2=90, farm2=90, foot=90))],
 "leg_raise": [("Legs straight, hands under hips", S(torso=180, thigh=3, shin=3, foot=90, uarm=0, farm=0)),
               ("Raise legs to vertical", S(torso=180, thigh=90, shin=90, foot=180, uarm=0, farm=0))],
 "hang_knee_raise": [("Full hang", S(**HANG)), ("Knees to chest, no swing", S(torso=90, thigh=38, shin=248, foot=300, uarm=90, farm=90, hang=16, rig="pullup"))],
 "bird_dog": [("Hands and knees", S(torso=17, thigh=270, shin=180, foot=None, uarm=270, farm=270)),
              ("Reach opposite arm and leg", S(torso=17, thigh=270, shin=180, foot=None, thigh2=180, shin2=180, foot2=None, uarm=5, farm=5, uarm2=270, farm2=270))],
 "calf_raise": [("Stand tall", S(**STAND, uarm=260, farm=285)), ("Up onto your toes, pause", S(**STAND, foot=305, uarm=260, farm=285))],
 # warm-up, stretches and foam roller
 "w_march": [("Knees up, swing your arms", S(torso=90, thigh=270, shin=270, foot=0, thigh2=355, shin2=262, foot2=330, uarm=305, farm=35, uarm2=245, farm2=320)),
             ("Knees up, swing your arms", S(torso=90, thigh=355, shin=262, foot=330, thigh2=270, shin2=270, foot2=0, uarm=245, farm=320, uarm2=305, farm2=35))],
 "w_armcircle": [("Big slow circles, then reverse", S(**STAND, uarm=270, farm=270, cycle=1, raw=("uarm", "farm"))),
                 ("Big slow circles, then reverse", S(**STAND, uarm=630, farm=630))],
 "w_catcow": [("Round your back up", S(torso=17, thigh=270, shin=180, foot=None, uarm=270, farm=270, arch=5, head=335)),
              ("Let your chest drop, look up", S(torso=17, thigh=270, shin=180, foot=None, uarm=270, farm=270, arch=-4, head=55))],
 "w_legswing": [("Swing the leg forward", S(**STAND, thigh2=320, shin2=318, foot2=50, uarm=0, farm=0, rig="post")),
                ("Then back, a little higher each time", S(**STAND, thigh2=235, shin2=215, foot2=300, uarm=0, farm=0, rig="post"))],
 "w_roller": [("Roller under the shoulder blades", S(torso=148, thigh=62, shin=298, uarm=48, farm=191, arch=0, head=120, headfront=1, roller=("hip", "sh", 0.8))),
              ("Lean back over it, then curl up", S(torso=160, thigh=62, shin=298, uarm=113, farm=256, arch=-9, head=185, headfront=1, roller=("hip", "sh", 0.8)))],
 "r_upperback": [("Hips lifted, roller under the mid-back", S(torso=180, thigh=22, shin=293, uarm=103, farm=246, head=175, headfront=1, dx=-6.5, roller=("hip", "sh", 0.71))),
                 ("Roll up to the top of the shoulder blades", S(torso=180, thigh=22, shin=293, uarm=103, farm=246, head=175, headfront=1, dx=6.5, roller=("hip", "sh", 0.71)))],
 "r_quads": [("Roller under the thighs", S(torso=9, thigh=180, shin=172, foot=None, uarm=270, farm=0, dx=-8, roller=("hip", "knee", 0.55))),
             ("Roll slowly, hip to knee", S(torso=9, thigh=180, shin=172, foot=None, uarm=270, farm=0, dx=8, roller=("hip", "knee", 0.55)))],
 "r_glutes": [("Sit on the roller, ankle over the other knee", S(torso=104, thigh=22, shin=288, thigh2=82, shin2=322, foot2=40, uarm=318, farm=10, dx=-4, roller=("hip", "hip", 0))),
              ("Lean to that side, small slow rolls", S(torso=100, thigh=22, shin=288, thigh2=82, shin2=322, foot2=40, uarm=318, farm=10, dx=4, roller=("hip", "hip", 0)))],
 "r_calves": [("Roller under the calves", S(torso=102, thigh=20, shin=4, foot=90, uarm=252, farm=270, dx=-7, roller=("knee", "ankle", 0.5))),
              ("Roll slowly, ankle to knee", S(torso=102, thigh=20, shin=4, foot=90, uarm=252, farm=270, dx=7, roller=("knee", "ankle", 0.5)))],
 "s_child": [("Start on hands and knees", S(torso=17, thigh=270, shin=180, foot=None, uarm=270, farm=270)),
             ("Sit back on your heels, reach forward", S(torso=343, thigh=312, shin=180, foot=None, uarm=352, farm=350, head=330))],
 "s_hipflexor": [("One knee down, body tall", S(torso=90, thigh=355, shin=270, thigh2=268, shin2=180, foot2=None, uarm=265, farm=300)),
                 ("Push hips forward", S(torso=95, thigh=14, shin=258, thigh2=243, shin2=180, foot2=None, uarm=265, farm=300))],
 "s_hamstring": [("Sit tall, legs straight", S(torso=95, thigh=0, shin=0, foot=90, uarm=290, farm=350)),
                 ("Hinge forward, reach for your feet", S(torso=45, thigh=0, shin=0, foot=90, uarm=330, farm=340))],
 "s_quad": [("Stand tall, one hand on the rack", S(**STAND, thigh2=270, shin2=270, foot2=0, uarm=0, farm=0, uarm2=262, farm2=280, rig="post")),
            ("Pull heel to your backside", S(**STAND, thigh2=255, shin2=98, foot2=180, uarm=0, farm=0, uarm2=229, farm2=275, rig="post"))],
 "s_triceps": [("Raise one arm", S(**STAND, uarm=85, farm=88, uarm2=262, farm2=280)),
               ("Hand down your back, press the elbow", S(**STAND, uarm=85, farm=215, uarm2=25, farm2=145))],
 "s_cobra": [("Lie face down, hands by shoulders", S(torso=0, thigh=180, shin=180, foot=180, uarm=150, farm=328, head=355)),
             ("Press chest up, hips stay down", S(torso=36, thigh=180, shin=180, foot=180, uarm=205, farm=285, arch=-7, head=62))],
 "s_chest": [("Forearm on a door frame", S(**STAND, uarm=225, farm=75, anchor="hand", rig="post")),
             ("Step through, turn your chest away", S(torso=84, thigh=280, shin=262, thigh2=255, shin2=250, uarm=175, farm=90, rig="post"))],
 "s_shoulder": [("Arms relaxed", dict(view="front", db=False, arms_l=8, arms_r=8, bend_l=0, bend_r=0)),
                ("Pull one arm across your chest", dict(view="front", db=False, arms_l=-78, arms_r=22, bend_l=8, bend_r=170))],
 "s_glute": [("Lie on your back", S(torso=180, thigh=3, shin=3, foot=90, thigh2=3, shin2=3, foot2=90, uarm=0, farm=0)),
             ("Hug one knee to the opposite shoulder", S(torso=180, thigh=3, shin=3, foot=90, thigh2=110, shin2=340, foot2=90, uarm=60, farm=30))],
}




BRIDGE_UP = dict(torso=210, thigh=15, shin=275)
P.update({
 "floor_press": [("Arms straight over chest", S(torso=180, thigh=55, shin=280, uarm=90, farm=90, db=1)),
                 ("Lower until upper arms touch the floor", S(torso=180, thigh=55, shin=280, uarm=355, farm=90, db=1))],
 "front_raise": [("Dumbbells at your thighs", S(**STAND, uarm=262, farm=282, db=1)), ("Raise to shoulder height", S(**STAND, uarm=5, farm=5, db=1))],
 "reverse_lunge": [("Stand tall", S(**STAND, thigh2=270, shin2=270, foot2=0, uarm=262, farm=282, db=1)),
                   ("Step back, knee towards the floor", S(torso=90, thigh=355, shin=270, thigh2=268, shin2=180, foot2=300, uarm=262, farm=282, db=1))],
 "bb_glute_bridge": [("Bar over hips, knees bent", S(torso=180, thigh=55, shin=280, uarm=0, farm=0, bar="hip")),
                     ("Lift hips, squeeze", S(**BRIDGE_UP, uarm=0, farm=0, bar="hip"))],
 "db_kickback": [("Bent over, elbows high and bent", S(torso=20, thigh=290, shin=262, uarm=185, farm=275, db=1)),
                 ("Straighten the arms back", S(torso=20, thigh=290, shin=262, uarm=185, farm=185, db=1))],
 "mountain_climber": [("Top of a push-up", S(torso=20, thigh=200, shin=200, thigh2=200, shin2=200, foot=270, foot2=270, uarm=270, farm=270)),
                      ("Drive one knee to your chest, switch", S(torso=20, thigh=330, shin=190, thigh2=200, shin2=200, foot=250, foot2=270, uarm=270, farm=270))],
 "hollow_hold": [("Shoulders and legs just off the floor, hold", S(torso=166, thigh=14, shin=14, foot=14, uarm=160, farm=160, head=160))],
 "reverse_crunch": [("Knees over hips", S(torso=180, thigh=90, shin=0, foot=90, uarm=0, farm=0)),
                    ("Curl knees to chest, hips lift", S(torso=186, thigh=135, shin=45, foot=135, uarm=0, farm=0))],
 "superman": [("Face down, arms forward", S(torso=0, thigh=180, shin=180, foot=180, uarm=0, farm=0)),
              ("Lift chest, arms and legs", S(torso=14, thigh=168, shin=168, foot=168, uarm=22, farm=22, head=30))],
 "wall_sit": [("Back on the wall, thighs level, hold", S(torso=90, thigh=0, shin=270, uarm=285, farm=350, rig="wall"))],
 "kb_swing": [("Hike it back between your legs", S(torso=35, thigh=305, shin=258, uarm=245, farm=240, kb=1)),
              ("Snap hips forward, bell floats up", S(**STAND, uarm=5, farm=5, kb=1))],
 "kb_goblet_squat": [("Kettlebell at your chest", S(**STAND, uarm=280, farm=80, kb=1)), ("Squat between your knees", S(torso=66, thigh=352, shin=243, uarm=285, farm=80, kb=1))],
 "kb_deadlift": [("Hips back, flat back, grip it", S(torso=40, thigh=330, shin=250, uarm=272, farm=272, kb=1)),
                 ("Stand tall", S(**STAND, uarm=264, farm=278, kb=1))],
 "kb_press": [("Kettlebell at your shoulder", S(**STAND, uarm=290, farm=85, kb=1)), ("Press overhead", S(**STAND, uarm=90, farm=90, kb=1))],
 "kb_row": [("Hand on bench, back flat", S(torso=10, thigh=275, shin=265, uarm2=295, farm2=295, bench="prop", uarm=270, farm=270, kb=1)),
            ("Pull to your hip", S(torso=10, thigh=275, shin=265, uarm2=295, farm2=295, bench="prop", uarm=195, farm=275, kb=1))],
 "kb_carry": [("Stand tall, walk slowly", S(torso=90, thigh=288, shin=264, thigh2=254, shin2=250, foot2=320, uarm=268, farm=272, kb=1)),
              ("Stand tall, walk slowly", S(torso=90, thigh=254, shin=250, foot=320, thigh2=288, shin2=264, foot2=0, uarm=268, farm=272, kb=1))],
 "band_pull_apart": [("Band out in front, arms straight", dict(view="front", db=False, arms=90, bend=0, reach=0.22, band=1)),
                     ("Pull apart to your chest", dict(view="front", db=False, arms=88, bend=0, reach=1, band=1))],
 "band_face_pull": [("Band round the rack at face height", S(**STAND, uarm=8, farm=8, rig="anchor", band=("hand", ("hand", 4, 0)))),
                    ("Pull to your face, elbows high", S(**STAND, uarm=172, farm=15, rig="anchor"))],
 "band_pushdown": [("Elbows pinned, hands at chest", S(**STAND, uarm=270, farm=62, rig="high", band=(("hand", 6, "head", -20), "hand"))),
                   ("Push down until arms are straight", S(**STAND, uarm=270, farm=276, rig="high"))],
 "band_curl": [("Stand on the band, arms straight", S(**STAND, uarm=260, farm=285, band=("hand", ("ankle", 4, 5)))), ("Curl up, elbows still", S(**STAND, uarm=270, farm=80))],
})
P.update({
 "pushup_wall": [("Hands on the wall, body straight", S(torso=80, thigh=260, shin=260, foot=0, uarm=0, farm=0, rig="wallfront")),
                 ("Chest to the wall, push back", S(torso=70, thigh=250, shin=250, foot=0, uarm=300, farm=45, rig="wallfront"))],
 "pushup_bench": [("Hands on the bench, body straight", S(torso=43, thigh=223, shin=223, foot=270, uarm=270, farm=270, bench="hands")),
                  ("Chest to the bench", S(torso=21, thigh=201, shin=201, foot=270, uarm=150, farm=285, bench="hands"))],
 "pushup_knee": [("Knees down, straight from knees to head", S(torso=38, thigh=218, shin=150, foot=None, uarm=270, farm=270)),
                 ("Chest to the floor", S(torso=9, thigh=189, shin=150, foot=None, uarm=160, farm=285))],
 "plank_knee": [("Forearms and knees, straight line, hold", S(torso=18, thigh=198, shin=150, foot=None, uarm=270, farm=0))],
 "squat_bench": [("Stand in front of the bench", S(**STAND, uarm=260, farm=285, bench="seat")),
                 ("Sit back until you touch it, stand up", S(torso=75, thigh=0, shin=270, uarm=10, farm=10, bench="seat"))],
})
for new, old in [("close_grip_bench", "bench_press"), ("diamond_pushup", "pushup"), ("ez_reverse_curl", "ez_curl")]:
    P[new] = P[old]
P.update({
 "db_calf_raise": [("Stand tall, dumbbells by your sides", S(**STAND, uarm=262, farm=282, db=1)), ("Up onto your toes, pause", S(**STAND, foot=305, uarm=262, farm=282, db=1))],
 "seated_calf_raise": [("Sit, a dumbbell on each knee", S(torso=92, thigh=0, shin=270, uarm=285, farm=350, db=1, bench="seat")),
                       ("Lift your heels, pause", S(torso=92, thigh=8, shin=270, foot=305, uarm=285, farm=350, db=1, bench="seat"))],
 "single_leg_rdl": [("Stand on one leg, dumbbell in the other hand", S(**STAND, thigh2=262, shin2=255, uarm=265, farm=275, db=1)),
                    ("Hips back, free leg rises behind", S(torso=18, thigh=285, shin=264, thigh2=195, shin2=190, foot2=250, uarm=268, farm=270, db=1))],
 "ham_walkout": [("Bridge up, knees bent", S(torso=162, thigh=40, shin=280, uarm=0, farm=0)), ("Walk the heels out, hips stay up", S(torso=170, thigh=8, shin=345, foot=60, uarm=0, farm=0))],
 "good_morning": [("Stand tall, bar on upper back", S(**STAND, uarm=262, farm=100, bar="back")), ("Hips back, chest forward, flat back", S(torso=28, thigh=300, shin=262, uarm=205, farm=45, bar="back"))],
 "db_wrist_curl": [("Forearms on thighs, wrists past knees", S(torso=62, thigh=0, shin=270, uarm=262, farm=352, db=1, bench="seat")),
                   ("Curl the wrists up", S(torso=62, thigh=0, shin=270, uarm=262, farm=4, db=1, bench="seat"))],
 "dead_hang": [("Hang with straight arms, hold", S(**HANG))],
})
P["band_pullup"] = [("Full hang, foot in the band", S(**HANG, band=(("hand", 0, -2), "ankle"))), (P["pullup"][1][0], dict(P["pullup"][1][1]))]

# More warm-up and cool-down moves, so the routine can change from session to session.
LIE = dict(torso=180, thigh=3, shin=3, foot=90)
P.update({
 "w_starjump": [("Feet together, arms down", dict(view="front", db=False, arms=10, stance=7)), ("Jump feet wide, arms overhead", dict(view="front", db=False, arms=150, stance=30))],
 "w_buttkick": [("Jog on the spot, heels to your backside", S(torso=90, thigh=264, shin=105, foot=200, thigh2=270, shin2=270, foot2=0, uarm=250, farm=320, uarm2=290, farm2=20)),
                ("Jog on the spot, heels to your backside", S(torso=90, thigh=270, shin=270, foot=0, thigh2=264, shin2=105, foot2=200, uarm=290, farm=20, uarm2=250, farm2=320))],
 "w_armhug": [("Arms out wide", dict(view="front", db=False, arms=88, bend=0)), ("Swing them across in a hug, then open", dict(view="front", db=False, arms=-72, bend=25))],
 "w_goodmorning": [("Stand tall, hands behind your head", S(**STAND, uarm=42, farm=185, headfront=1)),
                   ("Hips back, flat back, then stand", S(torso=28, thigh=298, shin=262, uarm=340, farm=123, head=20, headfront=1))],
 "w_lunge": [("Stand tall, hands on hips", S(**STAND, thigh2=270, shin2=270, foot2=0, uarm=250, farm=300)),
             ("Step back, knee towards the floor", S(torso=90, thigh=355, shin=270, thigh2=268, shin2=180, foot2=300, uarm=250, farm=300))],
 "w_ylift": [("Face down, arms out in a Y", S(torso=0, thigh=180, shin=180, foot=180, uarm=0, farm=0)),
             ("Lift chest and arms, feet stay down", S(torso=12, thigh=180, shin=180, foot=180, uarm=24, farm=24, head=30))],
 "s_dog": [("Hands and feet down, hips high", S(torso=315, thigh=245, shin=245, foot=270, uarm=300, farm=300, head=300)),
           ("Press heels towards the floor, hold", S(torso=312, thigh=240, shin=240, foot=300, uarm=298, farm=298, head=298))],
 "s_knees": [("Lie on your back", S(**LIE, uarm=0, farm=0)), ("Hug both knees to your chest", S(torso=180, thigh=118, shin=335, foot=60, uarm=62, farm=20))],
 "s_chestback": [("Clasp your hands behind you", S(**STAND, uarm=250, farm=258)), ("Lift them away, chest proud", S(**STAND, uarm=222, farm=222, arch=-2, head=80))],
 "s_lat": [("Hold the rack at hip height", S(torso=80, thigh=275, shin=268, uarm=335, farm=335, rig="post")),
           ("Sit your hips back, chest sinks", S(torso=8, thigh=292, shin=282, uarm=5, farm=5, head=350, rig="post"))],
 "s_prayer": [("Kneel, hands on the bench", S(torso=32, thigh=270, shin=180, foot=None, uarm=8, farm=8, bench="hands")),
              ("Sink your chest towards the floor", S(torso=6, thigh=262, shin=180, foot=None, uarm=30, farm=30, head=340, bench="hands"))],
 "s_calf": [("Hands on a wall, one foot back", S(torso=84, thigh=285, shin=262, thigh2=250, shin2=250, foot2=0, uarm=0, farm=0, rig="wallfront")),
            ("Lean in, back heel stays down", S(torso=72, thigh=305, shin=250, thigh2=238, shin2=238, foot2=0, uarm=330, farm=30, rig="wallfront"))],
 "s_fold": [("Stand tall, knees soft", S(**STAND, uarm=262, farm=278)), ("Fold forward, hold your elbows and hang", S(torso=298, thigh=268, shin=274, uarm=268, farm=186, head=282))],
 "s_sphinx": [("Lie face down, forearms on the floor", S(torso=0, thigh=180, shin=180, foot=180, uarm=335, farm=0, head=0)),
              ("Prop up on your elbows, hips stay down", S(torso=34, thigh=180, shin=180, foot=180, uarm=278, farm=0, arch=-5, head=60))],
 "r_hamstrings": [("Roller under the backs of your thighs", S(torso=135, thigh=358, shin=358, foot=80, uarm=262, farm=272, head=112, dx=-7, roller=("hip", "knee", 0.55))),
                  ("Roll slowly, backside to knee", S(torso=135, thigh=358, shin=358, foot=80, uarm=262, farm=272, head=112, dx=7, roller=("hip", "knee", 0.55)))],
})

P["kb_halo"] = [("Kettlebell upside down at your chest", S(**STAND, uarm=285, farm=75, kb=1)), ("Circle it close round your head", S(**STAND, uarm=82, farm=212, kb=1))]

P["band_pulldown"] = [("Kneel under the band, arms reaching up", S(torso=92, thigh=270, shin=180, foot=None, uarm=62, farm=62, rig="high", band=(("hand", 6, "head", -20), "hand"))),
                      ("Pull elbows down to your sides", S(torso=92, thigh=270, shin=180, foot=None, uarm=292, farm=75, rig="high", band=(("hand", 6, "head", -20), "hand")))]

# The park's kettlebell station: the same shapes as the free kettlebell moves, with the rail the kettlebell slides on.
def _rail(poses, labels):
    return [(l, dict(p, rig="rail", kb=1, db=0)) for l, (_, p) in zip(labels, poses)]


P.update({
 "pk_squat": _rail(P["kb_goblet_squat"], ("Kettlebell at your chest, close to the rail", "Sit down between your hips, chest up")),
 "pk_deadlift": _rail(P["kb_deadlift"], ("Hips back, flat back, grip it", "Stand tall, squeeze glutes")),
 "pk_press": _rail(P["kb_press"], ("Kettlebell at your shoulder", "Press straight up the rail")),
 "pk_row": _rail(P["bb_row"], ("Hinge forward, arm hanging", "Pull to your hip, elbow close")),
 "pk_thruster": [("Squat with the kettlebell at your chest", dict(P["kb_goblet_squat"][1][1], rig="rail", kb=1)), ("Stand and push it overhead", S(**STAND, uarm=88, farm=88, kb=1, rig="rail"))],
 "pk_tri": _rail(P["oh_tri_ext"], ("Kettlebell overhead, elbows in", "Lower behind your head")),
 "pk_lunge": [("Stand tall, kettlebell overhead", S(**STAND, thigh2=270, shin2=270, foot2=0, uarm=90, farm=90, kb=1, rig="rail")),
              ("Step back, knee down, arm stays up", S(torso=90, thigh=355, shin=270, thigh2=268, shin2=180, foot2=300, uarm=90, farm=90, kb=1, rig="rail"))],
})
P["pk_row"] = [(l, {k: v for k, v in p.items() if k != "bar"}) for l, p in P["pk_row"]]
P["psq_squat"] = [("Shoulders under the pads, on the platform", dict(P["bw_squat"][0][1], uarm=120, farm=60)), ("Sit deep, heels down, then drive up", dict(P["bw_squat"][-1][1], uarm=120, farm=60))]
P["park_situp"] = [("Feet hooked, arms across your chest", S(torso=180, thigh=62, shin=298, uarm=12, farm=172)), ("Curl up to your thighs, lower slowly", S(torso=105, thigh=62, shin=298, uarm=295, farm=100, head=95))]
P["park_knee_raise"] = [("Forearms on the rests, back on the pad", S(torso=90, thigh=272, shin=268, foot=290, uarm=270, farm=0, hang=60)),
                        ("Knees up to your chest, no swinging", S(torso=90, thigh=38, shin=250, foot=300, uarm=270, farm=0, hang=60))]

# Moves that depend on the bench angle.
SEAT = dict(torso=98, thigh=0, shin=270, bench="back")
PRONE = dict(torso=135, thigh=292, shin=355, foot=None, bench="back", head=150)   # chest-down on the bench set halfway up: knees towards the floor, feet trailing behind
P.update({
 "incline_db_fly": [("Low incline, dumbbells together", dict(view="front", mode="fly", arms=172)), ("Open wide, slight elbow bend", dict(view="front", mode="fly", arms=80, bend=-25))],
 "incline_db_curl": [("Lie back, arms hanging straight down", S(torso=135, thigh=0, shin=270, bench="back", uarm=268, farm=272, db=1)),
                     ("Curl up, elbows stay back", S(torso=135, thigh=0, shin=270, bench="back", uarm=268, farm=70, db=1))],
 "seated_db_curl": [("Sit tall, arms by your sides", S(**SEAT, uarm=265, farm=280, db=1)), ("Curl up, elbows still", S(**SEAT, uarm=270, farm=80, db=1))],
 "seated_oh_tri_ext": [("Sit tall, dumbbell overhead", S(**SEAT, uarm=92, farm=92, db=1)), ("Lower behind head", S(**SEAT, uarm=88, farm=218, db=1))],
 "chest_row": [("Chest on the bench, arms hanging", S(**PRONE, uarm=270, farm=270, db=1)), ("Pull elbows up and back", S(**PRONE, uarm=340, farm=262, db=1))],
 "incline_y_raise": [("Chest on the bench, arms hanging", S(**PRONE, uarm=270, farm=270, db=1)), ("Raise into a Y, in line with your body", S(**PRONE, uarm=142, farm=142, db=1))],
})

# Easier and harder versions that have their own picture.
SIDE_PLANK = dict(torso=12, thigh=192, shin=192, foot=None, uarm=270, farm=0, uarm2=90, farm2=90)
P.update({
 "pushup_feet": [("Feet on the bench, arms locked", S(torso=2, thigh=182, shin=182, foot=270, uarm=270, farm=270, bench="feet")),
                 ("Chest to the floor, hips level", S(torso=343, thigh=163, shin=163, foot=270, uarm=160, farm=290, bench="feet"))],
 "pike_bench": [("Hands on the bench, hips high", S(torso=20, thigh=238, shin=238, foot=270, uarm=272, farm=272, head=5, bench="hands")),
                ("Head towards the bench", S(torso=3, thigh=231, shin=231, foot=270, uarm=200, farm=285, head=350, bench="hands"))],
 "pike_feet": [("Feet on the bench, hips high", S(torso=290, thigh=250, shin=250, foot=270, uarm=285, farm=285, head=280, bench="feet")),
               ("Head towards the floor", S(torso=282, thigh=236, shin=236, foot=270, uarm=200, farm=285, head=275, bench="feet"))],
 "plank_lift": [("Plank with one foot just off the floor, hold", S(torso=7, thigh=187, shin=187, foot=270, thigh2=179, shin2=179, foot2=270, uarm=270, farm=0))],
 "side_plank_knee": [("Seen from the front: knees down, hips high", dict(view="front", mode="sideplank", knee=True))],
 "side_plank_leg": [("Seen from the front: side plank", dict(view="front", mode="sideplank", lift=0)), ("Lift the top leg and hold", dict(view="front", mode="sideplank", lift=22))],
 "glute_bridge_single": [("One foot down, other leg straight", S(torso=180, thigh=55, shin=280, thigh2=12, shin2=12, foot2=90, uarm=0, farm=0)),
                         ("Lift hips, squeeze", S(**BRIDGE_UP, thigh2=15, shin2=15, foot2=90, uarm=0, farm=0))],
 "leg_raise_bent": [("Knees bent, feet on the floor", S(torso=180, thigh=55, shin=280, foot=0, uarm=0, farm=0)),
                    ("Knees up over hips, lower slowly", S(torso=180, thigh=90, shin=0, foot=90, uarm=0, farm=0))],
 "hollow_knee": [("Knees over hips, shoulders lifted, hold", S(torso=168, thigh=90, shin=0, foot=90, uarm=8, farm=8, head=145))],
 "dead_bug_legs": [("Hands by your sides, knees over hips", S(torso=180, thigh=90, shin=0, thigh2=90, shin2=0, uarm=0, farm=0, foot=90, head=180)),
                   ("Straighten one leg towards the floor", S(torso=180, thigh=90, shin=0, thigh2=12, shin2=6, uarm=0, farm=0, foot=90))],
 "dead_bug_plate": [("Plate above your chest, knees over hips", S(torso=180, thigh=90, shin=0, thigh2=90, shin2=0, uarm=90, farm=90, foot=90, head=180, db=1)),
                    ("Lower one leg, plate stays still", S(torso=180, thigh=90, shin=0, thigh2=12, shin2=6, uarm=90, farm=90, foot=90, db=1))],
 "calf_raise_single": [("One foot down, hold the rack", S(**STAND, thigh2=280, shin2=205, foot2=250, uarm=0, farm=0, rig="post")),
                       ("Up onto your toes, pause", S(**STAND, foot=305, thigh2=280, shin2=205, foot2=250, uarm=0, farm=0, rig="post"))],
})


# Gym machines and cables. The machine itself is not drawn: the figure shows the position and the path, as for every other move.
RECLINE = dict(torso=135, bench="back", uarm=270, farm=300)
_HI = (("hand", 6, "head", -20), "hand")   # a cable from a high pulley to the hands
P.update({
 "leg_press": [("Feet on the plate, back flat on the pad", S(**RECLINE, thigh=40, shin=40, foot=130)), ("Lower until your knees are at 90 degrees", S(**RECLINE, thigh=80, shin=345, foot=130))],
 "leg_ext": [("Sit back, roller above your ankles", S(**SEAT, uarm=270, farm=300)), ("Straighten your legs, pause", S(torso=98, thigh=0, shin=0, bench="back", uarm=270, farm=300))],
 "leg_curl": [("Curl your heels under the seat, pause", S(torso=98, thigh=0, shin=240, bench="back", uarm=270, farm=300)), ("Let your legs straighten slowly", S(torso=98, thigh=0, shin=0, bench="back", uarm=270, farm=300))],
 "hip_abduction": [("Pads outside your knees", dict(view="front", db=False, arms=14, stance=6)), ("Push your knees apart, pause", dict(view="front", db=False, arms=14, stance=28))],
 "chest_press_m": [("Handles beside your chest", S(**SEAT, uarm=205, farm=15)), ("Press forward, arms nearly straight", S(**SEAT, uarm=350, farm=5))],
 "pec_deck": [("Arms open, slight elbow bend", dict(view="front", db=False, arms=88, bend=-20)), ("Bring the handles together", dict(view="front", db=False, arms=45, bend=-75))],
 "cable_fly": [("Arms wide, slight elbow bend", dict(view="front", arms=82, bend=-15)), ("Hands together in front of your chest", dict(view="front", arms=40, bend=-70))],
 "shoulder_press_m": [("Handles at ear height", S(**SEAT, uarm=300, farm=90)), ("Press overhead", S(**SEAT, uarm=90, farm=90))],
 "lat_pulldown": [("Arms straight up, lean back slightly", S(torso=100, thigh=0, shin=270, uarm=75, farm=75, bench="seat", rig="high", band=_HI)),
                  ("Pull the bar to your upper chest", S(torso=105, thigh=0, shin=270, uarm=285, farm=75, bench="seat", rig="high", band=_HI))],
 "cable_row": [("Sit tall, arms straight", S(torso=92, thigh=10, shin=335, foot=90, uarm=355, farm=355, rig="anchor", band=("hand", ("hand", 4, 0)))),
               ("Pull to your lower ribs", S(torso=92, thigh=10, shin=335, foot=90, uarm=215, farm=355, rig="anchor", band=("hand", ("hand", 4, 0))))],
 "tri_pushdown": [("Elbows pinned, hands at chest", S(**STAND, uarm=270, farm=62, rig="high", band=_HI)), ("Push down until your arms are straight", S(**STAND, uarm=270, farm=275, rig="high", band=_HI))],
 "cable_curl": [("Arms straight, palms up", S(**STAND, uarm=262, farm=285, band=("hand", ("ankle", 14, 5)))), ("Curl up, elbows still", S(**STAND, uarm=268, farm=80, band=("hand", ("ankle", 14, 5))))],
 "face_pull": [("Arms straight, rope at head height", S(**STAND, uarm=12, farm=12, rig="anchor", band=("hand", ("hand", 4, 0)))), ("Pull to your eyes, elbows high", S(**STAND, uarm=175, farm=15, rig="anchor", band=("hand", ("hand", 4, 0))))],
 "cable_lateral": [("Arm by your side", dict(view="front", arms_l=8, arms_r=8)), ("Raise to shoulder height", dict(view="front", arms_l=8, arms_r=88))],
 "cable_crunch": [("Kneel, rope beside your head", S(torso=80, thigh=270, shin=180, foot=None, uarm=75, farm=200, rig="high", band=_HI)),
                  ("Curl your ribs to your hips", S(torso=35, thigh=270, shin=180, foot=None, uarm=30, farm=160, arch=4, rig="high", band=_HI))],
 "back_ext": [("Hips on the pad, bend forward", S(torso=320, thigh=215, shin=215, foot=300, uarm=250, farm=120)), ("Rise to a straight line, no further", S(torso=35, thigh=215, shin=215, foot=300, uarm=320, farm=190))],
})

# Cardio: one looping picture each.
_STRIDE = [("", S(torso=85, thigh=300, shin=255, foot=330, thigh2=240, shin2=215, foot2=270, uarm=225, farm=300, uarm2=310, farm2=20, cycle=1)),
           ("", S(torso=85, thigh=240, shin=215, foot=270, thigh2=300, shin2=255, foot2=330, uarm=310, farm=20, uarm2=225, farm2=300))]
_named = lambda poses, a, b=None: [(a, poses[0][1]), (b or a, poses[-1][1])]
P.update({
 "c_treadmill": _named(_STRIDE, "Walk, jog or run"), "c_walk": _named(_STRIDE, "Brisk enough to breathe harder"), "c_run": _named(_STRIDE, "Easy pace: you can still talk"),
 "c_xtrainer": _named(_STRIDE, "Stride, pushing and pulling the handles"), "c_park_runner": _named(_STRIDE, "Stride, pushing and pulling the handles"),
 "c_stairs": [("Whole foot on each step", S(torso=85, thigh=350, shin=265, thigh2=275, shin2=268, uarm=300, farm=10, cycle=1)), ("Whole foot on each step", S(torso=85, thigh=275, shin=268, thigh2=350, shin2=265, uarm=300, farm=10))],
 "c_steps": [("Up, up", S(torso=85, thigh=350, shin=265, thigh2=275, shin2=268, uarm=250, farm=300)), ("Down, down", S(**STAND, uarm=262, farm=282))],
 "c_march": _named(P["w_march"], "Knees up to hip height, arms pumping"),
 "c_jacks": _named(P["w_starjump"], "Feet together, arms down", "Jump feet wide, arms overhead"),
 "c_bike": [("Steady pedalling", S(torso=70, thigh=350, shin=255, thigh2=315, shin2=265, uarm=330, farm=350, bench="seat", cycle=1)), ("Steady pedalling", S(torso=70, thigh=315, shin=265, thigh2=350, shin2=255, uarm=330, farm=350, bench="seat"))],
 "c_cycle": [("Steady pedalling", S(torso=60, thigh=350, shin=255, thigh2=315, shin2=265, uarm=320, farm=340, bench="seat", cycle=1)), ("Steady pedalling", S(torso=60, thigh=315, shin=265, thigh2=350, shin2=255, uarm=320, farm=340, bench="seat"))],
 "c_rower": [("Knees bent, arms straight", S(torso=75, thigh=50, shin=300, foot=60, uarm=345, farm=345)), ("Legs, then lean back, then pull", S(torso=105, thigh=8, shin=350, foot=60, uarm=215, farm=350))],
 "c_boxing": [("Hands up by your chin", S(torso=88, thigh=285, shin=262, thigh2=255, shin2=262, uarm=285, farm=75, uarm2=280, farm2=80)), ("Punch straight, snap it back", S(torso=84, thigh=285, shin=262, thigh2=255, shin2=262, uarm=0, farm=0, uarm2=280, farm2=80))],
 "c_park_armbike": [("Turn the handles in smooth circles", S(**STAND, uarm=330, farm=20, uarm2=300, farm2=340, cycle=1)), ("Turn the handles in smooth circles", S(**STAND, uarm=300, farm=340, uarm2=330, farm2=20))],
})

# Dumbbells that are seen side-on rather than end-on: held with the palm facing in (across the forearm), or by one end (in line with it).
for _k, _m in dict(hammer_curl="perp", db_row="perp", chest_row="perp", kb_carry="perp", db_kickback="perp", incline_y_raise="perp", split_squat="perp", reverse_lunge="perp",
                   goblet_squat="along", oh_tri_ext="along", seated_oh_tri_ext="along", db_pullover="along").items():
    P[_k] = [(_l, dict({k: v for k, v in _p.items() if k != "kb"}, db=_m)) for _l, _p in P[_k]]

# Which points stay put or travel in a straight line (see side_frames).
OPT = {
 "bench_press": dict(pin=("hand",)), "db_bench": dict(pin=("hand",)), "floor_press": dict(pin=("hand",)), "incline_db_press": dict(pin=("hand",)),
 "ohp": dict(pin=("hand",)), "db_shoulder_press": dict(pin=("hand",)), "kb_press": dict(pin=("hand",)),
 "rdl": dict(pin=("hand",)), "db_rdl": dict(pin=("hand",)), "kb_deadlift": dict(pin=("hand",)),
 "bb_row": dict(pin=("hand",)), "db_row": dict(pin=("hand",), hold=("hand2",)), "kb_row": dict(pin=("hand",), hold=("hand2",)),
 "pushup": dict(anchor="toe", hold=("hand",)), "pushup_bench": dict(anchor="toe", hold=("hand",)), "pushup_knee": dict(anchor="knee", hold=("hand",)),
 "pushup_wall": dict(anchor="toe", hold=("hand",)), "pike_pushup": dict(anchor="toe", hold=("hand",)), "pike_bench": dict(anchor="toe", hold=("hand",)),
 "pike_feet": dict(anchor="toe", hold=("hand",)), "pushup_feet": dict(anchor="toe", hold=("hand",)), "glute_bridge_single": dict(anchor="sh", hold=("ankle",)),
 "r_upperback": dict(hold=("ankle",)), "r_quads": dict(plant=("elbow",)), "r_calves": dict(plant=("hand",)), "r_hamstrings": dict(plant=("hand",)),
 "park_situp": dict(anchor="hip"), "park_knee_raise": dict(anchor="sh"), "w_lunge": dict(anchor="toe", pin=("ankle2",)), "pk_lunge": dict(anchor="toe", pin=("ankle2",)), "pk_press": dict(pin=("hand",)), "pk_row": dict(pin=("hand",)), "pk_deadlift": dict(pin=("hand",)), "s_dog": dict(anchor="toe", hold=("hand",)), "s_lat": dict(anchor="toe", hold=("hand",)), "s_prayer": dict(anchor="knee", hold=("hand",)),
 "s_calf": dict(anchor="toe2", hold=("hand", "ankle")), "s_sphinx": dict(hold=("hand",)), "w_buttkick": dict(anchor="hip"), "s_cobra": dict(hold=("hand",), bend={"hand": (-1, -0.5)}),
 "split_squat": dict(anchor="toe", hold=("ankle2",)), "reverse_lunge": dict(anchor="toe", pin=("ankle2",)), "s_hipflexor": dict(anchor="toe", hold=("ankle2",)),
 "glute_bridge": dict(anchor="sh", hold=("ankle",)), "bb_glute_bridge": dict(anchor="sh", hold=("ankle",)),
 "mountain_climber": dict(anchor="hand", pin=("ankle",)), "w_legswing": dict(anchor="toe"), "s_quad": dict(anchor="toe"), "s_child": dict(anchor="knee"),
 "reverse_crunch": dict(anchor="sh"), "r_glutes": dict(hold=("ankle",)),
 "ham_walkout": dict(anchor="sh"), "single_leg_rdl": dict(anchor="toe"), "good_morning": dict(anchor="toe"),
}
for _k, _o in OPT.items():
    P[_k][0][1].update(_o)


def fit(frames, props):
    """Scale and centre a move so it fills the panel, feet staying on the floor line."""
    xs, ys = [], []
    for prims in list(frames) + [props]:
        for q in prims:
            for k, v in q["a"].items():
                if isinstance(v, str):
                    continue
                (xs if k in ("x1", "x2", "cx") else ys).append(v)
    if not xs:
        return ""
    pad = 12
    bw, bh = (max(xs) - min(xs)) + 2 * pad, (GROUND - min(ys)) + pad
    sc = max(0.8, min(1.75, (W - 8) / bw, (GROUND - 4) / bh))
    cx = (min(xs) + max(xs)) / 2
    return 'transform="translate(%.1f %d) scale(%.3f) translate(%.1f %d)"' % (W / 2, GROUND, sc, -cx, -GROUND)


def timeline(n, cycle):
    """Which frame is shown when. Default: hold start, move, hold end, move back."""
    if cycle:
        return list(range(n)), [i / (n - 1) for i in range(n)], 2.6
    total = 2 * HOLD + 2 * MOVE
    idx = [0] + list(range(n)) + list(range(n - 1, -1, -1))
    t = [0] + [(HOLD + MOVE * i / (n - 1)) / total for i in range(n)] + [(2 * HOLD + MOVE + MOVE * i / (n - 1)) / total for i in range(n)]
    return idx, t, total


@lru_cache(maxsize=None)
def diagram(slug):
    poses = P.get(slug)
    if not poses:
        return ""
    (l1, a), (l2, b) = poses[0], poses[-1]
    moving = len(poses) > 1
    cycle = bool(a.get("cycle"))
    n = (13 if cycle else STEPS) if moving else 1
    if a.get("view") == "front":
        ps = [dict(a, **{k: a[k] + (b[k] - a[k]) * (i / (n - 1) if n > 1 else 0) for k in a if isinstance(a[k], (int, float)) and not isinstance(a[k], bool) and k in b}) for i in range(n)]
        frames, props = [front_prims(p) for p in ps], front_props(a)
    else:
        ps, js = side_frames(a, b, n)
        frames, props = [side_prims(p, j, js[0]) for p, j in zip(ps, js)], side_props(a, js[0], js[-1])
    idx, times, dur = timeline(n, cycle) if moving else ([0], [0], 1)
    body = "<g %s>%s%s</g>" % (fit(frames, props), emit([props], [0], 1), emit([frames[i] for i in idx], times, dur))
    y = H - 8
    if moving and not cycle:
        h = (HOLD + MOVE / 2) / dur
        lab = ('<text x="%d" y="%d" text-anchor="middle">1. %s<animate attributeName="opacity" dur="%ss" repeatCount="indefinite" calcMode="discrete" keyTimes="0;%.3f;%.3f;1" values="1;0;1;1"/></text>'
               '<text x="%d" y="%d" text-anchor="middle" opacity="0">2. %s<animate attributeName="opacity" dur="%ss" repeatCount="indefinite" calcMode="discrete" keyTimes="0;%.3f;%.3f;1" values="0;1;0;0"/></text>') % (
            W / 2, y, l1, dur, h, 1 - MOVE / 2 / dur, W / 2, y, l2, dur, h, 1 - MOVE / 2 / dur)
    else:
        lab = '<text x="%d" y="%d" text-anchor="middle">%s</text>' % (W / 2, y, l1)
    return ('<svg class="moves" viewBox="0 0 %d %d" role="img" aria-label="%s" stroke-linecap="round" stroke-linejoin="round" '
            'font-family="system-ui,sans-serif" font-size="10" fill="%s"><line x1="6" y1="%d" x2="%d" y2="%d" stroke="#2a313c" stroke-width="2"/>%s%s</svg>') % (
        W, H, " then ".join(dict.fromkeys(l for l, _ in poses)), TXT, GROUND, W - 6, GROUND, body, lab)


def still(slug, frac):
    """Static snapshot part-way through a move (0 = start, 1 = end). Used for checking the drawings."""
    (l1, a), (l2, b) = P[slug][0], P[slug][-1]
    if a.get("view") == "front":
        p = dict(a, **{k: a[k] + (b[k] - a[k]) * frac for k in a if isinstance(a[k], (int, float)) and not isinstance(a[k], bool) and k in b})
        prims, props = front_prims(p), front_props(a)
        allf = [front_prims(a), front_prims(dict(a, **{k: b[k] for k in b if k in a}))]
    else:
        ps, js = side_frames(dict(a, cycle=1), b, 5)   # evenly spaced for checking
        i = round(frac * 4)
        prims, props = side_prims(ps[i], js[i], js[0]), side_props(a, js[0], js[-1])
        allf = [side_prims(q, j, js[0]) for q, j in zip(ps, js)]
    return ('<svg viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg" stroke-linecap="round" font-size="10" fill="%s"><line x1="6" y1="%d" x2="%d" y2="%d" stroke="#2a313c" stroke-width="2"/>%s%s'
            '<text x="%d" y="%d" text-anchor="middle">%s</text></svg>') % (W, H, TXT, GROUND, W - 6, GROUND, "<g %s>%s" % (fit(allf, props), emit([props], [0], 1)), emit([prims], [0], 1) + "</g>", W / 2, H - 8, l2 if frac > 0.5 else l1)
