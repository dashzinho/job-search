"""What the app does in the background, one way for all of it: a search, the scoring, a CV being written, a form being filled in.

    work.start("judge", fn, busy="the scoring is running already")

`fn(note)` runs in a thread of its own; note(step="...") says how far it is. STATE[key] is what whoever watches reads
(the page): {"running", "step", "error", "say", "started", "done", ...}. A thing already running is refused, as is one too
many of a `kind`. What fn gives back is handed to `after(result)`, whose dict joins the state. How each ended is in the log."""
import threading, time

from . import log
from .base import Refused

STATE = {}
_one = threading.Lock()


def running(key):
    return bool((STATE.get(key) or {}).get("running"))


def start(key, fn, busy="that is being done already", kind="", most=0, full="", state=None, after=None, **more):
    """`state`: a dict to use instead of a new one, for a thing others already hold on to"""
    with _one:
        if running(key):
            raise Refused(busy)
        if most and sum(1 for s in STATE.values() if s.get("running") and s.get("kind") == kind) >= most:
            raise Refused(full or busy)
        mine = STATE[key] = {} if state is None else state
        mine.update({"running": True, "kind": kind or key, "step": "starting", "error": "", "say": "", "done": 0, "started": int(time.time()), **more})
    log.note("work", f"{key} began")

    def work():
        try:
            r = fn(lambda **k: mine.update(k))
            got = after(r) if after else {"say": (r or {}).get("say", "")}
            mine.update(got or {})
        except Exception as ex:
            mine["error"] = str(ex)[:400]
            if isinstance(ex, Refused):
                log.note("work", f"{key}: {ex}", "warn")
            else:
                log.caught(f"work {key}")
        finally:
            mine.update({"running": False, "step": "", "done": int(time.time())})
            log.note("work", f"{key} ended after {mine['done'] - mine['started']} s" + (" with an error" if mine["error"] else ""))
    threading.Thread(target=work, daemon=True, name="work-" + key).start()
    return {"started": True}


def now():
    """everything in the background, running or just ended"""
    return {k: dict(v) for k, v in list(STATE.items())}
