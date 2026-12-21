"""Applications filled, and when the person's yes holds also sent, without an agent clicking through the form.

    python jobs.py auto ID [--dry] [--show | --headless] [--yes] [--wait] [--again]
                                   one posting that has its CV and letter. What happens depends on whose yes there is:
                                     their yes holds (a standing rule, or yes to this posting)  -> filled and sent
                                     no yes                                                      -> filled in a window; they read it and press the button themselves
                                     --dry                                                       -> filled, a picture taken, nothing pressed
                                   --yes: "they said yes to this one in this chat". Only counts where nothing else can check a yes.
    python jobs.py auto check [--limit N]   opens the form of each ready posting, types nothing, and says which can go by themselves
                                   and which questions only the person can answer (asked once, used on every later form)
    python jobs.py auto queue [--limit N]   every ready posting the standing rule covers, one after the other, slowly
    python jobs.py auto status     what ran, what is left today

This file decides whether a form may be sent and keeps the books; the browser is formfill.py, run as its own program,
which knows nothing of rules and only does the mode it is given. The pace is kept small on purpose (criteria.json `auto`:
a_day 6, per_site_a_day 2, gap_minutes 4): few forms, far apart, is what keeps an applicant welcome.

Never automated: LinkedIn, Indeed, Xing and the job boards themselves (their terms forbid it and the person's account
there matters more than one application), and sites that want an account first (Workday and the like): those stay
with the person and their agent."""
import datetime as dt, json, os, random, re, subprocess, sys, time
from types import SimpleNamespace as NS

from . import autofill, core as C

LOG = C.data("auto.json")
LOCK = C.data("auto.lock")
NEVER = r"linkedin\.|indeed\.|xing\.|glassdoor\.|efinancialcareers\.|stepstone\.|monster\.|jobs\.ch|jobup\.ch"
WORKER = os.path.join(C.DIR, "formfill.py")


def limits():
    a = C.criteria().get("auto") or {}
    num = lambda k, d, lo, hi: max(lo, min(hi, int(a.get(k, d) or d)))
    return {"a_day": num("a_day", 6, 1, 15), "per_site_a_day": num("per_site_a_day", 2, 1, 5), "gap_minutes": num("gap_minutes", 4, 1, 120), "headless": a.get("headless", True) is not False}


def log():
    return [x for x in C.rj(LOG, []) if isinstance(x, dict)][-400:]


def note(host, jid, mode, result):
    C.wj(LOG, log() + [{"at": int(time.time()), "day": dt.date.today().isoformat(), "host": host, "id": jid, "mode": mode, "result": result}])


def pace(host, sending):
    """(seconds still to wait before this site may be opened, why it may not be opened at all today or '')"""
    L, rows, today = limits(), log(), dt.date.today().isoformat()
    sent = [x for x in rows if x.get("day") == today and x.get("result") in ("sent", "unsure") and x.get("mode") == "send"]
    if sending and len(sent) >= L["a_day"]:
        return 0, f"{L['a_day']} applications were sent by themselves today: that is the day's limit (criteria.json auto.a_day)"
    if sending and sum(1 for x in sent if x.get("host") == host) >= L["per_site_a_day"]:
        return 0, f"{L['per_site_a_day']} applications went to this employer's site today already: more in one day looks like a machine"
    site = host.split("~")[0].split(".")[-2:] if host else []
    last = max([x["at"] for x in rows if x.get("host", "").split("~")[0].split(".")[-2:] == site] or [0])
    gap = L["gap_minutes"] * 60 if sending else 30
    return max(0, int(last + gap - time.time())), ""


def can(packet, window=False):
    """why this posting is not filled by itself, or ''. `window`: the person is at a window, where a sign-in is theirs to take"""
    url, fam = packet.get("start_at") or "", packet.get("family") or ""
    if not re.match(r"https?://", url):
        return "it has no address to apply at"
    if re.search(NEVER, packet.get("host") or "") or fam == "linkedin":
        return "applications on a job board or a network (LinkedIn and the like) are never automated: their terms forbid it, and your account there matters more than one application. Use the employer's own site when the posting has one."
    if fam in C.ACCOUNT and not packet.get("account_here") and not window:
        return f"this site ({fam}) wants an account of yours first: jobs.py auto ID --show opens it in a window where they sign in or make it themselves, and the form is filled from there on"
    return ""


def twin_sent(rows, e):
    f = C.firm(e.get("company"))
    return next((x for x in rows if x["id"] != e["id"] and x["state"] == "applied" and C.same_title(x.get("title"), e.get("title"))
                 and (C.fold(x.get("company")) == C.fold(e.get("company")) or (f and f & C.firm(x.get("company"))))), None)


def locked():
    try:
        at, pid = open(LOCK).read().split()
        if time.time() - float(at) < 45 * 60:
            return True
    except (OSError, ValueError):
        pass
    return False


def worker(job, seconds):
    """run the browser program on one job and give back what it printed"""
    try:
        import playwright  # noqa: F401
        exe = sys.executable
    except ImportError:
        exe = C.python_with("playwright")
    os.makedirs(C.data("auto"), exist_ok=True)
    path = C.data("auto", f"job-{job['packet']['id']}.json")
    C.wj(path, job)
    with open(LOCK, "w") as f:
        f.write(f"{time.time()} {os.getpid()}")
    try:
        r = subprocess.run([exe, WORKER, path], capture_output=True, timeout=seconds, text=True, encoding="utf-8", errors="replace",
                           **({"creationflags": 0x08000000} if os.name == "nt" and job.get("headless") else {}))
        line = (r.stdout or "").strip().splitlines()[-1:] or [""]
        try:
            return json.loads(line[0])
        except ValueError:
            err = (r.stderr or "").strip().splitlines()[-1:]
            return {"result": "failed", "why": "the browser run gave no answer" + (": " + err[0][:200] if err else "")}
    except subprocess.TimeoutExpired:
        return {"result": "failed", "why": "the browser run took too long and was stopped"}
    finally:
        for p in (path, LOCK):
            try:
                os.remove(p)
            except OSError:
                pass


def keep(jid, **what):
    rows, e = C.find(jid)
    e["auto"] = {"at": time.strftime("%Y-%m-%d %H:%M"), **{k: v for k, v in what.items() if v not in (None, "", [])}}
    C.save_ledger(rows)


def asked(jid, qs, checked=None):
    """what a form asked: kept on the posting; what is a fact about the person goes to their answers, to be given once for every form"""
    qs = [{"question": " ".join(q["question"].split())[:300], "kind": q.get("kind") or "short", "options": q.get("options") or [], "theirs": bool(q.get("theirs"))} for q in qs]
    rows, e = C.find(jid)
    e["form_questions"] = qs
    if checked is not None:
        e["form_checked"] = checked
    C.save_ledger(rows)
    once = [q["question"] for q in qs if q["kind"] != "write" and not q["theirs"]]
    if once:
        d = C.rj(C.ANSWERS, {})
        for q in once:
            d.setdefault("_questions", {}).setdefault(q, "")
        C.wj(C.ANSWERS, d)
    return qs


def still_open(e, packet=None):
    """the questions of this posting's form that nothing of theirs answers yet"""
    qs = e.get("form_questions") or []
    if not qs:
        return []
    ans = C.rj(C.ANSWERS, {})
    p = autofill.profile({"him": {}, "answers": {k: v for k, v in ans.items() if not k.startswith("_")},
                          "form_answers": {**(ans.get("_questions") or {}), **(e.get("form_answers") or {})}})
    out = []
    for q in qs:
        if q.get("theirs"):
            out.append(q)
            continue
        d = autofill.decide({"n": 0, "kind": "select" if q.get("options") else "area" if q.get("kind") == "write" else "text", "label": q["question"], "name": "", "type": "", "required": True, "seen": True,
                             "options": q.get("options") or [], "value": ""}, p)
        if d["do"] == "ask":
            out.append(q)
    return out


def one(jid, dry=False, show=None, yes=False, wait=False, again=False, review=True, minutes=20):
    """one posting through its form. Returns what happened, in words the person can be told."""
    packet = C.cmd_apply(NS(id=jid, confirm="", ask=False))
    if packet.get("none"):
        return packet
    jid = packet["id"]
    rows, e = C.find(jid)
    why = can(packet, window=bool(show) or (not dry and not packet.get("may_send") and review))
    if why:
        raise C.Refused(why)
    if not again and twin_sent(rows, e):
        raise C.Refused(f"an application for the same role at {e['company']} was already sent ({twin_sent(rows, e).get('applied_on', '')}): --again if this is truly another opening")
    if locked():
        raise C.Refused("another form is being filled right now: one at a time")
    packet["country"] = ""
    alone = C.gate() is None and not os.environ.get("JOBS_HOST")           # nothing here can check a yes: the chat is where it is given
    may = bool(packet.get("may_send")) or (yes and alone)
    mode = "dry" if dry else "send" if may else "review" if review else "dry"
    drafts = packet.pop("form_drafts", None) or {}
    if mode == "review":                                                    # they read the whole form in the window before they send it: a checked draft may stand there
        packet["form_answers"] = {**drafts, **(packet.get("form_answers") or {})}
    L = limits()
    headless = False if mode == "review" else (not show if show is not None else L["headless"])
    left, never = pace(packet["host"], mode == "send")
    if never:
        raise C.Refused(never)
    if left:
        if not wait:
            raise C.Refused(f"this site was opened a moment ago: again in {left // 60 + 1} minutes (--wait waits here). Forms far apart is what keeps you welcome there.")
        time.sleep(left + random.uniform(2, 20))
    job = {"packet": packet, "mode": mode, "headless": headless, "home": C.HOME, "shots": e.get("folder") or C.data("auto"), "wait_minutes": minutes}
    r = worker(job, (minutes + 12) * 60 if mode == "review" else 600)
    res, word = r.get("result"), r.get("why") or ""
    note(packet["host"], jid, mode, res)
    base = {"id": jid, "title": e["title"], "company": e["company"], "result": res, "mode": mode, "filled": len(r.get("filled") or []), "left_empty": [x["field"] for x in r.get("left") or []][:12],
            "never_touched": r.get("traps") or 0, "picture": r.get("shot") or None, "at": r.get("at") or None}
    if res == "sent":
        proof = (r.get("proof") or "the confirming page")[:400]
        if r.get("by") == "him":
            rows, e = C.find(jid)
            C.mark_applied(e, "you pressed send on the form filled for you", proof)
            C.save_ledger(rows)
        else:
            done = C.cmd_applied(NS(id=jid, proof=proof if len(proof) >= 12 else proof + " (confirming page)"))
            if done.get("ok") is False:
                return {**base, **done}
        keep(jid, result="sent", shot=r.get("shot"))
        return {**base, "say": f"Applied: {e['title']} at {e['company']}. The page said: {proof[:120]}"}
    if res == "asks":
        qs = asked(jid, r.get("questions") or [])
        theirs = [q["question"] for q in qs if q.get("theirs")]
        written = [q["question"] for q in qs if q["kind"] == "write" and not q.get("theirs")]
        for q in qs:
            if not q.get("theirs") and q["kind"] != "write":
                C.cmd_question(NS(id=jid, text=q["question"]))
        if theirs:
            C.cmd_needs_him(NS(id=jid, why="the form asks for something only you may type (a password, a code, an ID): " + "; ".join(theirs)[:300], at=r.get("at") or ""))
        elif written:
            C.cmd_needs_him(NS(id=jid, why=f"the form asks {len(written)} thing{'s' if len(written) != 1 else ''} in writing: read the drafted answers and accept them", at=r.get("at") or ""))
        keep(jid, result="asks", questions=[q["question"] for q in qs], shot=r.get("shot"))
        return {**base, "ok": False, "questions": [q["question"] for q in qs], "say": f"The form for {e['title']} at {e['company']} asks {len(qs)} thing{'s' if len(qs) != 1 else ''} only you can answer: " + "; ".join(q["question"] for q in qs)[:400],
                "written": written or None,
                "then": "a fact about them: jobs.py answers set-question \"the question\" \"their answer\". Asked in writing: jobs.py auto draft ID drafts answers from their facts; they read them, and what they accept: jobs.py answers set-question --for ID \"the question\" \"the text\". Then jobs.py auto ID again"}
    if res == "needs_him":
        C.cmd_needs_him(NS(id=jid, why=word[:400], at=r.get("at") or ""))
        keep(jid, result="needs_him", why=word, shot=r.get("shot"))
        return {**base, "ok": False, "say": f"{e['title']} at {e['company']} needs you: {word}", "then": "jobs.py auto ID --show opens the form in a window where they can do that step themselves" if not r.get("account") else "jobs.py apply ID (the account path)"}
    if res == "closed":
        C.close(NS(id=jid), "skipped", why="the posting is no longer open (seen when applying)")
        return {**base, "ok": False, "say": f"{e['title']} at {e['company']} is no longer open: passed over."}
    if res == "unsure":
        C.cmd_failed(NS(id=jid, why="sent by itself, but no confirming page came: look for a confirmation in the application mailbox before trying again"))
        keep(jid, result="unsure", shot=r.get("shot"))
        return {**base, "ok": False, "say": f"The last button was pressed for {e['title']} at {e['company']}, but no confirming page came. Check the application mailbox before it is tried again."}
    if res == "filled":
        keep(jid, result="filled", why=word, shot=r.get("shot"))
        return {**base, "may_send": may, "say": word or ("The form is filled and was not sent. " + ("A picture of it is in the posting's folder." if r.get("shot") else "")),
                "then": None if mode == "review" else f"show them the picture, and on their yes: jobs.py apply {jid} --ask"}
    keep(jid, result="failed", why=word, shot=r.get("shot"))
    return {**base, "ok": False, "error": word or "the form could not be filled", "then": f"fill this one in their browser yourself (jobs.py apply {jid}), and write what you learn with jobs.py learn"}


def check(limit=8):
    """every ready posting: can its form go by itself, and what will it ask?"""
    rows = sorted([e for e in C.ledger() if e["state"] == "ready"], key=lambda e: -int(e.get("fit") or 0))
    out, all_qs, n = [], [], 0
    for e in rows:
        try:
            packet = C.cmd_apply(NS(id=e["id"], confirm="", ask=False))
        except C.Refused as ex:
            out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": False, "why": str(ex)})
            continue
        why = can(packet)
        if why:
            out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": False, "why": why.split(":")[0]})
            continue
        if n >= limit:
            out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": None, "why": "not looked at in this run"})
            continue
        left, _ = pace(packet["host"], False)
        time.sleep(left + random.uniform(3, 9) if n else left)
        n += 1
        packet["country"] = ""
        r = worker({"packet": packet, "mode": "check", "headless": True, "home": C.HOME, "shots": e.get("folder") or C.data("auto"), "wait_minutes": 1}, 240)
        note(packet["host"], e["id"], "check", r.get("result"))
        if r.get("result") == "checked":
            asked(e["id"], r.get("questions") or [], checked=dt.date.today().isoformat())
        qs = [q["question"] for q in r.get("questions") or [] if not q.get("theirs")]
        if r.get("result") == "closed":
            C.close(NS(id=e["id"]), "skipped", why="the posting is no longer open (seen when checking its form)")
        ok = r.get("result") == "checked" and not r.get("questions") and r.get("has_send")
        keep(e["id"], result=r.get("result") or "failed", can=ok, questions=qs, why=r.get("why"))
        all_qs += [q for q in qs if q not in all_qs]
        out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": ok, "questions": qs or None,
                    "why": None if ok else r.get("why") or ("it asks things only you can answer" if qs else "closed" if r.get("result") == "closed" else "the form was not understood")})
    good = sum(1 for x in out if x["can"])
    return {"postings": out, "questions": all_qs, "say": f"{good} of {len(out)} ready applications can be filled and sent by themselves." + (f" {len(all_qs)} question{'s' if len(all_qs) != 1 else ''} came up that need you; they are on the Autopilot page of the app." if all_qs else "")}


def queue(limit=5):
    """what the standing rule covers, one after the other, slowly"""
    done, waits = [], 0
    for e in sorted([e for e in C.ledger() if e["state"] == "ready"], key=lambda e: -int(e.get("fit") or 0)):
        if len(done) >= limit:
            break
        try:
            packet = C.cmd_apply(NS(id=e["id"], confirm="", ask=False))
            if not packet.get("may_send"):
                waits += 1
                continue
            if can(packet):
                continue
            if done:
                time.sleep(limits()["gap_minutes"] * 60 * random.uniform(1.0, 1.6))
            r = one(e["id"], wait=True, review=False)
        except C.Refused as ex:
            if "day's limit" in str(ex):
                break
            r = {"id": e["id"], "title": e["title"], "company": e["company"], "result": "not tried", "error": str(ex)}
        done.append({k: r.get(k) for k in ("id", "title", "company", "result", "say", "error", "questions") if r.get(k)})
    sent = sum(1 for x in done if x.get("result") == "sent")
    return {"ran": done, "waiting_for_a_yes": waits,
            "say": (f"{sent} application{'s' if sent != 1 else ''} sent." if done else "Nothing was sent.") + (f" {waits} wait for your yes." if waits else "") + (f" {len(done) - sent} need a look." if len(done) > sent else "")}


def stage_of(e, accounts=None):
    """where one open posting stands on the way to being sent: (key, words)"""
    if e["state"] == "fit":
        return "documents", "needs its CV and letter"
    ap = e.get("apply") or {}
    url = ap.get("url") or e.get("url") or ""
    host = C.host_of(url) if url else ""
    why = can({"start_at": url, "host": host, "family": C.family_of(host), "account_here": any(x.get("host") == host for x in (accounts if accounts is not None else C.rj(C.ACCOUNTS, [])))})
    a = e.get("auto") or {}
    if why and "never automated" not in why and "account" in why:
        return "needs_you", "this site wants an account of yours: open it, sign in or make it there yourself, and the form is filled from there on"
    if why:
        return "by_hand", "a job board or network: apply there yourself" if "never automated" in why else why
    if a.get("result") == "needs_him" and a.get("why") and not e.get("form_questions"):
        return "needs_you", a["why"] + (": open it, and that step is yours in the window" if "sign-in" in a["why"] or "human" in a["why"] else "")
    if e["state"] == "needs_him" and not e.get("form_questions"):
        return "needs_you", e.get("needs") or "needs you"
    if not e.get("form_checked") and not e.get("form_questions"):
        return "to_check", "its form has not been looked at yet" if a.get("result") != "failed" else "its form was not understood: " + (a.get("why") or "")
    left = still_open(e)
    if left:
        drafts = e.get("form_drafts") or {}
        n = sum(1 for q in left if q["question"] in drafts)
        return "questions", f"{len(left)} question{'s' if len(left) != 1 else ''} of its form need you" + (f" ({n} drafted)" if n else "")
    if a.get("result") in ("needs_him", "unsure", "failed") and a.get("why"):
        return "needs_you", a["why"]
    return "go", "can be filled and sent"


def board():
    """the open postings by where they stand, for the page"""
    accounts, rows = C.rj(C.ACCOUNTS, []), []
    for e in sorted([e for e in C.ledger() if e["state"] in C.OPEN_FITS], key=lambda e: -int(e.get("fit") or 0)):
        key, word = stage_of(e, accounts)
        drafts = e.get("form_drafts") or {}
        rows.append({"id": e["id"], "title": e["title"], "company": e["company"], "fit": e.get("fit"), "state": e["state"], "stage": key, "word": word, "auto": e.get("auto"),
                     "found_own_form": bool((e.get("apply") or {}).get("resolved")),
                     "questions": [{**q, "draft": (drafts.get(q["question"]) or {}).get("text"), "problems": (drafts.get(q["question"]) or {}).get("problems")} for q in still_open(e)] if key == "questions" else [],
                     "picture": os.path.basename(e["auto"]["shot"]) if (e.get("auto") or {}).get("shot") and os.path.dirname(e["auto"]["shot"]) == (e.get("folder") or "-") else None})
    L, today = limits(), dt.date.today().isoformat()
    sent = sum(1 for x in log() if x.get("day") == today and x.get("mode") == "send" and x.get("result") in ("sent", "unsure"))
    return {"postings": rows, "counts": {k: sum(1 for r in rows if r["stage"] == k) for k in ("documents", "to_check", "questions", "go", "needs_you", "by_hand")},
            "limits": L, "sent_today": sent, "rule": C.rule_now(), "busy": locked()}


def prepare(limit=8, note=lambda **k: None, lock=None):
    """everything that can be done before the person is needed: the employer's own form found, each form looked at, the written answers drafted"""
    from . import essays, resolve
    note(step="looking for employers' own forms")
    found = resolve.run(note=note)
    note(step="reading the forms")
    looked = check(limit)
    drafted = 0
    if W_agent():
        for e in [e for e in C.ledger() if e["state"] in ("ready", "needs_him")]:
            if any(essays.writable(q) and q["question"] not in (e.get("form_drafts") or {}) and q["question"] not in (e.get("form_answers") or {}) for q in e.get("form_questions") or []):
                note(step=f"drafting the written answers for {e['company']}")
                try:
                    drafted += essays.draft(e["id"], lock).get("drafted", 0)
                except C.Refused:
                    break
    b = board()["counts"]
    return {"found_own_forms": found["found"], "checked": looked["postings"], "drafted": drafted, "counts": b,
            "say": f"{b['go']} can go now, {b['questions']} wait for an answer of yours, {b['needs_you']} need you, {b['by_hand']} are yours to apply to by hand."
                   + (f" {len(found['found'])} board posting{'s' if len(found['found']) != 1 else ''} found on the employer's own page." if found["found"] else "") + (f" {drafted} written answers drafted." if drafted else "")}


def W_agent():
    from . import writer
    return writer.agent()[1]


def session(limit=6, note=lambda **k: None):
    """one sitting: every ready posting whose form can go, one after the other. Sent where their yes holds; else filled in a window they send from."""
    done = []
    for e in [e for e in sorted(C.ledger(), key=lambda e: -int(e.get("fit") or 0)) if e["state"] == "ready"]:
        if len(done) >= limit:
            break
        if stage_of(e)[0] not in ("go", "to_check"):
            continue
        note(step=f"{e['title']} at {e['company']}", id=e["id"])
        try:
            r = one(e["id"], wait=True, show=True)
        except C.Refused as ex:
            if "day's limit" in str(ex):
                break
            r = {"id": e["id"], "title": e["title"], "company": e["company"], "result": "not tried", "error": str(ex)}
        done.append({k: r.get(k) for k in ("id", "title", "company", "result", "say", "error", "questions") if r.get(k)})
    sent = sum(1 for x in done if x.get("result") == "sent")
    return {"ran": done, "say": f"{sent} of {len(done)} sent." if done else "No ready posting has a form that can go: prepare first, or answer what waits."}


def signin(target, minutes=15):
    """the application browser opened at a careers site, for the person to sign in there themselves, once. What they type is theirs; the browser keeps the session."""
    url = target
    if not re.match(r"https?://", target):
        _, e = C.find(target)
        url = (e.get("apply") or {}).get("url") or e.get("url") or ""
    if not re.match(r"https?://", url):
        raise C.Refused("give a posting or the address of the site")
    if re.search(NEVER, C.host_of(url)):
        raise C.Refused("not a job board or a network: this browser is for employers' own sites")
    if locked():
        raise C.Refused("the application browser is busy: one thing at a time")
    worker({"packet": {"id": "signin", "start_at": url}, "mode": "open", "headless": False, "home": C.HOME, "shots": C.data("auto"), "wait_minutes": minutes}, (minutes + 2) * 60)
    return {"opened": C.host_of(url), "say": "The window is closed. If you signed in there, the application browser remembers it.",
            "then": "when an account now exists there: jobs.py account HOST --login THEIR-EMAIL (never a password)"}


def status():
    L, today = limits(), dt.date.today().isoformat()
    rows = [x for x in log() if x.get("day") == today]
    sent = sum(1 for x in rows if x.get("mode") == "send" and x.get("result") in ("sent", "unsure"))
    try:
        import playwright  # noqa: F401
        ready = True
    except ImportError:
        try:
            ready = bool(C.python_with("playwright"))
        except C.Refused:
            ready = False
    return {"browser_ready": ready, "limits": L, "sent_today": sent, "left_today": max(0, L["a_day"] - sent), "today": rows[-20:], "rule": C.rule_now(),
            "needs": None if ready else "the Playwright package (ask them first): python -m pip install playwright. It uses the Chrome or Edge already on the computer."}


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="jobs.py auto")
    ap.add_argument("what", nargs="?", default="status")
    ap.add_argument("id", nargs="?", default="")
    ap.add_argument("--dry", action="store_true"); ap.add_argument("--show", action="store_true"); ap.add_argument("--headless", action="store_true")
    ap.add_argument("--yes", action="store_true"); ap.add_argument("--wait", action="store_true"); ap.add_argument("--again", action="store_true")
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--minutes", type=int, default=20)
    a = ap.parse_args(argv)
    try:
        if a.what == "status":
            res = status()
        elif a.what == "check":
            res = check(a.limit or 8)
        elif a.what == "queue":
            res = queue(a.limit or 5)
        elif a.what == "board":
            res = board()
        elif a.what == "resolve":
            from . import resolve
            res = resolve.run(a.limit or 12)
        elif a.what == "prepare":
            res = prepare(a.limit or 8, note=lambda **k: print("  " + k.get("step", ""), file=sys.stderr, flush=True))
        elif a.what == "session":
            res = session(a.limit or 6)
        elif a.what in ("draft", "signin"):
            if not a.id:
                raise C.Refused(f"which one: jobs.py auto {a.what} ID")
            if a.what == "draft":
                from . import essays
                res = essays.draft(a.id)
            else:
                res = signin(a.id, max(2, min(60, a.minutes)))
        else:
            res = one("" if a.what == "next" else a.what, dry=a.dry, show=True if a.show else False if a.headless else None, yes=a.yes, wait=a.wait, again=a.again, minutes=max(2, min(60, a.minutes)))
    except Exception as ex:
        if type(ex).__name__ not in ("Refused", "AppError"):
            raise
        res = {"ok": False, "error": str(ex)}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    sys.exit(0 if res is not None and "error" not in res else 1)
