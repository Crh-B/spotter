"""Updates. Once or twice a day Spotter asks GitHub which version is the newest release, and the Updates page can ask the
updater container (Watchtower) to fetch it and restart Spotter on it. Spotter itself has no control over Docker: it can only
ask the updater to move to the newest published version.
Set SPOTTER_UPDATES=off to stop it contacting GitHub at all."""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

from .db import one, x
from .version import APP_VERSION

REPO = os.environ.get("SPOTTER_REPO", "crh-b/spotter")
ENABLED = os.environ.get("SPOTTER_UPDATES", "on").lower() not in ("off", "0", "no", "false")
UPDATER = os.environ.get("UPDATER_URL", "http://updater:8080/v1/update")
TOKEN = os.environ.get("UPDATER_TOKEN", "spotter-local-update")
API = os.environ.get("SPOTTER_RELEASES_URL", "https://api.github.com/repos/%s/releases/latest" % REPO)
EVERY = 12 * 3600


def parts(v):
    """'v1.41.0' -> (1, 41, 0), for comparing. Anything unreadable sorts lowest."""
    out = []
    for p in str(v or "").lstrip("vV").split("."):
        digits = "".join(c for c in p if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out + [0] * (3 - len(out)))[:3]


def kv(k):
    r = one("SELECT v FROM kv WHERE k=?", (k,))
    return r["v"] if r else ""


def check(force=False):
    """Ask GitHub for the newest release and remember the answer. Returns state()."""
    if not ENABLED:
        return state()
    last = kv("upd_checked")
    if not force and last and (datetime.now() - datetime.fromisoformat(last)).total_seconds() < EVERY:
        return state()
    err = ""
    try:
        req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "spotter/%s" % APP_VERSION})
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(r.read().decode("utf-8"))
        tag = str(d.get("tag_name") or "")
        if tag:
            x("INSERT OR REPLACE INTO kv VALUES('upd_latest',?)", (tag.lstrip("vV")[:20],))
            x("INSERT OR REPLACE INTO kv VALUES('upd_notes',?)", (str(d.get("body") or "")[:4000],))
            x("INSERT OR REPLACE INTO kv VALUES('upd_url',?)", (str(d.get("html_url") or "")[:300],))
    except urllib.error.HTTPError as e:   # GitHub answered, but not with a release
        if e.code == 404:
            err = "GitHub has no published version of %s yet. If one was just pushed, it appears a few minutes after the build finishes." % REPO
        elif e.code in (403, 429):
            err = "GitHub is limiting checks from this network for now (code %s)." % e.code
        else:
            err = "GitHub answered with an error (code %s)." % e.code
    except Exception as e:   # no internet or GitHub down: say so on the page and try again later
        err = "Could not reach GitHub to check (%s)." % type(e).__name__
    x("INSERT OR REPLACE INTO kv VALUES('upd_checked',?)", (datetime.now().isoformat(timespec="seconds"),))
    x("INSERT OR REPLACE INTO kv VALUES('upd_error',?)", (err,))
    return state()


def state():
    latest = kv("upd_latest")
    url = kv("upd_url")
    return dict(enabled=ENABLED, current=APP_VERSION, latest=latest, newer=bool(latest) and parts(latest) > parts(APP_VERSION), notes=kv("upd_notes"),
                url=url if url.startswith("https://github.com/") else "", checked=kv("upd_checked"), error=kv("upd_error"), repo=REPO)


def updater_there():
    """Is the updater container reachable? Without the token it answers 401, which still proves it is there."""
    try:
        urllib.request.urlopen(UPDATER.rsplit("/", 2)[0] + "/", timeout=2)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def install():
    """Ask the updater to fetch the newest version. It replaces this container, so the answer never arrives: fire it and let the page wait."""
    def go():
        time.sleep(1)   # let the page that asked finish loading first
        try:
            urllib.request.urlopen(urllib.request.Request(UPDATER, headers={"Authorization": "Bearer %s" % TOKEN}), timeout=600).read()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True, name="update").start()


def start():
    def loop():
        time.sleep(20)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(3600)
    if ENABLED:
        threading.Thread(target=loop, daemon=True, name="update-check").start()
