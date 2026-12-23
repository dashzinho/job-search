"""One round: a posting's whole way, from found to sent, with nobody there.

    look      the boards and their own sites are searched
    judge     what came in is scored
    write     the best fits without a CV and a letter get them (first the ones the app can apply to itself)
    prepare   the employer's own form is found, each form read, what it asks in writing drafted
    send      what their standing rule covers is sent; without a rule nothing is
    tell      what happened, and what only they can do

Each step does what it can: one that fails is told and the next goes on. Every step may be cut off at any moment and
the next round takes it up again, because what is done is on the posting itself, not here.

The app starts a round by itself once a day when they say so (settings.json "daily", server.py asks `due`), and
`jobs.py auto run` starts one now. Only one round runs at a time on this computer, whoever started it."""
import datetime as dt, json, os, re, time
from contextlib import contextmanager

from . import ai, autopilot as P, core as C, essays, flow as F, log, resolve, store, work, writer as W

SETTINGS = C.data("settings.json")
ROUNDS = C.data("rounds.json")
DOCUMENTS = 5                  # CVs and letters written in one round, unless criteria.json auto.documents says otherwise
JUDGED = 80                    # postings scored in one round (four to a question): the rest wait for the next
AGAIN_DAYS = 2                 # a form looked at is not opened again sooner
ALREADY = 6 * 3600             # a round begun this long before the day's time counts as that day's


@contextmanager
def alone():
    """the only round on this computer. The lock is the system's own: it is gone the moment the program that holds it is"""
    os.makedirs(C.HOME, exist_ok=True)
    f = open(C.data("round.lock"), "a+")
    try:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise C.Refused("a round is running already")
        yield
    finally:
        f.close()


# ---------------------------------------------------------------- the steps

def write_some(limit, lock=None, note=lambda **k: None):
    """a CV and a letter for the best fits that have none: {"written", "refused", "left"}"""
    changed = max([os.path.getmtime(C.prof(n)) for n in ("facts.json", "projects.json", "style.md") if os.path.isfile(C.prof(n))] or [0])

    def tried_in_vain(e):          # refused before, and nothing it is written from has changed since
        was = (e.get("write_failed") or {}).get("at") or 0
        return was >= int(changed) and time.time() - was < 7 * 86400
    accounts = C.rj(C.ACCOUNTS, [])
    todo = [e for e in C.ledger() if e["state"] == "fit" and not tried_in_vain(e) and not work.running(e["id"])]
    todo.sort(key=lambda e: (not P.reachable(e, accounts), -int(e.get("fit") or 0)))
    written, refused = [], []
    for i, e in enumerate(todo[:limit]):
        note(step=f"writing the CV and the letter for {e['company']} ({i + 1} of {min(limit, len(todo))})")
        r = W.write(e["id"], lock)
        good = r.get("ok", True)
        if not good:
            rows, x = C.find(e["id"])
            x["write_failed"] = {"at": int(time.time()), "why": C.short("; ".join(r.get("refused") or [r.get("say") or ""]), 600)}
            C.save_ledger(rows)
        (written if good else refused).append({"id": e["id"], "title": e["title"], "company": e["company"]})
    return {"written": written, "refused": refused, "left": max(0, len(todo) - limit)}


def documents_a_round():
    try:
        return max(0, min(20, int((C.criteria().get("auto") or {}).get("documents", DOCUMENTS))))
    except (TypeError, ValueError):
        return DOCUMENTS


def go(limit=6, lock=None, note=lambda **k: None, by="by hand", look=True):
    """the whole round. `look=False`: only with what is there already"""
    with alone():
        began = {"at": time.strftime("%Y-%m-%d %H:%M"), "began": int(time.time()), "by": by}
        keep(began)
        store.snapshot(C.LEDGER, C.data("backup"))
        log.note("round", f"began ({by})")
        did, trouble = {}, []

        def step(name, words, fn):
            note(step=words)
            try:
                did[name] = fn()
            except C.Refused as ex:
                trouble.append(f"{name}: {C.short(ex, 200)}")
                log.note("round", f"{name}: {ex}", "warn")
            except Exception as ex:
                trouble.append(f"{name} broke: {C.short(str(ex).splitlines()[0], 160) if str(ex) else type(ex).__name__}")
                log.caught(f"round {name}")
        if look:
            step("look", "looking for new postings", lambda: F.look(note=note))
        if ai.ready():
            if any(e["state"] == "new" for e in C.ledger()):
                step("judge", "scoring what came in", lambda: F.judge_new(lock, note=note, limit=JUDGED))
            step("find", "looking for employers' own forms", lambda: resolve.run(note=note))       # before the writing: it says which ones the app can send itself
            if documents_a_round():
                step("write", "writing CVs and letters", lambda: write_some(documents_a_round(), lock, note))
        else:
            trouble.append("judge, write: " + ai.lacks(ai.chosen()[0]))
        step("prepare", "reading the forms", lambda: P.prepare(max(limit, 8), note=note, lock=lock, again_days=AGAIN_DAYS))
        if C.rule_now():
            step("send", "sending what your rule covers", lambda: P.queue(limit))
        did["unscored"] = sum(1 for e in C.ledger() if e["state"] == "new")
        b = P.board()
        needs = [{"id": r["id"], "title": r["title"], "company": r["company"], "why": r["word"]} for r in b["postings"]
                 if r["stage"] in ("needs_you", "questions") or (r["stage"] == "to_check" and (r.get("auto") or {}).get("result") == "failed")]
        res = {**began, "ended": int(time.time()), "say": tell(did, needs, b, trouble), "needs_you": needs, "counts": b["counts"], "sent_today": b["sent_today"], "trouble": trouble,
               "found": (did.get("look") or {}).get("found") or 0, "fits": (did.get("judge") or {}).get("fits", 0),
               "written": (did.get("write") or {}).get("written") or [], "not_written": (did.get("write") or {}).get("refused") or [],
               "documents_left": (did.get("write") or {}).get("left", 0), "ran": (did.get("send") or {}).get("ran") or []}
        keep(res)
        log.note("round", f"ended after {res['ended'] - res['began']} s: found {res['found']}, fits {res['fits']}, written {len(res['written'])}, tried {len(res['ran'])}, trouble {len(trouble)}")
        return res


def tell(did, needs, b, trouble):
    n = lambda k, one, many=None: f"{k} {one if k == 1 else many or one + 's'}"
    out = []
    if "look" in did and did["look"].get("nowhere"):
        out.append(did["look"]["nowhere"] + (f" {n(did['judge']['fits'], 'fit')} among those you had." if (did.get("judge") or {}).get("fits") else ""))
    elif "look" in did:
        out.append(n(did["look"]["found"], "new posting") + (f", {n(did['judge']['fits'], 'fit')}." if did.get("judge") else "."))
    if did.get("judge") and did.get("unscored"):
        out.append(f"{did['unscored']} still to be scored.")
    w = did.get("write") or {}
    if w.get("written"):
        out.append(f"{n(len(w['written']), 'CV and letter', 'CVs and letters')} written.")
    if w.get("refused"):
        out.append(f"{len(w['refused'])} could not be written from your facts: open {'it' if len(w['refused']) == 1 else 'them'} under Jobs to see why.")
    sent = [x for x in (did.get("send") or {}).get("ran") or [] if x.get("result") == "sent"]
    ready = b["counts"]["go"]
    if sent:
        out.append(f"Applied to {', '.join(x['company'] for x in sent[:4])}" + (f" and {len(sent) - 4} more" if len(sent) > 4 else "") + ".")
    elif ready:
        out.append(f"Nothing was sent: {n(ready, 'application')} can go when you say so.")
    out.append(f"{n(len(needs), 'needs', 'need')} you: " + "; ".join(f"{x['company']} ({C.short(x['why'], 140)})" for x in needs[:4]) + ("…" if len(needs) > 4 else ".") if needs else "Nothing needs you.")
    if trouble:
        why = "; ".join(t.rstrip(".") for t in trouble)
        out.append("Not done: " + why + ("" if why.endswith("…") else "."))
    return " ".join(out)


# ---------------------------------------------------------------- the rounds before, and the next one

def rounds():
    return [r for r in C.rj(ROUNDS, []) if isinstance(r, dict) and r.get("began")]


def keep(r):
    C.wj(ROUNDS, ([x for x in rounds() if x["began"] != r["began"]] + [r])[-30:])


def last():
    """the last round that came to its end (for the morning after)"""
    return next((r for r in reversed(rounds()) if r.get("ended")), None) or {"say": "No whole round has run yet (jobs.py auto run)."}


def daily():
    """{"at": "07:30", "since": when they set it} or None"""
    d = C.rj(SETTINGS, {}).get("daily")
    return d if isinstance(d, dict) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(d.get("at") or "")) else None


def set_daily(at):
    s = C.rj(SETTINGS, {})
    if not at or str(at).lower() == "off":
        s.pop("daily", None)
        C.wj(SETTINGS, s)
        return {"daily": None, "say": "No more daily round: start one yourself when you want it."}
    m = re.fullmatch(r"(\d{1,2})[:.h](\d{2})", str(at).strip())
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise C.Refused("a time of the day, like 07:30, or off")
    s["daily"] = {"at": f"{int(m[1]):02d}:{m[2]}", "since": int(time.time())}
    C.wj(SETTINGS, s)
    return {"daily": s["daily"], "say": f"A round every day at {s['daily']['at']}, while the app is running. If the computer is off then, it runs when the app starts next."}


def due(now=None):
    """is today's round still to be done? Late is fine (the computer was off); twice is not."""
    d = daily()
    if not d:
        return False
    now = now or time.time()
    h, m = map(int, d["at"].split(":"))
    slot = dt.datetime.fromtimestamp(now).replace(hour=h, minute=m, second=0, microsecond=0).timestamp()
    return slot <= now and (d.get("since") or 0) <= slot and not any(r["began"] > slot - ALREADY for r in rounds())
