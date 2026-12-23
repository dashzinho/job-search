"""Applying: who said yes, the standing rule, what is known of each careers site, and what became of an application."""
import datetime as dt, os, re, shutil, subprocess, tempfile, threading, time

from .base import (ANSWERS, BOARDS, DIR, HOST, PROFILE, PROJECTS, Refused, criteria, data, facts, find, fold, ledger, prof, python_with, rj,
    save_ledger, save_profile, wj)
from .postings import (rubric)
from .documents import (documents, jobs_folder)
from . import feeds


# Who may send an application: he, by a standing rule he said yes to (so many a day, until a day), or by a yes to one
# posting. The yes is checked by the host program, when there is one (see HOST), never read from a file a model could write.

RULE = data("rule.json")
ACCOUNTS = data("accounts.json")
SITES = data("sites")                        # learnt here; the notes that ship with the skill (its sites/ folder) are read when there is none
FAMILIES = [("workday", r"myworkdayjobs\.com|\.workday\.com"), ("greenhouse", r"greenhouse\.io"), ("lever", r"lever\.co"), ("ashby", r"ashbyhq\.com"),
            ("smartrecruiters", r"smartrecruiters\.com"), ("successfactors", r"successfactors\.|sapsf\."), ("taleo", r"taleo\.net"), ("workable", r"workable\.com"),
            ("teamtailor", r"teamtailor\.com"), ("personio", r"personio\.(de|com)"), ("recruitee", r"recruitee\.com"), ("bamboohr", r"bamboohr\.com"),
            ("icims", r"icims\.com"), ("oracle", r"oraclecloud\.com"), ("avature", r"avature\.net"), ("jobvite", r"jobvite\.com"), ("softgarden", r"softgarden\."),
            ("linkedin", r"linkedin\.com"), ("jobs.ch", r"jobs\.ch|jobup\.ch")]


def gate():
    """what checks his yes. With a host program: the host's own check. Alone: nothing can check it, so nothing is ever sent by a rule and each send is asked in the chat."""
    return HOST.gate() if HOST is not None and hasattr(HOST, "gate") else None


def host_of(url):
    """the site an application is made on. Systems that serve every employer from one address (SuccessFactors, Taleo,
    SmartRecruiters...) are told apart by the employer in the address: an account or a note there is that employer's."""
    import urllib.parse
    u = urllib.parse.urlparse(url if "://" in str(url) else "https://" + str(url))
    h = re.sub(r"^www\.", "", u.netloc.lower())
    if "~" in str(url) and "/" not in str(url):
        return str(url).lower()
    q = urllib.parse.parse_qs(u.query)
    who = ""
    if re.search(r"successfactors\.|sapsf\.", h):
        who = (q.get("company") or [""])[0]
    elif re.search(r"smartrecruiters\.com|lever\.co|ashbyhq\.com|greenhouse\.io|workable\.com|recruitee\.com", h):
        who = (u.path.strip("/").split("/") or [""])[0]
    who = re.sub(r"[^a-z0-9-]", "", who.lower())
    return h + ("~" + who if who else "")


def family_of(host):
    return next((n for n, rx in FAMILIES if re.search(rx, host)), "")


def notes_of(name):
    for top in (SITES, os.path.join(DIR, "sites")):
        try:
            return open(os.path.join(top, re.sub(r"[^a-z0-9.~-]", "_", name.lower()) + ".md"), encoding="utf-8").read()
        except OSError:
            pass
    return ""


def rule_now():
    """the standing rule if it holds today: {a_day, until, left_today}, else None"""
    r = rj(RULE, {})
    if not r.get("on"):
        return None
    if r.get("until") and dt.date.today().isoformat() > r["until"]:
        return None
    today = dt.date.today().isoformat()
    sent = sum(1 for e in ledger() if e.get("applied_on") == today and e.get("by") == "rule")
    return {**r, "left_today": max(0, int(r.get("a_day", 3)) - sent)}


def rule_here(a_day, days):
    """the standing rule switched on by the person themselves, in the app's own page (server.py): their click there is
    their yes. Never called for an agent: an agent asks through cmd_allow, where a host program checks the yes."""
    n, days = max(1, min(10, int(a_day or 3))), max(1, min(45, int(days or 14)))
    until = dt.date.today() + dt.timedelta(days=days)
    save_profile(RULE, {"on": True, "a_day": n, "until": until.isoformat(), "min_fit": int(criteria().get("min_fit", 70)), "since": time.strftime("%Y-%m-%d %H:%M"), "approved_by": "the person, in the app"})
    return {"rule": rule_now(), "say": f"Done: up to {n} a day until {until:%A %d %B}, for postings judged a fit of {int(criteria().get('min_fit', 70))} or more."}


def cmd_allow(a):
    """the standing rule: prepare the one question, then record his yes"""
    if a.what == "status":
        return {"rule": rule_now(), "say": "No standing rule: each application needs your yes." if not rule_now() else None}
    if a.what == "stop":
        save_profile(RULE, {**rj(RULE, {}), "on": False, "stopped": time.strftime("%Y-%m-%d %H:%M")})
        return {"rule": None, "say": "Stopped. Nothing more is sent without your yes."}
    g = gate()
    if a.what in ("accounts", "answers"):                          # the two other things only they allow. Taking one back needs no yes.
        from . import autopilot
        if getattr(a, "off", False):
            return {"alone": autopilot.set_alone(a.what, False), "say": "Off."}
        if g is None:
            raise Refused("that switch is theirs, in the app's own page (Autopilot, \"How much it does alone\"): say where it is, never set it for them")
        if not a.confirm:
            ask = {"accounts": "Shall I make the accounts that employers' career sites want, with your e-mail and a password I keep in this computer's keychain, accepting each site's terms in your name?",
                   "answers": "Shall I send the answers I draft for application forms without you reading each one, whenever they pass the check against your facts?"}[a.what]
            return g.prepare({"do": "jobs-" + a.what}, ask=ask, command=f"jobs.py allow {a.what}")
        if g.take(a.confirm).get("do") != "jobs-" + a.what:
            raise Refused("that id is not this question: prepare it again")
        r = autopilot.set_alone(a.what, True)
        g.done({"jobs": a.what, "scheduled": "rule"})
        return {"alone": r, "say": "Done."}
    if g is None:
        raise Refused("no standing rule here, where nothing can check that the person said so: each application is shown to the person and sent only on their yes in the chat")
    if not a.confirm:
        n = max(1, min(10, a.a_day))
        try:
            until = dt.date.fromisoformat(a.until) if a.until else dt.date.today() + dt.timedelta(days=14)
        except ValueError:
            raise Refused("--until is a day, YYYY-MM-DD")
        if not dt.date.today() < until <= dt.date.today() + dt.timedelta(days=45):
            raise Refused("the rule ends within 45 days at most (he renews it): give an --until inside that")
        floor = int(criteria().get("min_fit", 70))
        ask = (f"Shall I send job applications for you myself, without asking each time: at most {n} a day until {until:%A %d %B}, only to postings I judged a fit of {floor} or more, "
               f"with the CV and letter I wrote from your facts, accepting each site's applicant privacy notice where it is required to apply?")
        return g.prepare({"do": "jobs-rule", "a_day": n, "until": until.isoformat(), "min_fit": floor}, ask=ask, command="jobs.py allow rule")
    what = g.take(a.confirm)
    if what.get("do") != "jobs-rule":
        raise Refused("that id is not a prepared rule: prepare it again")
    save_profile(RULE, {"on": True, "a_day": what["a_day"], "until": what["until"], "min_fit": what["min_fit"], "since": time.strftime("%Y-%m-%d %H:%M"), "approved_by": getattr(g, "approved_by", "")[:200]})
    g.done({"rule": "jobs", "a_day": what["a_day"], "until": what["until"], "scheduled": "rule"})
    return {"rule": rule_now(), "say": f"Done: up to {what['a_day']} a day until {what['until']}."}


RULES_OF_THE_FORM = [
    "Fill only what is asked, from `him`, `answers` and the two files. A question with no answer here is never guessed: `jobs.py question ID \"the question as the form puts it\"` and stop this application.",
    "Never type or read a password, a verification code, an ID, passport or social security number, a bank detail. A page that wants one: `jobs.py needs-him`.",
    "A CAPTCHA or an 'are you human' check is his: `jobs.py needs-him`, never a try at it.",
    "Gender, ethnicity, disability, veteran and the like: 'prefer not to say' or left empty; if the form will not go on without a real answer, `jobs.py question`.",
    "Tick only the applicant privacy notice / data processing consent the form requires to apply. Never a newsletter, talent pool, marketing or background-check box.",
    "Before the last button: read the whole form back (every field, the two file names shown). Anything wrong or empty that is required: fix it or stop.",
    "An answer that reads 'ask me when a form needs it' is not an answer to type in: when the form needs it, `jobs.py question`.",
    "After the last button: wait for the page that confirms it and pass its words to `jobs.py applied ID --proof \"...\"`. No confirming page is not an application: `jobs.py failed`.",
    "What you learnt about this site (the path to the form, the fields, what tripped you, what worked): `jobs.py learn HOST --file notes.md` before you finish, sent or not."]


def cmd_apply(a):
    """everything needed to apply to one posting, and whether the last button may be pressed"""
    rows = ledger()
    if a.id:
        rows, e = find(a.id)
    else:
        ready = sorted([e for e in rows if e["state"] == "ready"], key=lambda e: -int(e.get("fit") or 0))
        if not ready:
            return {"none": True, "say": "No posting has its CV and letter ready."}
        e = ready[0]
    if e["state"] not in ("ready", "needs_him"):
        raise Refused(f"that posting is {e['state']}: only one with its CV and letter ready is applied to")
    for k in ("cv", "letter"):
        if not os.path.isfile(e.get(k) or ""):
            raise Refused(f"its {k} file is gone: run tailor again")
    g, may, by = gate(), False, ""
    if g is None:
        a.confirm, a.ask = "", False
    if a.confirm:
        what = g.take(a.confirm)
        if what.get("do") != "jobs-apply" or what.get("id") != e["id"]:
            raise Refused("that id is not the yes for this posting: prepare it again")
        e["yes_at"], e["yes_words"] = int(time.time()), getattr(g, "approved_by", "")[:200]
        save_ledger(rows)
        g.done({"apply": e["id"], "company": e["company"], "title": e["title"]})
    if e.get("yes_at") and time.time() - e["yes_at"] < 6 * 3600:
        may, by = True, "his yes"
    else:
        r = rule_now()
        if r and r["left_today"] > 0 and int(e.get("fit") or 0) >= int(r.get("min_fit", 70)):
            may, by = True, "rule"
    if not may and a.ask:
        return g.prepare({"do": "jobs-apply", "id": e["id"]}, ask=f"Shall I send your application for {e['title']} at {e['company']}?", command=f"jobs.py apply {e['id']}")
    f = facts()
    ap = e.get("apply") or {}
    url = ap.get("url") or e.get("url") or ""
    host = host_of(url)
    fam = family_of(host)
    name = str(f.get("name") or "").split()
    acct = next((x for x in rj(ACCOUNTS, []) if x.get("host") == host), None)
    return {"id": e["id"], "title": e["title"], "company": e["company"], "start_at": url, "posting": e.get("url"), "how": ap.get("method") or "unknown",
            "host": host, "family": fam, "files": {"cv": e["cv"], "letter": e["letter"], **({"cv_pdf": e["cv_pdf"]} if e.get("cv_pdf") else {})},
            "letter_text": "\n\n".join((rj(os.path.join(e.get("folder") or "", "letter.json"), {}) or {}).get("paragraphs") or []),
            "him": {"first_name": " ".join(name[:-1]) or (name[0] if name else ""), "last_name": name[-1] if name else "", "email": f.get("email"), "phone": f.get("phone"),
                    "city": f.get("location"), "linkedin": f.get("linkedin"), "github": f.get("github")},
            "answers": {k: v for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and str(v).strip()},
            "form_answers": {**{q: v for q, v in (rj(ANSWERS, {}).get("_questions") or {}).items() if str(v).strip()}, **{q: v for q, v in (e.get("form_answers") or {}).items() if str(v).strip()}},
            "form_drafts": {q: d.get("text") for q, d in (e.get("form_drafts") or {}).items() if isinstance(d, dict) and d.get("text") and not d.get("problems")} or None,
            "documents": documents() or None, "found": e.get("source") or "",
            "documents_rule": "his own documents (permit, ID, diplomas) for upload fields; read the file NAMES only, never open them to copy an ID number anywhere",
            "account_here": acct or None,
            "site_notes": notes_of(host) or None, "family_notes": notes_of(fam) if fam else None,
            "may_send": may, "by": by,
            "send": ("you may press the last button for THIS posting" if may else
                     "fill everything, stop BEFORE the last button, show the person what will be sent and ask; press it only after their own yes in this chat, for this posting" if g is None else
                     f"fill everything, stop BEFORE the last button, leave the tab open, then: jobs.py apply {e['id']} --ask (it gives the one question for him)"),
            "rules": RULES_OF_THE_FORM}


def to_copy(e):
    """what a form usually asks, with their answers, for the person who fills it in themselves"""
    f, ans = facts(), rj(ANSWERS, {})
    rows = [("Name", f.get("name")), ("E-mail", f.get("email")), ("Phone", f.get("phone")), ("Where you live", f.get("location")), ("LinkedIn", f.get("linkedin")), ("GitHub", f.get("github"))]
    rows += [(k.replace("_", " ").capitalize(), v) for k, v in ans.items() if not k.startswith("_")]
    rows += [*(ans.get("_questions") or {}).items(), *(e.get("form_answers") or {}).items()]
    return [{"what": k, "say": str(v)} for k, v in rows if str(v or "").strip()]


def close(a, state, **more):
    rows, e = find(a.id)
    e.update({"state": state, **more})
    save_ledger(rows)
    return e


def cmd_applied(a):
    rows, e = find(a.id)
    if e["state"] == "applied":
        raise Refused("that one is marked as applied already: its stage and its history stay as they are")
    if len(a.proof.strip()) < 12:
        raise Refused("--proof is what the confirming page said, in its words")
    by = "his yes" if e.get("yes_at") and time.time() - e["yes_at"] < 6 * 3600 else ("rule" if (rule_now() or {}).get("left_today", 0) > 0 else ("his yes in the chat" if gate() is None else ""))
    if not by:
        e.update({"state": "needs_him", "why": "an application was reported sent without his yes or a rule that holds: he must know", "proof": a.proof.strip()[:400], "applied_on": dt.date.today().isoformat(), "by": "NOT ALLOWED"})
        save_ledger(rows)
        return {"ok": False, "error": "nothing allowed this application to be sent. Tell him now, plainly, what was sent and where."}
    e = close(a, "applied", applied_on=dt.date.today().isoformat(), by=by, proof=a.proof.strip()[:400], why=e.get("why"))
    return {"id": e["id"], "state": "applied", "say": f"Applied: {e['title']} at {e['company']}.", "left_today": (rule_now() or {}).get("left_today")}


def mark_applied(e, by, note=""):
    """they applied themselves and say so: the application starts its life here, once"""
    if e["state"] == "applied":
        raise Refused("that one is marked as applied already: its stage and its history stay as they are")
    note = " ".join(str(note or "").split())[:400]
    today = dt.date.today().isoformat()
    e.update({"state": "applied", "applied_on": today, "by": by, "proof": note or "marked as applied by hand", "stage": "applied", "outcome": "", "when": "",
              "history": [{"at": today, "what": "applied", "note": note, "was": e["state"]}]})
    return e


def restore(e):
    """a posting passed over goes back to be scored; one marked as applied by a slip is where it was, as if never sent.
    A slip is their own mark with nothing after it: anything else is the record of an application, and stays."""
    if e["state"] != "applied":
        for k in ("declined", "twin"):
            e.pop(k, None)
        e.update({"state": "new", "fit_before": e.get("fit"), "why_before": e.get("why")})
        return e
    first, *later = e.get("history") or [{}]
    if later or not first.get("was") or (e.get("auto") or {}).get("result") == "sent":
        raise Refused("only a posting you marked as applied yourself, with nothing noted on it since, can be taken back: close this one under Applications instead (withdrawn, rejected, no answer)")
    for k in ("applied_on", "by", "proof", "stage", "outcome", "when", "history"):
        e.pop(k, None)
    e["state"] = first["was"]
    return e


def cmd_needs_him(a):
    e = close(a, "needs_him", needs=a.why.strip()[:400], needs_at=(a.at or "").strip(), needs_since=time.strftime("%Y-%m-%d %H:%M"))
    return {"id": e["id"], "state": "needs_him", "say": f"{e['title']} at {e['company']} needs you: {e['needs']}"}


def cmd_decline(a):
    """they said no to a posting (fit, ready or needs_him): it goes to Passed over"""
    _, e = find(a.id)
    if e["state"] == "applied":
        raise Refused("that application was sent: it cannot be passed over. Close it under Applications instead (withdrawn, rejected, no answer)")
    e = close(a, "skipped", why="declined by him" + (": " + a.why.strip()[:300] if a.why.strip() else ""), declined=int(time.time()))
    return {"id": e["id"], "state": "skipped", "say": f"Passed over: {e['title']} at {e['company']}."}


def cmd_failed(a):
    e = close(a, "failed", failed_why=a.why.strip()[:400])
    return {"id": e["id"], "state": "failed"}


def cmd_question(a):
    d = rj(ANSWERS, {})
    q = " ".join(a.text.split())[:300]
    d.setdefault("_questions", {})
    d["_questions"].setdefault(q, "")
    wj(ANSWERS, d)
    e = close(a, "needs_him", needs=f"a form question only you can answer: {q}", needs_since=time.strftime("%Y-%m-%d %H:%M"))
    return {"id": e["id"], "state": "needs_him", "ask_him": q, "then": f"jobs.py answers set-question \"{q}\" \"his answer in his words\"; the application can then be taken up again"}


def cmd_learn(a):
    name = re.sub(r"[^a-z0-9.~-]", "_", (host_of(a.site) if "." in a.site and a.site not in dict(FAMILIES) else a.site).lower())
    text = open(a.file, encoding="utf-8", errors="replace").read().strip()
    if len(text) < 40:
        raise Refused("notes that short teach nothing: the path to the form, its fields, what tripped you, what worked")
    if re.search(r"(?i)\b(password|passwort|mot de passe)\s*[:=]\s*\S+", text):
        raise Refused("no password belongs in notes")
    os.makedirs(SITES, exist_ok=True)
    wj_text = os.path.join(SITES, name + ".md")
    with open(wj_text, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"<!-- {name}: learnt {dt.date.today()} -->\n" + text[:6000] + "\n")
    return {"site": name, "saved": wj_text}


def cmd_site(a):
    h = host_of(a.site) if "." in a.site else a.site.lower()
    fam = family_of(h)
    return {"site": h, "family": fam, "notes": notes_of(h) or None, "family_notes": notes_of(fam) if fam else None,
            "account": next((x for x in rj(ACCOUNTS, []) if x.get("host") == h), None)}


def cmd_account(a):
    """an account that now exists for him on a site: where, which login, where the password is kept. Never the password."""
    h = host_of(a.site)
    rows = [x for x in rj(ACCOUNTS, []) if x.get("host") != h]
    rows.append({"host": h, "company": a.company, "login": a.login, "password": a.password_kept or "in Chrome's password manager (he set it)", "made": dt.date.today().isoformat(),
                 "made_by": a.made_by, "verified": bool(a.verified), "sign_in": a.sign_in or ""})
    save_profile(ACCOUNTS, rows)
    return {"account": rows[-1]}


OPEN_FITS = ("needs_him", "ready", "fit")    # judged a fit and not applied yet


def regions():
    """how the shortlist is split (criteria.json `regions`): [(key, name, note, words)]; the one without words takes the rest. None given: one list."""
    rs = [(r["key"], r.get("name") or r["key"], r.get("note") or "", [fold(w) for w in r.get("words") or []]) for r in criteria().get("regions") or [] if r.get("key")]
    return rs or [("all", "All", "", [])]


def region_of(location):
    loc = fold(location or "")
    rs = regions()
    for k, _, _, ws in rs:
        if ws and any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", loc) for w in ws):
            return k
    return next((k for k, _, _, ws in rs if not ws), rs[-1][0])


NO_ACCOUNT = ("greenhouse", "lever", "ashby", "workable", "recruitee", "teamtailor", "personio", "smartrecruiters", "bamboohr")
ACCOUNT = ("workday", "successfactors", "taleo", "oracle", "icims", "avature", "jobvite", "softgarden")


def how_of(e, accounts=None):
    """how one applies to a posting, easiest first: (0 a form right there, 1 the employer's site without an account or with his, 2 not known yet, 3 an account to make), in words"""
    ap = e.get("apply") or {}
    m, url = ap.get("method") or "", ap.get("url") or ""
    if m == "form":
        return 0, "form on jobs.ch"
    if m == "linkedin_easy_apply":
        return 0, "LinkedIn Easy Apply"
    if m == "efinancialcareers":
        return 1, "on eFinancialCareers (one account there serves all)"
    if not url or re.search(r"linkedin\.com|" + feeds.HOSTS, url):
        url = e.get("url") if not re.search(r"linkedin\.com|" + feeds.HOSTS, e.get("url") or "") else ""
    if not url:
        return 2, "employer's site (not opened yet)"
    host = host_of(url)
    fam = family_of(host)
    if any(x.get("host") == host for x in (rj(ACCOUNTS, []) if accounts is None else accounts)):
        return 1, "employer's site, your account exists"
    if fam in NO_ACCOUNT:
        return 1, f"employer's site, no account needed ({fam})"
    if fam in ACCOUNT:
        return 3, f"employer's site, account to make ({fam})"
    return 2, "employer's site"


def open_fits(rows=None):
    """every posting judged a fit and not applied yet, split by region; in each: the ones easiest to apply to first, then the best fit"""
    rows = ledger() if rows is None else rows
    accounts = rj(ACCOUNTS, [])
    fits = [e for e in rows if e["state"] in OPEN_FITS]
    for e in fits:
        e["_how"] = how_of(e, accounts)
    fits.sort(key=lambda e: (e["_how"][0], -(e.get("fit") or 0), -(e.get("found") or 0)))
    return {k: [e for e in fits if region_of(e.get("location")) == k] for k, _, _, _ in regions()}


def book(quiet=False):
    """the workbook he checks, written again from the ledger (skipped without a word when he has it open)"""
    rows = sorted(ledger(), key=lambda e: -(e.get("found") or 0))
    day = lambda t: time.strftime("%Y-%m-%d", time.localtime(t)) if t else ""
    lab = {"applied": "Applied", "ready": "Ready", "needs_him": "Needs you", "fit": "A fit", "new": "Not judged", "failed": "Failed"}
    apps = [[e.get("applied_on") or "", lab.get(e["state"], e["state"]), e["company"], e["title"], e.get("location"), e.get("fit"), e.get("source"), (e.get("apply") or {}).get("method"),
             e.get("by"), e.get("proof") or e.get("needs") or e.get("failed_why") or e.get("why"), e.get("url"), e.get("folder"), day(e.get("found"))]
            for e in rows if e["state"] == "applied"]
    apps.sort(key=lambda r: r[0] or "")
    accts = [[x.get("made"), x.get("company"), x.get("host"), x.get("login"), x.get("password"), "yes" if x.get("verified") else "no", x.get("made_by"), x.get("sign_in")] for x in rj(ACCOUNTS, [])]
    todo = {"needs_him": lambda e: e.get("needs") or "create the account", "ready": lambda e: "validate and send (CV and letter are written)"}
    needs = [[e.get("needs_since") or day(e.get("judged") or e.get("found")), e["company"], e["title"], todo[e["state"]](e), e.get("fit"),
              e.get("needs_at") or (e.get("apply") or {}).get("url") or e.get("url"), e["id"]]
             for s in ("needs_him", "ready") for e in rows if e["state"] == s]
    by_region = open_fits(rows)
    rub = rubric()
    marks = lambda e: " · ".join(f"{d.get('name') or d['key']} {e['scores'][d['key']]:g}" for d in rub if d["key"] in (e.get("scores") or {}))
    fits = {k: [[e.get("fit"), e["company"], e["title"], e.get("location"), e["_how"][1], marks(e), e.get("why"), e.get("url"), e["id"]] for e in by_region[k]] for k, _, _, _ in regions()}
    folder = jobs_folder()
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "Job applications.xlsx")
    open_details = sum(1 for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and not str(v).strip())
    passed = [[day(e.get("found")), e["company"], e["title"], e.get("location"), e.get("fit"), e.get("why"), e.get("url")] for e in rows if e["state"] == "skipped"][:400]
    data = {"sheets": [["Applications", ["Applied on", "State", "Company", "Role", "Where", "Fit", "Found on", "Applied through", "Sent by", "Proof / what it waits for / why", "Posting", "Folder", "Found"], apps],
                       ["Accounts", ["Made", "Company", "Site", "Login", "Password", "Verified", "Made by", "Sign-in page"], accts],
                       ["Needs you", ["Since", "Company", "Role", "What you must do", "Fit", "Posting", "Id"], needs],
                       *[[f"Fits - {name}"[:31], ["Fit", "Company", "Role", "Where", "Apply via", "Scores (0-10)", "Why", "Posting link", "Id"], fits[k]] for k, name, _, _ in regions()],
                       ["Passed over", ["Found", "Company", "Role", "Where", "Fit", "Why", "Posting"], passed]]}
    job = os.path.join(tempfile.mkdtemp(prefix="jobs-"), "book.json")
    wj(job, data)
    try:
        r = subprocess.run([python_with("openpyxl"), os.path.join(DIR, "book.py"), job, out], capture_output=True, text=True, encoding="utf-8", timeout=120)
        ok = r.returncode == 0
        err = (r.stderr or "")[-200:]
    except Refused as ex:
        ok, err = False, str(ex)
    if not ok and not quiet:
        raise Refused("the workbook could not be written (is it open in Excel?): " + err)
    return {"book": out, "written": ok, "applications": len(apps), "accounts": len(accts), "needs_him": len(needs), **{"fits_" + k: len(fits[k]) for k, _, _, _ in regions()}, "answers_missing": open_details}


def cmd_book(a):
    return book()


def cmd_show(a):
    _, e = find(a.id)
    return {k: (v[:1500] if k == "text" else v) for k, v in e.items()}


def cmd_style(a):
    """his own rules for a CV and a letter (profile style.md): they win over the general ones in the skill"""
    try:
        return {"style": open(prof("style.md"), encoding="utf-8").read()}
    except OSError:
        return {"style": None, "say": "No style of his own: the general rules of the skill apply."}


NEEDED = ("work_permit", "notice_period", "earliest_start", "salary_expectation")      # what nearly every form asks; the rest of answers.json is asked when a form does


_making = threading.Lock()                   # the page asks for several things at once: none reads a file another is still copying


def cmd_setup(a):
    """the profile of the person this works for: makes the folder from the examples when it is not there, and says what is still to ask"""
    made = []
    os.makedirs(PROFILE, exist_ok=True)
    ex = os.path.join(DIR, "profile.example")
    with _making:
        for n in sorted(os.listdir(ex)) if os.path.isdir(ex) else []:
            if not os.path.exists(prof(n)):
                shutil.copy(os.path.join(ex, n), prof(n))
                made.append(n)
    f, c, ans, pr = facts(), criteria(), rj(ANSWERS, {}), rj(PROJECTS, {})
    said = lambda *keys: all(c.get(k) for k in keys)
    blank = [k for k in NEEDED if k in ans and not str(ans[k]).strip() and not (k == "work_permit" and str(ans.get("authorised_to_work") or "").strip())]
    steps = [
        ("who you are", "about", bool(f.get("name") and f.get("experience")),
         "His CV: a file of his, or his LinkedIn profile saved as a PDF by him (on his profile: More, Save to PDF). Write facts.json from it in his words and read it back to him; only what he confirms stays.",
         "facts.json"),
        ("where applications are sent from", "about", bool(f.get("email")), "Which e-mail address and phone number go on applications?", "facts.json: email, phone"),
        ("what you want", "want", bool(c.get("goal")), "In his own words: what kind of work, in which sectors, and what he wants it to lead to. Keep his words as criteria.goal.", "criteria.json: goal"),
        ("what is out", "want", said("exclude"), "What he does not want at all (kinds of role, kinds of company, his current employer, levels too junior or too senior).", "criteria.json: exclude, not, not_companies, experience"),
        ("where", "want", any(feeds.land(c).values()) and said("places"), "Which country, which cities or regions, and whether the shortlist is split by region.", "criteria.json: country, places, search_places, regions, linkedin_places"),
        ("how a posting is scored", "want", said("rubric"), "From his goal, write three to five dimensions (what makes a role good for HIM), each with a weight and a 0-10 guide; read them back to him.", "criteria.json: rubric, min_fit"),
        ("what to look for", "want", said("searches", "title_any"), "Derive the searches and the title words from his goal and sectors; he need not be asked.", "criteria.json: searches, title_any, linkedin_searches"),
        ("what forms ask", "applying", not blank, "Ask each missing answer once: " + (", ".join(blank) or "none missing") + ". The other answers (address, date of birth...) are asked when a form asks them.", "jobs.py answers set KEY \"value\""),
        ("what a letter can draw on", "about", bool(pr.get("projects") or pr.get("interests") or pr.get("none")), "His own projects and interests, each in a sentence or two of his.", "projects.json"),
        ("job sites of your own", "sources", bool(rj(BOARDS, [])) or bool(c.get("no_own_sites")),
         "Do they already search on sites of their own (bookmarked searches with filters, employers' careers pages)? Each one: jobs.py board add NAME --url ADDRESS, then jobs.py board read NAME to learn it. None: set no_own_sites to true in criteria.json.",
         "jobs.py board add"),
        ("who sends", "applying", True, "Each application waits for his yes unless he gives a standing rule himself: jobs.py allow rule. Never set for him.", "his spoken yes"),
    ]
    todo = [{"step": n, "area": area, "ask": q, "goes_into": w} for n, area, done, q, w in steps if not done]
    return {"profile": PROFILE, "made": made, "done": [n for n, _, done, _, _ in steps if done], "to_do": todo,
            "say": "The job search is set up." if not todo else f"{len(todo)} things to settle before the job search can run: " + ", ".join(t["step"] for t in todo) + ".",
            "how": "One question at a time, in order; write each answer into the profile file named, in his words. About ten minutes for someone new."}
