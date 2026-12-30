"""Your own exercise clips. A file named after an exercise key replaces the built-in animated diagram."""
import os
from markupsafe import Markup
from .db import DATA_DIR
from .diagrams import diagram, P

DIR = os.path.join(DATA_DIR, "media")
EXT = {"mp4": "video", "webm": "video", "gif": "img", "webp": "img", "png": "img", "jpg": "img", "jpeg": "img"}
MAX_BYTES = 12 * 1024 * 1024
os.makedirs(DIR, exist_ok=True)
_index = None


def index():
    """{key: (file name, version)} for every clip on disk."""
    global _index
    if _index is None:
        _index = {}
        for f in sorted(os.listdir(DIR)):
            key, _, ext = f.rpartition(".")
            if key in P and ext.lower() in EXT:
                _index[key] = (f, int(os.path.getmtime(os.path.join(DIR, f))))
    return _index


def url(key):
    f = index().get(key)
    return "/media/%s?v=%d" % f if f else None


def urls():
    return [url(k) for k in index()]


def visual(key):
    """The clip for this exercise if one has been added, otherwise the animated diagram."""
    u = url(key)
    if not u:
        return Markup(diagram(key))
    if EXT[index()[key][0].rpartition(".")[2].lower()] == "video":
        return Markup('<video class="clip" src="%s" autoplay loop muted playsinline preload="metadata"></video>' % u)
    return Markup('<img class="clip" src="%s" alt="" loading="lazy">' % u)


def save(key, filename, data):
    global _index
    ext = filename.rpartition(".")[2].lower()
    if key not in P or ext not in EXT or not data or len(data) > MAX_BYTES:
        return False
    remove(key)
    with open(os.path.join(DIR, "%s.%s" % (key, ext)), "wb") as fh:
        fh.write(data)
    _index = None
    return True


def remove(key):
    global _index
    for f in os.listdir(DIR):
        if f.rpartition(".")[0] == key:
            os.remove(os.path.join(DIR, f))
    _index = None
