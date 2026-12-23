"""The app: a local web server (standard library only) over the same functions the command line uses.

    python jobs.py serve [--port N] [--no-open]      -> http://127.0.0.1:8770

Everything the page does goes through /api, so anything else (an agent, a script) can do the same.
Security: binds to 127.0.0.1 only and answers only a request that names this host. Everything under /api needs the
app's key, kept in the file `token` in their data folder (only their own account can read it): the page has it as a
cookie, given when the app is opened through `jobs.py app` or start.bat (the address carries it once); anything else
sends it as the header X-Jobs-Token. So another account on the same computer, or a web page elsewhere, gets nothing.

What only the person switches, here in their own page: the standing "send without asking" rule, whether the app may
make accounts for them, whether a checked draft may go unread, and the mailbox it reads codes from (its password goes
from the page straight to the keychain and is never given back). These calls are the page's; an agent working for the
person never makes them (SKILL.md), and where a host program can check a spoken yes, it asks through that instead."""
import hmac, json, mimetypes, os, re, secrets, subprocess, sys, threading, time, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS

from . import ai, assist as A, core as C, feeds, flow as F, geo as G, interview as I, log, sources as SRC, store, update as U, work, writer as W
from .base import _free, _write

PORT = int(os.environ.get("JOBS_PORT") or 8770)
STATIC = os.path.join(C.DIR, "static")
LOCK = threading.RLock()        # one change at a time
PROFILE_FILES = {"layout": "layout.json", "criteria": "criteria.json", "answers": "answers.json", "facts": "facts.json", "projects": "projects.json", "style": "style.md"}
SWITCHES = ("auto", "mail")        # in criteria.json too, but set by routes of their own only: a page opened before a switch was turned must not turn it back


class Bad(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def brief(e, accounts=None):
    """a posting as a list shows it: everything but its text"""
    from . import autopilot as P
    tier, via = C.how_of(e, accounts)
    return {**{k: v for k, v in e.items() if k not in ("text", "_how")}, "region": C.region_of(e.get("location")), "apply_via": via, "apply_tier": tier,
            "has_documents": bool(e.get("cv") and os.path.isfile(e.get("cv") or "")),
            **({"next": P.next_of(e, accounts)} if e["state"] in C.OPEN_FITS else {}),
            **({"stage": C.stage_of(e), "history": C.history_of(e), "waiting_days": C.waiting_days(e), "follow_up_due": C.follow_up_due(e)} if e.get("state") == "applied" else {})}


def last_round():
    from . import rounds
    r = rounds.last()
    return {**{k: r.get(k) for k in ("at", "say", "needs_you", "ran", "written")}, "running": auto_now()["running"] == "run", "daily": rounds.daily()}


def summary():
    rows = C.ledger()
    counts = {s: 0 for s in C.STATES}
    for e in rows:
        counts[e["state"]] = counts.get(e["state"], 0) + 1
    setup = C.cmd_setup(NS())
    answers = C.rj(C.ANSWERS, {})
    sent = [e for e in rows if e["state"] == "applied"]
    return {"counts": counts, "in_progress": sum(1 for e in sent if C.stage_of(e) != "closed"), "follow_up": sum(1 for e in sent if C.follow_up_due(e)),
            "stages": [{"key": k, "name": n} for k, n in C.STAGES], "outcomes": list(C.OUTCOMES), "follow_up_days": int(C.criteria().get("follow_up_days") or 10), "regions": [{"key": k, "name": n, "note": note} for k, n, note, _ in C.regions()],
            "rubric": C.rubric(), "min_fit": int(C.criteria().get("min_fit", 70)), "exclude": C.criteria().get("exclude") or [],
            "setup_to_do": setup["to_do"], "rule": C.rule_now(), "hosted": C.HOST is not None,
            "answers_missing": [k for k, v in answers.items() if not k.startswith("_") and not str(v).strip()],
            "questions_open": [q for q, v in (answers.get("_questions") or {}).items() if not str(v).strip()],
            "judging": W.STATE.get("judge"), "sourcing": W.STATE.get("sources"), "drafts": {k: W.STATE.get("draft-" + k) for k in ("profile", "criteria")},
            "proposals": [k for k in ("profile", "criteria") if A.proposal(k)], "name": (C.facts().get("name") or "").split(" ")[0],
            "update": U.state(), "writer": ai.name(), "writer_here": bool(ai.name()) and ai.here(ai.chosen()[0]), "writing": {k: v for k, v in work.now().items() if v.get("running") and v.get("kind") == "write"},
            "round": last_round(), "auto": auto_now(), "search": dict(C.PROGRESS), "home": C.HOME, "folder": C.jobs_folder()}


def postings(q):
    rows = C.ledger()
    accounts = C.rj(C.ACCOUNTS, [])
    states = set(filter(None, (q.get("state") or "").split(",")))
    text = C.fold(q.get("q") or "")
    out = []
    for e in rows:
        if states and e["state"] not in states:
            continue
        if q.get("source") and e.get("source") != q["source"]:
            continue
        if text and text not in C.fold(" ".join(str(e.get(k) or "") for k in ("title", "company", "location", "why"))):
            continue
        b = brief(e, accounts)
        if q.get("region") and b["region"] != q["region"]:
            continue
        out.append(b)
    order = q.get("sort") or "fit"
    if order == "easy":
        out.sort(key=lambda b: (b["apply_tier"], -(b.get("fit") or 0)))
    elif order == "new":
        out.sort(key=lambda b: -(b.get("found") or 0))
    else:
        out.sort(key=lambda b: (-(b.get("fit") if b.get("fit") is not None else -1), -(b.get("found") or 0)))
    total = len(out)
    limit = max(1, min(2000, int(q.get("limit") or 300)))
    return {"postings": out[:limit], "total": total, "sources": sorted({e.get("source") or "" for e in rows})}


def posting(pid):
    rows, e = C.find(pid)
    b = brief(e)
    b["text"] = e.get("text") or ""
    folder = e.get("folder") or ""
    b["writing"] = W.STATE.get(e["id"])
    b["files"] = sorted(n for n in os.listdir(folder)) if folder and os.path.isdir(folder) else []
    b["cv_beside_facts"] = C.beside_facts(e)
    if e["state"] in ("ready", "needs_him"):
        b["to_copy"] = C.to_copy(e)
    b["site_notes"] = C.notes_of(C.host_of((e.get("apply") or {}).get("url") or e.get("url") or "")) or None if (e.get("apply") or {}).get("url") or e.get("url") else None
    return b


def set_state(pid, state, **more):
    rows, e = C.find(pid)
    e.update({"state": state, **more})
    C.save_ledger(rows)
    return brief(e)


def auto_now():
    """what the autopilot is doing now ("running": a posting id, "prepare", "session"...), and how the last thing ended"""
    s = work.STATE.get("auto") or {}
    return {"running": s.get("what", "") if s.get("running") else "", "step": s.get("step", "") if s.get("step") != "starting" else "", "last": s.get("last"), "done": s.get("done") or 0}


def run_auto(what, fn):
    """one long thing at a time, in the background: a form filled, the forms looked at, a sitting"""
    def go(note):
        try:
            return fn(note)
        except C.Refused as ex:                                       # an answer, not a fault: the page shows it like any other
            return {"ok": False, "error": str(ex)[:400]}
        except Exception as ex:
            log.caught(f"autopilot {what}")
            return {"ok": False, "error": str(ex)[:400]}
    return started("auto", go, busy="the autopilot is busy: one thing at a time", what=what, last=None, after=lambda r: {"last": {"what": what, **(r or {})}})


def started(key, fn, **more):
    """work.start, where "busy" is the page's 409"""
    if work.running(key):
        raise Bad(more["busy"], 409)
    return work.start(key, fn, **more)


def autopilot(seg, body):
    from . import autopilot as P, autostart, rounds
    act = seg[1] if len(seg) > 1 else ""
    if act == "prepare":
        return run_auto("prepare", lambda note: P.prepare(int(body.get("limit") or 8), note=note, lock=LOCK))
    if act == "session":
        return run_auto("session", lambda note: P.session(int(body.get("limit") or 6), note=note, yes=body.get("send") is True, ids=body.get("ids")))
    if act == "signin":
        return run_auto("signin", lambda note: P.signin(str(body.get("at") or "")))
    if act == "run":
        return run_auto("run", lambda note: rounds.go(int(body.get("limit") or 6), lock=LOCK, note=note, by="the app's page"))
    if act == "daily":
        with LOCK:
            return rounds.set_daily(body.get("at"))
    if act == "autostart":
        return autostart.switch(body.get("on") is True)
    if act == "alone":
        with LOCK:
            return P.set_alone(str(body.get("what") or ""), body.get("value"))
    if act == "trust":
        with LOCK:
            return P.trust(str(body.get("system") or ""))
    if act == "mail":
        with LOCK:
            return P.set_mail(str(body.get("host") or ""), str(body.get("user") or ""), str(body.get("password") or "") or None, body.get("port"))
    if act == "rule":
        with LOCK:
            return C.rule_here(body.get("a_day"), body.get("days"))
    raise Bad("no such thing", 404)


def run_search(body):
    feeds.searches(C.criteria(), body.get("query") or "")            # nothing to search for is said at once, not in the background
    def go(note):
        r = F.look(body.get("query") or "", body.get("region") or "", body.get("source") or "", int(body.get("days") or 0), note=lambda **k: C.progress(k["step"]))
        note(say=r["say"], errors=r["errors"])
        if body.get("judge") and ai.ready() and C.rubric():        # the same go: what came in is scored
            j = F.judge_new(LOCK, note=lambda **k: C.progress(k.get("step") or "scoring") if k.get("step") else None)
            note(say=(C.PROGRESS["say"] + " " + j["say"]).strip())
    return started("search", go, busy="a search is already running", state=C.PROGRESS, found=0, errors=[], after=lambda r: {})


def profile_get():
    try:
        with open(C.prof(PROFILE_FILES["style"]), encoding="utf-8-sig", errors="replace") as f:
            style = f.read()
    except FileNotFoundError:
        style = ""
    return {**{k: C.rj(C.prof(n), {}) for k, n in PROFILE_FILES.items() if k != "style"}, "criteria": C.criteria(), "style": style}


def profile_put(which, body, part=False):
    """a part of the profile as the page sends it: whole, or (part) only the keys it changed, onto what is there by now"""
    if which not in PROFILE_FILES or part and which in ("answers", "style"):
        raise Bad("no such part of the profile", 404)
    path = C.prof(PROFILE_FILES[which])
    if which == "style":
        C.save_profile(path, str(body.get("text") or ""))
        return {"saved": which}
    value, there = body.get("value"), C.rj(path, {})
    if not isinstance(value, dict):
        raise Bad("value must be an object")
    if part:
        value = {**there, **value}
    if which == "layout":
        value = {k: v for k, v in value.items() if k in ("design", "accent", "sections", "titles", "headline", "letter", "pages", "paper")}
        if there.get("own_file"):
            value["own_file"] = there["own_file"]               # chosen through a route of its own, which looks into the file
    if which == "criteria":
        value = {**{k: v for k, v in value.items() if k not in SWITCHES}, **{k: there[k] for k in SWITCHES if k in there}}
        for d in value.get("rubric") or []:
            if not isinstance(d, dict) or not d.get("key") or not isinstance(d.get("weight", 1), (int, float)):
                raise Bad("each rubric dimension needs a key and a numeric weight")
        try:
            value["min_fit"] = int(value.get("min_fit", 70))
            if value.get("follow_up_days") not in (None, ""):
                value["follow_up_days"] = int(value["follow_up_days"])
        except (TypeError, ValueError):
            raise Bad("the lowest fit to keep and the days before a follow-up are whole numbers")
        if not 0 <= value["min_fit"] <= 100:
            raise Bad("the lowest fit to keep is between 0 and 100")
    C.save_profile(path, value)
    return {"saved": which, **({"passed_over": C.sweep()} if which == "criteria" else {})}


def api(method, path, q, body):
    """(status, result). One place for every route, so the page and any other caller see the same thing."""
    seg = [urllib.parse.unquote(s) for s in path.strip("/").split("/")][1:]      # after "api"
    a = seg[0] if seg else ""
    if method == "GET":
        if a == "ping":      # which app answers here, and on whose data
            return {"home": C.HOME, "pid": os.getpid()}
        if a == "summary":
            return summary()
        if a == "postings" and len(seg) == 1:
            return postings(q)
        if a == "postings" and len(seg) == 2:
            return posting(seg[1])
        if a == "map":            # the open postings by place
            states = set(filter(None, (q.get("state") or "fit,ready,needs_him").split(",")))
            return G.points([e for e in C.ledger() if e["state"] in states], LOCK)
        if a == "next":
            return C.cmd_next(NS())
        if a == "profile":
            return profile_get()
        if a == "setup":
            return C.cmd_setup(NS())
        if a == "interview":
            return I.state()
        if a == "materials":
            return {"materials": A.index(), "drafts": {k: W.STATE.get("draft-" + k) for k in ("profile", "criteria")},
                    "proposals": {k: A.proposal(k) for k in ("profile", "criteria")}, "writer": ai.name()}
        if a == "sites":
            return {**C.cmd_board(NS(what="list", name="", url="", file="")), "looking": W.STATE.get("sources"), "suggested": SRC.last(), "boards": feeds.state(), "country": feeds.land(C.criteria())}
        if a == "accounts":
            return {"accounts": C.rj(C.ACCOUNTS, [])}
        if a == "search":
            return dict(C.PROGRESS)
        if a == "work":                                           # everything in the background, running or just ended
            return {"work": work.now()}
        if a == "status":
            return C.cmd_status(NS())
        if a == "auto":
            return auto_now()
        if a == "autopilot":
            from . import autopilot as P, autostart, rounds
            return {**P.board(), "daily": rounds.daily(), "autostart": autostart.on(), "documents": rounds.documents_a_round(), "run": auto_now(), "writer": ai.name()}
        if a == "update":                                         # a newer version? (asked on GitHub now)
            return U.check(now=True)
        if a == "ai":                                             # which AI writes: the choices, or what one of them offers
            return {"models": ai.models(q.get("of") or ""), "old": ai.old(q.get("of") or "")} if len(seg) == 2 and seg[1] == "models" else ai.state()
        raise Bad("no such thing", 404)
    if a == "update" and method == "POST":        # the person's yes: git pull, then the app starts again
        with LOCK:
            if any(v.get("running") for v in work.now().values()) or C.PROGRESS["running"]:
                raise C.Refused("something is running: update when it is done")
            r = U.take()
        threading.Thread(target=again, daemon=True).start()
        return r
    if a == "ai" and method == "POST":            # it may ask a server far away: not under the lock
        if len(seg) == 2 and seg[1] == "test":
            return ai.test()
        if "backup" in body:
            return ai.set_backup(body["backup"])
        return ai.choose(body.get("use"), model=body.get("model"), secret=body.get("key"), address=body.get("address"), forget=body.get("forget") is True)
    if a == "interview" and method == "POST":     # setting up by talking (the model call is slow: not under the lock)
        if len(seg) == 2 and seg[1] == "files":
            return I.files_added(body.get("names"), LOCK)
        if len(seg) == 2 and seg[1] == "restart":
            return I.restart()
        return I.turn(body.get("text"), LOCK)
    if a == "ask" and method == "POST":           # a sentence from the person -> actions (the model call is slow: not under the lock)
        return F.ask(body.get("text"), LOCK, run_search)
    if a == "postings" and len(seg) == 3 and seg[2] == "auto" and method == "POST":      # minutes long: not under the lock
        from . import autopilot as P
        pid = C.find(seg[1])[1]["id"]
        if body.get("send") is True:                                # "Send it for me", pressed in the page: their yes to this one. Sent with no window.
            with LOCK:
                P.said_yes(pid)
            return run_auto(pid, lambda note: P.one(pid, wait=True, review=False))
        return run_auto(pid, lambda note: P.one(pid, dry=bool(body.get("dry")), show=True, wait=True))
    if a == "postings" and len(seg) == 3 and seg[2] == "draft" and method == "POST":
        from . import essays
        pid = C.find(seg[1])[1]["id"]
        return run_auto("draft " + pid, lambda note: essays.draft(pid, LOCK, note=note))
    if a == "autopilot" and method == "POST":
        return autopilot(seg, body)
    with LOCK:
        if a == "postings" and len(seg) == 1 and method == "POST":
            if not (body.get("title") and body.get("company")):
                raise Bad("a posting needs at least a title and a company")
            rows = C.ledger()
            e, new = C.put(rows, body.get("url") or "", body["title"], body["company"], body.get("location") or "", body.get("source") or "added by hand", body.get("text") or "")
            if new:
                C.save_ledger(rows)
            return {"id": e["id"], "state": e["state"], "already": not new, "why": e.get("why")}
        if a == "postings" and len(seg) == 3 and method == "POST":
            pid, act = seg[1], seg[2]
            if act == "write":       # the CV and the letter, written here, checked, drawn (in the background)
                return W.start(pid, LOCK)
            if act == "judge":
                sc = body.get("scores") or {}
                return C.cmd_judge(NS(id=pid, fit=body.get("fit"), scores=",".join(f"{k}={v}" for k, v in sc.items()), out=body.get("out") or "", why=body.get("why") or "judged by hand"))
            if act == "decline":
                return C.cmd_decline(NS(id=pid, why=body.get("why") or ""))
            if act == "restore":
                rows, e = C.find(pid)
                C.restore(e)
                C.save_ledger(rows)
                return brief(e)
            if act == "applied":      # the person applied themselves and says so
                rows, e = C.find(pid)
                C.mark_applied(e, "by hand, marked in the app", body.get("note") or "")
                C.save_ledger(rows)
                return brief(e)
            if act == "stage":        # where an application stands, or something that happened on it
                C.cmd_stage(NS(id=pid, stage=body.get("stage") or "", event=body.get("event") or "", note=body.get("note") or "", when=body.get("when") or "", outcome=body.get("outcome") or ""))
                return brief(C.find(pid)[1])
            if act == "answer":       # their answer to a question of this posting's form: for this posting, or (a fact about them) for every form
                q = " ".join(str(body.get("question") or "").split())[:300]
                if not q:
                    raise Bad("which question?")
                if body.get("everywhere"):
                    from . import autofill
                    C.cmd_answers(NS(what="set-question", key=q, value=[str(body.get("value") or "")], posting=""))
                    std = autofill.standard(q)              # the same thing asked in other words on the next form is answered too
                    if std and std in C.answers_now() and not str(C.answers_now().get(std) or "").strip():
                        C.cmd_answers(NS(what="set", key=std, value=[str(body.get("value") or "")], posting=""))
                else:
                    C.cmd_answers(NS(what="set-question", key=q, value=[str(body.get("value") or "")], posting=pid))
                rows, e = C.find(pid)
                from . import autopilot as P
                if e["state"] == "needs_him" and e.get("form_questions") and not P.still_open(e):      # nothing of its form waits for them any more
                    e.update({"state": "ready", "needs": ""})
                    C.save_ledger(rows)
                return brief(e)
            if act == "needs":
                return C.cmd_needs_him(NS(id=pid, why=body.get("why") or "needs you", at=body.get("at") or ""))
            if act == "note":
                rows, e = C.find(pid)
                e["note"] = str(body.get("note") or "")[:2000]
                C.save_ledger(rows)
                return brief(e)
            if act == "open-folder":
                rows, e = C.find(pid)
                folder = e.get("folder") or ""
                if not os.path.isdir(folder):
                    raise Bad("no folder for this posting yet", 404)
                os.startfile(folder) if hasattr(os, "startfile") else webbrowser.open("file://" + folder)
                return {"opened": folder}
            raise Bad("no such action", 404)
        if a == "materials" and method == "POST" and len(seg) == 1:      # a file (base64) or pasted text
            import base64
            try:
                data = base64.b64decode(body["data"], validate=True) if body.get("data") else None
            except (ValueError, TypeError):
                raise Bad("that file did not arrive whole: try adding it again")
            return A.add(body.get("name") or "notes", data, body.get("kind") or "", body.get("text"))
        if a == "own-file" and method == "POST":
            return C.use_own_file(body.get("name"))
        if a == "materials" and len(seg) == 2 and method == "DELETE":
            return A.remove(seg[1])
        if a == "materials" and len(seg) == 3 and seg[2] == "kind" and method == "POST":
            return A.set_kind(seg[1], body.get("kind"))
        if a == "draft" and len(seg) == 2 and seg[1] in ("profile", "criteria") and method == "POST":
            return A.start(seg[1], LOCK, **({"goal": str(body.get("goal") or "")} if seg[1] == "criteria" else {}))
        if a == "accept" and len(seg) == 2 and seg[1] in ("profile", "criteria") and method == "POST":
            r = A.accept_profile(body) if seg[1] == "profile" else A.accept_criteria(body)
            I.accepted(seg[1])
            return r
        if a == "search" and method == "POST":
            return run_search(body)
        if a == "judge" and method == "POST":         # the app scores what waits, by itself
            return F.start_judge(LOCK)
        if a == "rejudge" and method == "POST":
            return C.cmd_rejudge(NS(above=int(body.get("above") or 55)))
        if a == "profile" and len(seg) == 2 and method in ("PUT", "POST"):
            return profile_put(seg[1], body)
        if a == "profile" and len(seg) == 2 and method == "PATCH":
            return profile_put(seg[1], body, part=True)
        if a == "answers" and method == "POST":
            if body.get("question"):
                return C.cmd_answers(NS(what="set-question", key=body["question"], value=[str(body.get("value") or "")], posting=""))
            return C.cmd_answers(NS(what="set", key=body.get("key"), value=[str(body.get("value") or "")], posting=""))
        if a == "sources" and len(seg) == 2 and seg[1] == "key" and method == "POST":        # a free key for a built-in board, pasted by the person
            return {"boards": feeds.set_key(body.get("name") or "", body.get("key"), forget=body.get("forget") is True)}
        if a == "sources" and len(seg) == 2 and seg[1] == "suggest" and method == "POST":     # boards and employers that fit them, each one tried
            return SRC.start(LOCK)
        if a == "sites" and method == "POST" and len(seg) == 1:
            return C.cmd_board(NS(what="add", name=body.get("name") or "", url=body.get("url") or "", file=""))
        if a == "sites" and len(seg) == 2 and method == "DELETE":
            return C.cmd_board(NS(what="remove", name=seg[1], url="", file=""))
        if a == "sites" and len(seg) == 3 and seg[2] == "read" and method == "POST":
            return C.cmd_board(NS(what="read", name=seg[1], url="", file=""))
        if a == "rule" and len(seg) == 2 and seg[1] == "stop" and method == "POST":
            return C.cmd_allow(NS(what="stop", a_day=0, until="", confirm=""))
        if a == "export" and method == "POST":
            return C.book()
    raise Bad("no such thing", 404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"      # on Windows "reuse" lets a second program take a port that is in use: never
    daemon_threads = True
    request_queue_size = 128                   # the page asks for a dozen files at once: with Python's 5, Windows refuses the rest and a script is missing


class Handler(BaseHTTPRequestHandler):
    server_version = "JobSearch"

    def log_message(self, *a):
        pass

    def send(self, code, body, kind="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def keyed(self):
        """does it carry the app's key? (the page's cookie, or a program's header)"""
        given = self.headers.get("X-Jobs-Token") or ""
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == cookie_name(self.server.server_address[1]):
                given = given or v
        return bool(given) and hmac.compare_digest(given.encode(), token().encode())

    def handle_any(self, method):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if not self.local():
                raise Bad("this app answers on 127.0.0.1 only", 403)
            if u.path in ("/", "") and q.get("t"):                      # opened by jobs.py app: the key becomes the page's cookie, and leaves the address
                if not hmac.compare_digest(q["t"].encode(), token().encode()):
                    raise Bad("this address carries an old key: open the app with start.bat", 403)
                self.send_response(302)
                self.send_header("Location", "/")
                self.send_header("Set-Cookie", f"{cookie_name(self.server.server_address[1])}={token()}; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if u.path.startswith("/api/") and not self.keyed():
                if method != "GET":
                    self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 22_000_000))
                raise Bad("this page has no key to the app yet: open the app with start.bat (or python jobs.py app)", 401)
            if u.path.startswith("/api/preview/") and method == "GET":      # how their documents look, drawn from their facts
                look = {k: q[k] for k in ("design", "accent") if q.get(k)}
                return self.send(200, C.preview("letter" if "letter" in u.path else "cv", look), "application/pdf")
            if u.path.startswith("/api/file/") and method == "GET":
                return self.file(u.path, q)
            if u.path.startswith("/api/"):
                body = {}
                if method != "GET":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > 22_000_000:
                        raise Bad("too large", 413)
                    raw = self.rfile.read(n) if n else b""
                    try:
                        body = json.loads(raw.decode("utf-8")) if raw.strip() else {}
                    except ValueError:
                        raise Bad("the request could not be read (it is not JSON)")
                    if not isinstance(body, dict):
                        raise Bad("the body is a JSON object")
                res = api(method, u.path, q, body)
                return self.send(200, {"ok": res.pop("ok", True) if isinstance(res, dict) else True, **res})
            if method != "GET":
                raise Bad("no such thing", 404)
            name = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
            full = os.path.normpath(os.path.join(STATIC, name))
            if not full.startswith(os.path.normpath(STATIC)) or not os.path.isfile(full):
                raise Bad("not found", 404)
            with open(full, "rb") as f:
                return self.send(200, f.read(), mimetypes.guess_type(full)[0] or "application/octet-stream")
        except Bad as ex:
            self.send(ex.code, {"ok": False, "error": str(ex)})
        except Exception as ex:
            if type(ex).__name__ in ("Refused", "AppError"):
                return self.send(400, {"ok": False, "error": str(ex)})
            log.caught(f"{method} {u.path}")
            self.send(500, {"ok": False, "error": f"Something went wrong inside the app ({type(ex).__name__}: {str(ex)[:300]})"})

    def file(self, path, q):
        """a document of one posting (its CV, its letter): /api/file/ID/NAME, only from that posting's own folder"""
        m = re.match(r"^/api/file/([0-9a-f]{4,16})/([^/\\]+)$", urllib.parse.unquote(path))
        if not m:
            raise Bad("not found", 404)
        _, e = C.find(m.group(1))
        folder = os.path.normpath(e.get("folder") or "")
        full = os.path.normpath(os.path.join(folder, m.group(2)))
        if not e.get("folder") or os.path.dirname(full) != folder or not os.path.isfile(full):
            raise Bad("not found", 404)
        with open(full, "rb") as f:
            self.send(200, f.read(), mimetypes.guess_type(full)[0] or "application/octet-stream")

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def do_PUT(self):
        self.handle_any("PUT")

    def do_PATCH(self):
        self.handle_any("PATCH")

    def do_DELETE(self):
        self.handle_any("DELETE")


SERVER = {}


def token():
    """the app's key: made once, kept where only their own account can read it"""
    path = C.data("token")
    try:
        with _free(lambda: open(path, encoding="ascii")) as f:
            t = f.read().strip()
        if len(t) >= 20:
            return t
    except FileNotFoundError:                    # only then: a new key locks out every page that is open
        pass
    t = secrets.token_urlsafe(24)
    _write(path, t)
    return t


def cookie_name(port):
    return f"jobs{port}"            # two copies of the app on two ports keep two keys


def again():
    """the app, started again with its new code on the same address; this one makes room"""
    time.sleep(1)
    port = SERVER["srv"].server_address[1]
    quiet = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, os.path.join(C.ROOT, "jobs.py"), "serve", "--no-open", "--port", str(port), "--wait"], cwd=C.ROOT,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet)
    SERVER["srv"].shutdown()


def every_day(stop, pause=30):
    """the daily round, for as long as the app runs; and once a day, whether a newer version is out"""
    from . import rounds
    while not stop.wait(pause):
        try:
            U.check()
        except Exception:
            log.caught("update check")
        try:
            if rounds.due() and not work.running("auto") and not C.PROGRESS["running"]:
                run_auto("run", lambda note: rounds.go(lock=LOCK, note=note, by="the daily round"))
        except Exception:
            log.caught("the daily round")


def main(argv=()):
    argv = list(argv)
    port = PORT
    if "--port" in argv:
        port = int(argv[argv.index("--port") + 1])
    srv = None
    for _ in range(40 if "--wait" in argv else 0):            # started again after an update: the old one is still making room
        try:
            srv = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            time.sleep(0.5)
    for p in range(port, port + 20) if srv is None else ():
        try:
            srv = Server(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("no free port near " + str(port))
    SERVER["srv"] = srv
    url = f"http://127.0.0.1:{port}/"
    store.snapshot(C.LEDGER, C.data("backup"))
    C.wj(C.data("server.json"), {"url": url, "port": port, "pid": os.getpid(), "started": int(time.time())})
    print(f"Job search is running at {url}  (close this window to stop)", flush=True)
    if "--no-open" not in argv:
        threading.Timer(0.6, lambda: webbrowser.open(url + "?t=" + token())).start()
    threading.Thread(target=every_day, args=(threading.Event(),), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if C.rj(C.data("server.json"), {}).get("pid") == os.getpid():
            try:
                os.remove(C.data("server.json"))
            except OSError:
                pass
