"""Where the postings are kept: one SQLite file, one row a posting.

A posting is a dict (id, state, title, company, ... whatever the rest of the app puts on it); the row holds it whole as
JSON, with the few fields worth asking for by themselves beside it. Two programs may write at once (the page and an
agent): each save touches only the postings that changed, so neither undoes the other's work on a different posting."""
import json, os, sqlite3, time

_seen = {}      # id -> the JSON this process last read or wrote, to know what changed


def connect(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS postings (
        id TEXT PRIMARY KEY, state TEXT, fit REAL, found INTEGER, source TEXT, company TEXT, title TEXT, location TEXT,
        data TEXT NOT NULL, updated INTEGER)""")
    db.execute("CREATE INDEX IF NOT EXISTS postings_state ON postings(state)")
    return db


def _row(e, text):
    return (e["id"], e.get("state"), e.get("fit"), e.get("found"), e.get("source"), e.get("company"), e.get("title"), e.get("location"), text, int(time.time()))


def every(path):
    """all postings, oldest first"""
    db = connect(path)
    try:
        rows = db.execute("SELECT id, data FROM postings ORDER BY found, rowid").fetchall()
    finally:
        db.close()
    global _seen
    _seen = dict(rows)        # swapped whole: another thread reading meanwhile never sees it half filled
    return [json.loads(d) for _, d in rows]


def save(path, rows):
    """write the postings of `rows` that are new or changed since they were read; nothing is ever removed here"""
    changed = []
    for e in rows:
        text = json.dumps({k: v for k, v in e.items() if not k.startswith("_")}, ensure_ascii=False)
        if _seen.get(e["id"]) != text:
            changed.append(_row(e, text))
    if not changed:
        return 0
    db = connect(path)
    try:
        with db:
            db.executemany("INSERT OR REPLACE INTO postings VALUES (?,?,?,?,?,?,?,?,?,?)", changed)
    finally:
        db.close()
    for r in changed:
        _seen[r[0]] = r[8]
    return len(changed)


def add(path, rows):
    """postings just found: kept only where no posting with that id is there yet"""
    new = [_row(e, json.dumps({k: v for k, v in e.items() if not k.startswith("_")}, ensure_ascii=False)) for e in rows]
    db = connect(path)
    try:
        with db:
            db.executemany("INSERT OR IGNORE INTO postings VALUES (?,?,?,?,?,?,?,?,?,?)", new)
    finally:
        db.close()


def one(path, pid):
    db = connect(path)
    try:
        r = db.execute("SELECT data FROM postings WHERE id = ?", (pid,)).fetchone()
    finally:
        db.close()
    return json.loads(r[0]) if r else None
