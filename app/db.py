import os, sqlite3

DATA_DIR = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "spotter.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT, name TEXT,
  sex TEXT DEFAULT 'm', birth_year INTEGER, height_cm REAL,
  goal TEXT DEFAULT 'recomp', focus TEXT DEFAULT '', stage INTEGER DEFAULT 1,
  spine_care INTEGER DEFAULT 0, xp INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS bars(
  id INTEGER PRIMARY KEY, name TEXT, kind TEXT, weight REAL, count INTEGER DEFAULT 1, max_plate REAL);
CREATE TABLE IF NOT EXISTS plates(id INTEGER PRIMARY KEY, weight REAL UNIQUE, count INTEGER);
CREATE TABLE IF NOT EXISTS gear(key TEXT PRIMARY KEY, label TEXT, have INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS exercises(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE, name TEXT, grp TEXT, muscles TEXT, load TEXT,
  needs TEXT DEFAULT '', lo INTEGER, hi INTEGER, spine INTEGER DEFAULT 0, solo INTEGER DEFAULT 0,
  start_m REAL DEFAULT 0, start_f REAL DEFAULT 0, per_side INTEGER DEFAULT 0, cues TEXT, harder TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS plan_days(
  id INTEGER PRIMARY KEY, user_id INTEGER, idx INTEGER, name TEXT, bonus INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS plan_items(
  id INTEGER PRIMARY KEY, day_id INTEGER, ord INTEGER, exercise_id INTEGER, sets INTEGER);
CREATE TABLE IF NOT EXISTS workouts(
  id INTEGER PRIMARY KEY, user_id INTEGER, day_idx INTEGER, day_name TEXT, bonus INTEGER DEFAULT 0,
  stage INTEGER, plan TEXT, started TEXT, finished TEXT, xp INTEGER DEFAULT 0, summary TEXT);
CREATE TABLE IF NOT EXISTS sets(
  id INTEGER PRIMARY KEY, workout_id INTEGER, exercise_id INTEGER, set_no INTEGER,
  weight REAL, reps INTEGER, rir INTEGER, UNIQUE(workout_id, exercise_id, set_no));
CREATE TABLE IF NOT EXISTS metrics(
  id INTEGER PRIMARY KEY, user_id INTEGER, date TEXT, weight REAL, fat_pct REAL,
  muscle_kg REAL, water_pct REAL, bone_kg REAL, UNIQUE(user_id, date));
CREATE TABLE IF NOT EXISTS badges(user_id INTEGER, key TEXT, earned TEXT, PRIMARY KEY(user_id, key));
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS user_levels(user_id INTEGER, slug TEXT, level INTEGER, PRIMARY KEY(user_id, slug));
CREATE TABLE IF NOT EXISTS daily(
  user_id INTEGER, date TEXT, water_ml INTEGER DEFAULT 0, water_xp INTEGER DEFAULT 0,
  sleep INTEGER DEFAULT 0, protein INTEGER DEFAULT 0, walk INTEGER DEFAULT 0, PRIMARY KEY(user_id, date));
"""


def conn():
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def q(sql, args=()):
    c = conn()
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()


def one(sql, args=()):
    r = q(sql, args)
    return r[0] if r else None


def x(sql, args=()):
    c = conn()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


def init():
    os.makedirs(DATA_DIR, exist_ok=True)
    c = conn()
    c.executescript(SCHEMA)
    for table, col, kind in [("users", "water_goal_ml", "INTEGER"), ("workouts", "warm", "INTEGER DEFAULT 0"), ("workouts", "cool", "INTEGER DEFAULT 0"), ("workouts", "cid", "TEXT"), ("users", "block", "INTEGER DEFAULT 1"), ("users", "block_started", "TEXT"), ("sets", "lvl", "INTEGER"), ("workouts", "skipped", "TEXT")]:
        if col not in [r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)]:
            c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, kind))
    for table, col, kind in [("plan_days", "fav", "INTEGER DEFAULT 0"), ("users", "activity", "TEXT"), ("users", "kcal_adj", "INTEGER DEFAULT 0"), ("users", "kcal_adj_on", "TEXT"), ("users", "legs", "TEXT"), ("users", "areas", "TEXT")]:
        if col not in [r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)]:
            c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, kind))
    if "places" not in [r["name"] for r in c.execute("PRAGMA table_info(users)")]:   # which places a person can train at: 'home,gym'
        c.execute("ALTER TABLE users ADD COLUMN places TEXT")
    for table in ("plan_days", "workouts"):   # where a workout is done: home, park or gym
        if "place" not in [r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)]:
            c.execute("ALTER TABLE %s ADD COLUMN place TEXT DEFAULT 'home'" % table)
            c.execute("UPDATE %s SET place='park' WHERE bonus=1" % table)
    for old, new in zip("ABCD", "1234"):   # sessions are numbered now
        c.execute("UPDATE plan_days SET name=? WHERE name=?", ("Day " + new, "Day " + old))
        c.execute("UPDATE workouts SET day_name=? WHERE day_name=?", ("Day " + new, "Day " + old))
    for n in range(1, 5):   # plan days are now workouts A to D; 'Day' is kept for a session's place in the training week
        c.execute("UPDATE plan_days SET name=? WHERE name=? AND bonus=0", ("Workout " + chr(64 + n), "Day %d" % n))
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='weigh_xp'").fetchone():   # days a weigh-in has already earned XP, so deleting and re-entering cannot earn it twice
        c.execute("CREATE TABLE weigh_xp(user_id INTEGER, date TEXT, PRIMARY KEY(user_id, date))")
        c.execute("INSERT OR IGNORE INTO weigh_xp SELECT user_id, date FROM metrics")
    c.execute("CREATE TABLE IF NOT EXISTS cant(user_id INTEGER, slug TEXT, PRIMARY KEY(user_id, slug))")   # exercises a person has said they cannot do
    c.execute("CREATE TABLE IF NOT EXISTS pauses(id INTEGER PRIMARY KEY, user_id INTEGER, start TEXT, end TEXT, reason TEXT)")   # [start, end): days the weekly clock does not run
    c.execute("CREATE TABLE IF NOT EXISTS streak_calls(user_id INTEGER, week_start TEXT, choice TEXT, PRIMARY KEY(user_id, week_start))")   # keep or reset, chosen after a missed week
    # keep lookups quick as the years of history build up
    c.execute("CREATE INDEX IF NOT EXISTS ix_workouts_user ON workouts(user_id, finished)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_sets_exercise ON sets(exercise_id, workout_id)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_daily_user ON daily(user_id)")
    c.commit()
    c.close()


_backed = None


def backup(today=None):
    """One copy of the database a day into data/backups, taken the first time the app is used that day.
    Keeps the last 14 days plus the first copy of each month for two years. Returns the new file's path, or None if today's exists."""
    global _backed
    from datetime import date
    today = today or date.today().isoformat()
    if _backed == today:
        return None
    _backed = today
    folder = os.path.join(DATA_DIR, "backups")
    path = os.path.join(folder, "spotter-%s.db" % today)
    if os.path.exists(path) or not os.path.exists(DB_PATH):
        return None
    try:
        os.makedirs(folder, exist_ok=True)
        src, dst = sqlite3.connect(DB_PATH, timeout=10), sqlite3.connect(path)
        try:
            src.backup(dst)   # a consistent copy even while the app is in use
        finally:
            dst.close(); src.close()
        files = sorted(f for f in os.listdir(folder) if f.startswith("spotter-") and f.endswith(".db"))
        keep, months = set(files[-14:]), {}
        for f in files:
            months.setdefault(f[8:15], f)   # first copy of each month
        keep |= set(sorted(months.values())[-24:])
        for f in files:
            if f not in keep:
                os.remove(os.path.join(folder, f))
        return path
    except (OSError, sqlite3.Error):
        return None
