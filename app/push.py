"""Reminders sent to phones as notifications (Web Push), for "it has been X days since..." nudges.
The server has to be on, and able to reach the internet, at the moment a reminder is due: it hands the message to Apple's or Google's push service,
which delivers it to the phone. Phones opt in one at a time from the Reminders page."""
import base64
import json
import re
import threading
import time
from datetime import date, datetime, timedelta

from .db import q, one, x

try:
    from pywebpush import webpush, WebPushException
    from py_vapid import Vapid02
    from cryptography.hazmat.primitives import serialization
    READY = True
except Exception:   # the library is missing (an old container image): everything else still works
    READY = False

KINDS = {"workout": ("a workout", "Time to train", "It has been {days} days since your last workout."),
         "weigh": ("a weigh-in", "Time to weigh in", "It has been {days} days since your last weigh-in.")}


def init():
    x("""CREATE TABLE IF NOT EXISTS push_subs(id INTEGER PRIMARY KEY, user_id INTEGER, endpoint TEXT UNIQUE, p256dh TEXT, auth TEXT, origin TEXT, device TEXT, created TEXT)""")
    x("""CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, user_id INTEGER, kind TEXT, days INTEGER, message TEXT, at TEXT, last_sent TEXT, created TEXT)""")


def _vapid():
    r = one("SELECT v FROM kv WHERE k='vapid_private'")
    if r:
        return Vapid02.from_pem(r["v"].encode())
    v = Vapid02()
    v.generate_keys()
    x("INSERT OR REPLACE INTO kv VALUES('vapid_private',?)", (v.private_pem().decode(),))
    return v


def public_key():
    """The server's public key in the form a browser wants when it subscribes."""
    raw = _vapid().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def subscribe(uid, sub, origin, device):
    keys = sub.get("keys") or {}
    if not (str(sub.get("endpoint", "")).startswith("https://") and keys.get("p256dh") and keys.get("auth")):
        return False
    x("DELETE FROM push_subs WHERE endpoint=?", (sub["endpoint"],))
    x("INSERT INTO push_subs(user_id,endpoint,p256dh,auth,origin,device,created) VALUES(?,?,?,?,?,?,?)",
      (uid, sub["endpoint"], keys["p256dh"], keys["auth"], str(origin or "")[:200], str(device or "")[:60], datetime.now().isoformat(timespec="seconds")))
    return True


def send(uid, title, body, url="/"):
    """Send one notification to every phone this person has turned on. Returns (delivered to the push service, failed, [what went wrong])."""
    if not READY:
        return 0, 0, ["The notification library is not installed in this build."]
    ok, bad, errs = 0, 0, []
    for s in q("SELECT * FROM push_subs WHERE user_id=?", (uid,)):
        host = re.sub(r"^https?://", "", str(s["origin"] or "")).split("/")[0].split(":")[0]
        contact = "mailto:spotter@%s" % (host if re.fullmatch(r"[\w-]+(\.[\w-]+)+", host) else "localhost")   # who the push service could contact: required, never shown
        try:
            webpush(subscription_info=dict(endpoint=s["endpoint"], keys=dict(p256dh=s["p256dh"], auth=s["auth"])),
                    data=json.dumps(dict(title=title, body=body, url=url)), vapid_private_key=_vapid(),
                    vapid_claims=dict(sub=contact), ttl=24 * 3600, timeout=10)
            ok += 1
        except WebPushException as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            if code in (404, 410):   # the phone unsubscribed or the app was removed
                x("DELETE FROM push_subs WHERE id=?", (s["id"],))
                errs.append("One phone is no longer signed up, so it was removed (%s)." % (s["device"] or "unnamed"))
            else:
                errs.append("The push service refused it%s." % (" (code %s)" % code if code else ""))
            bad += 1
        except Exception as e:   # no internet from the server, a timeout, and so on
            errs.append("The server could not reach the push service: %s" % type(e).__name__)
            bad += 1
    return ok, bad, errs


def text(r, gap=None):
    """(title, body) for a reminder: the person's own message if they wrote one."""
    _, title, default = KINDS[r["kind"]]
    return title, (r["message"] or "").strip() or default.format(days=gap if gap is not None else r["days"])


def last_done(uid, kind):
    if kind == "workout":
        r = one("SELECT MAX(substr(finished,1,10)) d FROM workouts WHERE user_id=? AND finished IS NOT NULL", (uid,))
    else:
        r = one("SELECT MAX(date) d FROM metrics WHERE user_id=?", (uid,))
    return date.fromisoformat(r["d"]) if r and r["d"] else None


def due(r, now):
    """Is this reminder due? It fires once the gap reaches its days, at or after its time, and again every `days` days until the thing is done."""
    today = now.date()
    since = last_done(r["user_id"], r["kind"]) or date.fromisoformat(r["created"][:10])
    gap = (today - since).days
    if gap < r["days"] or now.strftime("%H:%M") < (r["at"] or "18:00"):
        return None
    if r["kind"] == "workout" and one("SELECT 1 FROM pauses WHERE user_id=? AND start<=? AND end>?", (r["user_id"], today.isoformat(), today.isoformat())):
        return None   # training is paused: no nagging
    if r["last_sent"]:
        sent = date.fromisoformat(r["last_sent"])
        if sent >= since and (today - sent).days < r["days"]:
            return None
    return gap


def check(now=None):
    now = now or datetime.now()
    sent = 0
    for r in q("SELECT * FROM reminders"):
        gap = due(r, now)
        if gap is None:
            continue
        title, body = text(r, gap)
        send(r["user_id"], title, body, "/body" if r["kind"] == "weigh" else "/")
        x("UPDATE reminders SET last_sent=? WHERE id=?", (now.date().isoformat(), r["id"]))   # marked even if no phone took it, so it is not retried every few minutes
        sent += 1
    return sent


def start():
    """Look for due reminders every five minutes for as long as the server runs."""
    def loop():
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(300)
    threading.Thread(target=loop, daemon=True, name="reminders").start()
