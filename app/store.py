"""Where the postings are kept: one SQLite file, one row a posting.

A posting is a dict (its fields: posting.py); the row holds it whole as JSON, with the few fields worth asking for by
themselves beside it. Several programs write at once (the page, the autopilot, an agent), and what is read may be saved
minutes later. So a posting remembers what it was when it was read (Row.was), and a save brings in only what was changed
since then, onto whatever is there by now: neither undoes the other's work, not even on the same posting."""
import json, os, sqlite3, time

from . import log, posting

COLUMNS = ("id", "state", "fit", "found", "source", "company", "title", "location", "data", "updated")
# How the file came to look as it does, one step a version (PRAGMA user_version). Never change a step: add one.
STEPS = [
    ["""CREATE TABLE IF NOT EXISTS postings (
        id TEXT PRIMARY KEY, state TEXT, fit REAL, found INTEGER, source TEXT, company TEXT, title TEXT, location TEXT,
        data TEXT NOT NULL, updated INTEGER)""",
     "CREATE INDEX IF NOT EXISTS postings_state ON postings(state)"],
]


class Row(dict):
    """a posting, and the JSON it had when it was read ("" for one that was just found)"""
    was = ""


def _wal(db):
    """readers and a writer side by side. A new file takes this from one program at a time, and SQLite does not wait here as it does elsewhere: the first page of a new person asks for several things at once"""
    until = time.monotonic() + 30
    while True:
        try:
            return db.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError as ex:
            if "locked" not in str(ex) or time.monotonic() > until:
                raise
            time.sleep(0.01)


def connect(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path, timeout=30, isolation_level=None)      # every change says BEGIN itself
    try:
        _wal(db)
        v = db.execute("PRAGMA user_version").fetchone()[0]
        if v > len(STEPS):
            raise RuntimeError("your postings were last used by a newer version of this app: bring the app up to date")
        if v < len(STEPS):
            db.execute("BEGIN IMMEDIATE")
            for step in STEPS[db.execute("PRAGMA user_version").fetchone()[0]:]:      # asked again: another program may have been first
                for sql in step:
                    db.execute(sql)
            db.execute(f"PRAGMA user_version = {len(STEPS)}")
            db.execute("COMMIT")
    except BaseException:
        db.close()
        raise
    return db


def snapshot(path, folder, keep=7):
    """the day's copy of the postings, taken once, as the day begins; the last seven stay. Read as it stands: before this version changes anything in it."""
    to = os.path.join(folder, f"jobs {time.strftime('%Y-%m-%d')}.db")
    if os.path.isfile(to) or not os.path.isfile(path):
        return
    try:
        os.makedirs(folder, exist_ok=True)
        there, copy = sqlite3.connect(path, timeout=30), sqlite3.connect(to + ".tmp")
        try:
            there.backup(copy)
        finally:
            there.close(), copy.close()
        os.replace(to + ".tmp", to)
        for old in sorted(n for n in os.listdir(folder) if n.startswith("jobs ") and n.endswith(".db"))[:-keep]:
            os.remove(os.path.join(folder, old))
    except (OSError, sqlite3.Error):                       # no copy today is no reason not to work today
        log.caught("the daily copy")


def _ask(path, sql, args=()):
    db = connect(path)
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.close()


def _read(text):
    e = Row(json.loads(text))
    e.was = text
    return e


def _text(e):
    return json.dumps({k: v for k, v in e.items() if not k.startswith("_")}, ensure_ascii=False)


def _values(e, text):
    return (e["id"], e.get("state"), e.get("fit"), e.get("found"), e.get("source"), e.get("company"), e.get("title"), e.get("location"), text, int(time.time()))


def _checked(e):
    bad = posting.wrong(e)
    if bad:
        if os.environ.get("JOBS_STRICT"):
            raise AssertionError(f"posting {e.get('id')}: " + "; ".join(bad))
        log.note("store", f"posting {e.get('id')}: " + "; ".join(bad), "warn")


def every(path):
    """all postings, oldest first"""
    return [_read(d) for d, in _ask(path, "SELECT data FROM postings ORDER BY found, rowid")]


def one(path, pid):
    r = _ask(path, "SELECT data FROM postings WHERE id = ?", (pid,))
    return _read(r[0][0]) if r else None


def like(path, start):
    """the posting with this id, or those whose id begins so"""
    e = one(path, start)
    return [e] if e else [_read(d) for d, in _ask(path, "SELECT data FROM postings WHERE substr(id, 1, ?) = ? LIMIT 9", (len(start), start))]


def merged(was, now, there):
    """what `now` changed since `was`, brought into what is `there`"""
    out = dict(there)
    for k in set(was) | set(now):
        if k not in now:
            out.pop(k, None)
        elif k not in was or was[k] != now[k]:
            out[k] = now[k]
    if there.get("state") == "applied" and was.get("state") != "applied":      # sent meanwhile: that stays so, whatever this one thought of it
        out["state"] = "applied"
    return out


def save(path, rows):
    """write the postings of `rows` that are new or were changed since they were read; nothing is ever removed here"""
    changed = [(e, t) for e, t in ((e, _text(e)) for e in rows) if getattr(e, "was", None) != t]
    if not changed:
        return 0
    n, done = 0, []
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")                       # from here no other program writes until this is done
        for e, text in changed:
            r = db.execute("SELECT data FROM postings WHERE id = ?", (e["id"],)).fetchone()
            was, there = getattr(e, "was", None), r[0] if r else None
            if there is not None and was == "":              # just found, but another program found it first
                text = there
            elif there is not None and was and there != was:
                text = json.dumps(merged(json.loads(was), json.loads(text), json.loads(there)), ensure_ascii=False)
            if text != there:
                new = json.loads(text)
                _checked(new)
                db.execute(f"INSERT INTO postings ({', '.join(COLUMNS)}) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                           + ", ".join(f"{c} = excluded.{c}" for c in COLUMNS[1:]), _values(new, text))
                n += 1
            done.append((e, text))
        db.execute("COMMIT")
    finally:
        db.close()
    for e, text in done:
        if isinstance(e, Row):
            for k in [k for k in e if not k.startswith("_")]:
                del e[k]
            e.update(json.loads(text))
            e.was = text
    return n


def add(path, rows):
    """postings just found: kept only where no posting with that id is there yet"""
    for e in rows:
        _checked(e)
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.executemany("INSERT OR IGNORE INTO postings VALUES (?,?,?,?,?,?,?,?,?,?)", [_values(e, _text(e)) for e in rows])
        db.execute("COMMIT")
    finally:
        db.close()
