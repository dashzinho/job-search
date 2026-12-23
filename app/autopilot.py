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
    python jobs.py auto run [--limit N]     everything that needs nobody, in one go (for a nightly run): the employers' own forms
                                   found, the forms read, written answers drafted, and what the standing rule covers sent
    python jobs.py auto last       what the last such round did, and what it left for the person
    python jobs.py auto mail HOST USER      the mailbox confirmation codes are read from (IMAP, read-only). Its password is
                                   typed by the person themselves: `jobs.py auto mail password` at a terminal, or in the app

What the person can switch on, in the app (Autopilot, "How much it does alone") and nowhere else; an agent never sets these:
    auto.accounts   the app makes the account a career site wants, with their e-mail and a password of its own making kept by
                    the computer's keychain, accepts that site's terms for them, and signs in from then on (account.py)
    auto.answers    "checked": an answer drafted from their facts that passed the check goes into a form unread
    auto.linkedin   an agent may read LinkedIn's pages in their browser (linkedin.py; the switch is under Sources)

This file decides whether a form may be sent and keeps the books; the browser is formfill.py, run as its own program,
which knows nothing of rules and only does the mode it is given. After one send that ended without a confirming page, or at a human check, nothing more is sent alone through that hiring
system until the person says so on the page (`stopped`, `trust`). The pace is kept small on purpose (criteria.json `auto`:
a_day 6, per_site_a_day 2, gap_minutes 4): few forms, far apart, is what keeps an applicant welcome.

Never automated: LinkedIn, Indeed, Xing and the job boards themselves (their terms forbid it and the person's account
there matters more than one application), and Ashby, whose spam protection drops what a program's browser sends. A site that wants an account first (Workday and the like) stays with the
person unless they switched auto.accounts on. A check that asks who is there (a CAPTCHA) is always theirs."""
import datetime as dt, json, os, random, re, subprocess, sys, time
from types import SimpleNamespace as NS

from . import ai, autofill, core as C, feeds, log, vault

TRIED = C.data("auto.json")
LOCK = C.data("auto.lock")
NEVER = r"linkedin\.|indeed\.|xing\.|glassdoor\.|stepstone\.|monster\.|" + feeds.HOSTS      # a board's own way to apply is never taken by a program
WORKER = os.path.join(C.DIR, "formfill.py")


def limits():
    a = C.criteria().get("auto") or {}
    num = lambda k, d, lo, hi: max(lo, min(hi, int(a.get(k, d) or d)))
    return {"a_day": num("a_day", 6, 1, 15), "per_site_a_day": num("per_site_a_day", 2, 1, 5), "gap_minutes": num("gap_minutes", 4, 1, 120), "headless": a.get("headless", True) is not False,
            "accounts": a.get("accounts") is True and bool(vault.where()), "answers": "checked" if a.get("answers") == "checked" else "ask"}


def mail():
    """the mailbox confirmation codes are read from, when the person set one up: {host, user, port?} or None"""
    m = C.criteria().get("mail") or {}
    return {k: m[k] for k in ("host", "user", "port", "folder", "file") if m.get(k)} if m.get("host") and m.get("user") and vault.get(C.HOME, "mail") else None


def alone():
    """what the person switched on, in words, for the page and for an agent that asks"""
    L, m = limits(), C.criteria().get("mail") or {}
    return {"accounts": L["accounts"], "answers": L["answers"], "linkedin": C.reads_linkedin(), "keychain": vault.where() or None,
            "mail": {"host": m.get("host"), "user": m.get("user"), "ready": bool(mail())} if m.get("host") else None}


def set_alone(what, value):
    """the person's own switch (the app's page calls this; the command line does not offer it)"""
    c = C.criteria()
    a = dict(c.get("auto") or {})
    if what == "accounts":
        if value and not vault.where():
            raise C.Refused("this computer has no keychain to keep the passwords in: python -m pip install keyring gives it one")
        a["accounts"] = bool(value)
    elif what == "answers":
        a["answers"] = "checked" if value in (True, "checked") else "ask"
    elif what == "linkedin":
        a["linkedin"] = value is True
    else:
        raise C.Refused("no such switch")
    c["auto"] = a
    C.save_profile(C.prof("criteria.json"), c)
    return alone()


def set_mail(host, user, secret=None, port=None):
    c = C.criteria()
    if not host:
        c.pop("mail", None)
        vault.forget(C.HOME, "mail")
        C.save_profile(C.prof("criteria.json"), c)
        return {**alone(), "say": "The app reads no mailbox any more."}
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", str(host).strip().lower()) or "@" not in str(user):
        raise C.Refused("the mail server's name (imap.gmail.com, outlook.office365.com ...) and your e-mail address")
    c["mail"] = {"host": host.strip().lower(), "user": user.strip(), **({"port": int(port)} if port else {})}
    C.save_profile(C.prof("criteria.json"), c)
    if secret:
        if not vault.put(C.HOME, "mail", secret):
            raise C.Refused("this computer has no keychain to keep the password in: python -m pip install keyring gives it one")
    from . import mailbox
    why = mailbox.ready(C.HOME, c["mail"])
    return {**alone(), "ok": not why, "say": why or "The mailbox opens. Confirmation codes are read from it, and nothing else."}


def tried():
    rows = [x for x in C.rj(TRIED, []) if isinstance(x, dict)]
    return [x for x in rows[:-400] if x.get("stops")] + rows[-400:]


def note(host, jid, mode, result, family="", human=False):
    stops = mode == "send" and (human or result in ("unsure", "not_sent"))
    C.wj(TRIED, tried() + [{"at": int(time.time()), "day": dt.date.today().isoformat(), "host": host, "family": family, "id": jid, "mode": mode, "result": result, **({"stops": True} if stops else {})}])


def stopped():
    """the hiring systems nothing is sent through alone any more, each with the send that stopped it"""
    last = {x.get("family") or x["host"]: x for x in tried() if x.get("stops")}
    return [{"system": k, "day": x["day"], "id": x["id"], "result": x["result"]} for k, x in last.items()]


def trust(system):
    """the person says the app may send through this hiring system again (the app's page calls this; the command line does not offer it)"""
    C.wj(TRIED, [{k: v for k, v in x.items() if k != "stops"} if (x.get("family") or x.get("host")) == system else x for x in tried()])
    return {"stopped": stopped(), "say": f"The app may send through {system} again."}


def pace(host, sending):
    """(seconds still to wait before this site may be opened, why it may not be opened at all today or '')"""
    L, rows, today = limits(), tried(), dt.date.today().isoformat()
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
    if fam == "ashby":
        return "Ashby's spam protection can drop what a program's browser sends, without a word: send this one in your own browser. The CV, the letter and your answers are ready to copy"
    if fam in C.ACCOUNT and not packet.get("account_here") and not window and not limits()["accounts"]:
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
    once = [q["question"] for q in qs if q["kind"] not in ("write", "file") and not q["theirs"]]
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
    p = autofill.profile({"him": {}, "documents": C.documents(), "found": e.get("source"), "answers": {k: v for k, v in ans.items() if not k.startswith("_")},
                          "form_answers": {**(ans.get("_questions") or {}), **(e.get("form_answers") or {})}})
    out = []
    for q in qs:
        if q.get("theirs"):
            out.append(q)
            continue
        d = autofill.decide({"n": 0, "kind": "file" if q.get("kind") == "file" else "select" if q.get("options") else "area" if q.get("kind") == "write" else "text", "date": q.get("kind") == "date", "label": q["question"], "name": "", "type": "", "required": True, "seen": True,
                             "options": q.get("options") or [], "value": ""}, p)
        if d["do"] == "ask":
            out.append(q)
    return out


def one(jid, dry=False, show=None, yes=False, wait=False, again=False, review=True, minutes=20, _redo=False):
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
    stop = next((x for x in stopped() if x["system"] == (packet["family"] or packet["host"])), None)
    if stop and may and not dry and not review:
        raise C.Refused(f"nothing is sent alone through {stop['system']} since {stop['day']}, when a form there did not go through ({stop['result']}). Open this one in a window and press the button yourself, or allow {stop['system']} again under Autopilot")
    mode = "dry" if dry else "send" if may and not stop else "review" if review else "dry"
    drafts = packet.pop("form_drafts", None) or {}
    L = limits()
    if mode == "review" or (mode == "send" and L["answers"] == "checked"):  # they read the whole form in the window before they send it, or they said a checked draft may go unread
        packet["form_answers"] = {**drafts, **(packet.get("form_answers") or {})}
    headless = False if mode == "review" else (not show if show is not None else L["headless"])
    left, never = pace(packet["host"], mode == "send")
    if never:
        raise C.Refused(never)
    if left:
        if not wait:
            raise C.Refused(f"this site was opened a moment ago: again in {left // 60 + 1} minutes (--wait waits here). Forms far apart is what keeps you welcome there.")
        time.sleep(left + random.uniform(2, 20))
    job = {"packet": packet, "mode": mode, "headless": headless, "home": C.HOME, "shots": e.get("folder") or C.data("auto"), "wait_minutes": minutes}
    if L["accounts"] and mode in ("send", "review") and packet.get("him", {}).get("email"):
        acct = packet.get("account_here") or {}
        job["accounts"] = {"login": acct.get("login") or packet["him"]["email"], "mail": mail(), "theirs": bool(acct) and not vault.get(C.HOME, packet["host"])}
    r = worker(job, (minutes + 12) * 60 if mode == "review" else 900 if job.get("accounts") else 600)
    res, word = r.get("result"), r.get("why") or ""
    note(packet["host"], jid, mode, res, packet["family"], bool(r.get("human")))
    made = r.get("acct") or {}
    if made.get("made"):                                                    # an account now exists there: where, which login, and that the keychain has its password. Never the password.
        C.cmd_account(NS(site=packet["host"], company=e["company"], login=made.get("login") or "", password_kept="kept by the app in " + (vault.where() or "the keychain"),
                         made_by="the app", verified=bool(made.get("verified")), sign_in=""))
    if res == "asks" and not _redo and L["answers"] == "checked" and mode == "send" and ai.ready():
        from . import essays                                                # what it asks in writing: drafted from their facts, checked, and the form tried once more
        asked(jid, r.get("questions") or [])
        if any(essays.writable(q) for q in r.get("questions") or []) and not any(q.get("theirs") for q in r.get("questions") or []):
            try:
                essays.draft(jid)
                return one(jid, dry=dry, show=show, yes=yes, wait=True, again=again, review=review, minutes=minutes, _redo=True)
            except C.Refused:
                pass
    log.note("auto", f"{jid} {mode}: {res}" + (f" ({word[:160]})" if word else ""))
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
    if res in ("needs_him", "not_sent"):
        C.cmd_needs_him(NS(id=jid, why=word[:400], at=r.get("at") or ""))
        keep(jid, result=res, why=word, shot=r.get("shot"))
        return {**base, "ok": False, "say": f"{e['title']} at {e['company']} needs you: {word}", "then": f"jobs.py apply {jid} has the address, the files and the answers to copy" if res == "not_sent" else "jobs.py auto ID --show opens the form in a window where they can do that step themselves" if not r.get("account") else "jobs.py apply ID (the account path)"}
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


def check(limit=8, again_days=0):
    """every ready posting: can its form go by itself, and what will it ask? One looked at less than `again_days` ago is not opened again."""
    since = (dt.datetime.now() - dt.timedelta(days=again_days)).strftime("%Y-%m-%d %H:%M")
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
        if again_days and ((e.get("auto") or {}).get("at") or "") > since:
            out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": stage_of(e)[0] == "go", "why": "looked at lately"})
            continue
        if n >= limit:
            out.append({"id": e["id"], "title": e["title"], "company": e["company"], "can": None, "why": "not looked at in this run"})
            continue
        left, _ = pace(packet["host"], False)
        time.sleep(left + random.uniform(3, 9) if n else left)
        n += 1
        packet["country"] = ""
        r = worker({"packet": packet, "mode": "check", "headless": True, "home": C.HOME, "shots": e.get("folder") or C.data("auto"), "wait_minutes": 1,
                    **({"accounts": {"check": True}} if limits()["accounts"] else {})}, 240)      # behind a sign-in the app may take: it can go, its form is read when it is in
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
            if any(x["system"] == (packet["family"] or packet["host"]) for x in stopped()):
                waits += 1
                continue
            if can(packet) or stage_of(e)[0] not in ("go", "to_check") or (e.get("auto") or {}).get("result") == "failed":
                continue                                       # it waits for them, or was not understood: not opened again every day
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


def reachable(e, accounts=None):
    """could the app apply to this one itself, once its documents are there?"""
    url = (e.get("apply") or {}).get("url") or e.get("url") or ""
    host = C.host_of(url) if url else ""
    return not can({"start_at": url, "host": host, "family": C.family_of(host), "account_here": any(x.get("host") == host for x in (accounts or []))})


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
    if a.get("result") in ("needs_him", "not_sent") and a.get("why") and not e.get("form_questions"):
        return "needs_you", a["why"].removesuffix(": that step is yours") + (": open it, and that step is yours in the window" if "sign-in" in a["why"] or "human" in a["why"] else "")
    if e["state"] == "needs_him" and not e.get("form_questions"):
        return "needs_you", e.get("needs") or "needs you"
    if not e.get("form_checked") and not e.get("form_questions"):
        why = a.get("why") or ""
        return "to_check", "its form has not been looked at yet" if a.get("result") != "failed" else why if why.startswith("the page did not open") else "its form was not understood: " + why
    left = still_open(e)
    if left and limits()["answers"] == "checked":                 # a draft that passed its check goes unread, by their own switch
        ok = {q for q, d in (e.get("form_drafts") or {}).items() if isinstance(d, dict) and d.get("text") and not d.get("problems")}
        left = [q for q in left if q.get("theirs") or q["question"] not in ok]
    if left:
        drafts = e.get("form_drafts") or {}
        n = sum(1 for q in left if q["question"] in drafts)
        return "questions", f"{len(left)} question{'s of its form need' if len(left) != 1 else ' of its form needs'} you" + (f" ({n} drafted)" if n else "")
    if a.get("result") in ("needs_him", "unsure", "failed") and a.get("why"):
        return "needs_you", a["why"]
    return "go", "can be filled and sent"


def next_of(e, accounts=None):
    """what an open posting waits for, the same for the page, its API and `auto board`: {key, word, questions: the ones of its form still open, each with what was drafted for it}"""
    key, word = stage_of(e, accounts)
    drafts = e.get("form_drafts") or {}
    return {"key": key, "word": word,
            "questions": [{**q, "draft": (drafts.get(q["question"]) or {}).get("text"), "problems": (drafts.get(q["question"]) or {}).get("problems")} for q in still_open(e)] if key == "questions" else []}


def board():
    """the open postings by where they stand, for the page"""
    accounts, rows = C.rj(C.ACCOUNTS, []), []
    for e in sorted([e for e in C.ledger() if e["state"] in C.OPEN_FITS], key=lambda e: -int(e.get("fit") or 0)):
        now = next_of(e, accounts)
        rows.append({"id": e["id"], "title": e["title"], "company": e["company"], "fit": e.get("fit"), "state": e["state"], "stage": now["key"], "word": now["word"], "auto": e.get("auto"),
                     "found_own_form": bool((e.get("apply") or {}).get("resolved")),
                     "questions": now["questions"],
                     "picture": os.path.basename(e["auto"]["shot"]) if (e.get("auto") or {}).get("shot") and os.path.dirname(e["auto"]["shot"]) == (e.get("folder") or "-") else None})
    L, today = limits(), dt.date.today().isoformat()
    sent = sum(1 for x in tried() if x.get("day") == today and x.get("mode") == "send" and x.get("result") in ("sent", "unsure"))
    return {"postings": rows, "counts": {k: sum(1 for r in rows if r["stage"] == k) for k in ("documents", "to_check", "questions", "go", "needs_you", "by_hand")},
            "limits": L, "alone": alone(), "sent_today": sent, "rule": C.rule_now(), "stopped": stopped(), "busy": locked()}


def prepare(limit=8, note=lambda **k: None, lock=None, again_days=0):
    """everything that can be done before the person is needed: the employer's own form found, each form looked at, the written answers drafted"""
    from . import essays, resolve
    note(step="looking for employers' own forms")
    found = resolve.run(note=note)
    note(step="reading the forms")
    looked = check(limit, again_days)
    drafted = 0
    if ai.ready():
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



def said_yes(jid, words="pressed \"Send it for me\" in the app"):
    """their yes to THIS posting, given in the app's own page (server.py): it holds for six hours, like a yes said aloud"""
    rows, e = C.find(jid)
    e["yes_at"], e["yes_words"] = int(time.time()), words
    C.save_ledger(rows)
    return e["id"]


def session(limit=6, note=lambda **k: None, yes=False, ids=None):
    """one sitting: every ready posting whose form can go, one after the other. Sent where their yes holds; else filled in a window they send from.
    `yes`: they pressed "Send these for me" in the app: that is their yes to each one. `ids`: only these, all of them."""
    done = []
    for e in [e for e in sorted(C.ledger(), key=lambda e: -int(e.get("fit") or 0)) if e["state"] == "ready" and (ids is None or e["id"] in ids)]:
        if len(done) >= (limit if ids is None else len(ids)):
            break
        if stage_of(e)[0] not in ("go", "to_check"):
            continue
        note(step=f"{e['title']} at {e['company']}", id=e["id"])
        try:
            if yes:
                said_yes(e["id"], "pressed \"Send these for me\" in the app")
            r = one(e["id"], wait=True, show=None if yes else True, review=not yes)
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
    rows = [x for x in tried() if x.get("day") == today]
    sent = sum(1 for x in rows if x.get("mode") == "send" and x.get("result") in ("sent", "unsure"))
    try:
        import playwright  # noqa: F401
        ready = True
    except ImportError:
        try:
            ready = bool(C.python_with("playwright"))
        except C.Refused:
            ready = False
    return {"browser_ready": ready, "limits": L, "alone": alone(), "sent_today": sent, "left_today": max(0, L["a_day"] - sent), "today": rows[-20:], "rule": C.rule_now(), "stopped": stopped(),
            "needs": None if ready else "the Playwright package (ask them first): python -m pip install playwright. It uses the Chrome or Edge already on the computer."}


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="jobs.py auto")
    ap.add_argument("what", nargs="?", default="status")
    ap.add_argument("id", nargs="?", default="")
    ap.add_argument("user", nargs="?", default="")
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
        elif a.what == "last":
            from . import rounds
            res = rounds.last()
        elif a.what == "daily":
            from . import rounds
            res = rounds.set_daily(a.id) if a.id else {"daily": rounds.daily(), "due_now": rounds.due()}
        elif a.what == "run":
            from . import rounds
            res = rounds.go(a.limit or 6, by="jobs.py auto run", note=lambda **k: print("  " + k.get("step", ""), file=sys.stderr, flush=True))
        elif a.what == "mail":
            if a.id == "password":                                  # typed by the person, at a terminal: never passed on a command line, never by an agent
                import getpass
                if not sys.stdin.isatty():
                    raise C.Refused("the mailbox password is typed by the person themselves: at a terminal, or in the app (Autopilot)")
                m = C.criteria().get("mail") or {}
                res = set_mail(m.get("host"), m.get("user"), getpass.getpass("The mailbox's app password (not shown, kept by the keychain): "))
            elif a.id == "off":
                res = set_mail("", "")
            else:
                res = set_mail(a.id, a.user) if a.id else alone()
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
