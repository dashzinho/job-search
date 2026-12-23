"""After it is sent: the stages of an application, following up, the counts, and the answers forms ask for."""
import datetime as dt, os, re

from .base import (ANSWERS, DIR, Refused, STATES, criteria, data, find, ledger, rj, save_ledger, save_profile, wj)
from .applying import (rule_now)


# An application that was sent goes on: an answer, an interview, an offer, an end. `stage` says where it stands,
# `history` what happened and when. Only the person (or their agent, on their word) moves it.

STAGES = [("applied", "Applied"), ("replied", "Heard back"), ("interview", "Interview"), ("offer", "Offer"), ("closed", "Closed")]
OUTCOMES = ("rejected", "withdrawn", "no answer", "accepted")


def stage_of(e):
    return e.get("stage") or "applied"


def history_of(e):
    return e.get("history") or ([{"at": e.get("applied_on") or "", "what": "applied", "note": ""}] if e.get("state") == "applied" else [])


def waiting_days(e):
    """days since anything last happened on an application that still waits for the other side"""
    h = history_of(e)
    try:
        last = dt.date.fromisoformat(str(h[-1]["at"])[:10])
    except (ValueError, IndexError, KeyError, TypeError):
        return 0
    return max(0, (dt.date.today() - last).days)


def follow_up_due(e):
    days = int(criteria().get("follow_up_days") or 10)
    return e.get("state") == "applied" and stage_of(e) in ("applied", "replied") and waiting_days(e) >= days


def day_of(text):
    """a day as people type it (2027-01-15, 15.01.2027, 15/01/2027, with or without a time) -> 2027-01-15 or 2027-01-15 14:30"""
    t = " ".join(str(text or "").replace("T", " ").split())
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?: (\d{1,2})[:h.](\d{2}))?", t) or None
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.match(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?: (\d{1,2})[:h.](\d{2}))?", t)
        if not m:
            raise Refused(f"{text!r} is not a day I can read: give it as 2027-01-15 or 15.01.2027")
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
    try:
        day = dt.date(y, mo, d)
    except ValueError:
        raise Refused(f"{text!r} is not a day in the calendar")
    return day.isoformat() + (f" {int(m[4]):02d}:{m[5]}" if m[4] else "")


def cmd_stage(a):
    """moves an application on, or notes something that happened: --stage, or --event "followed up" """
    rows, e = find(a.id)
    if e["state"] != "applied":
        raise Refused(f"that posting is {e['state']}: only an application that was sent has stages (mark it applied first)")
    stage, event = str(getattr(a, "stage", "") or "").strip(), " ".join(str(getattr(a, "event", "") or "").split())[:80]
    note, when, outcome = " ".join(str(getattr(a, "note", "") or "").split())[:400], str(getattr(a, "when", "") or "").strip()[:40], str(getattr(a, "outcome", "") or "").strip()
    if stage and stage not in dict(STAGES):
        raise Refused("a stage is one of: " + ", ".join(k for k, _ in STAGES))
    if when:
        when = day_of(when)
    if not stage and not event:
        raise Refused("say what happened: --stage, or --event")
    if stage == "closed" and outcome not in OUTCOMES:
        raise Refused("closing needs how it ended: " + ", ".join(OUTCOMES))
    h = history_of(e)
    h.append({"at": dt.date.today().isoformat(), "what": stage or event, "note": note, **({"when": when} if when else {}), **({"outcome": outcome} if stage == "closed" else {})})
    e["history"] = h[-60:]
    if stage:
        e["stage"] = stage
        e["outcome"] = outcome if stage == "closed" else ""
        e["when"] = when if stage == "interview" else ""
    save_ledger(rows)
    name = dict(STAGES).get(stage, event)
    return {"id": e["id"], "stage": stage_of(e), "say": f"{e['title']} at {e['company']}: {name.lower()}" + (f" ({outcome})" if stage == "closed" else "") + "."}


def cmd_list(a):
    rows = [e for e in ledger() if not a.state or e["state"] == a.state]
    return {"postings": [{k: e.get(k) for k in ("id", "state", "fit", "title", "company", "location", "source", "why")} for e in sorted(rows, key=lambda e: -e.get("found", 0))[:a.limit]], "total": len(rows)}


def counts():
    c = {s: 0 for s in STATES}
    for e in ledger():
        c[e["state"]] = c.get(e["state"], 0) + 1
    return c


def cmd_status(a):
    c = counts()
    missing = [k for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and not str(v).strip()]
    say = (f"{c['applied']} applied, {c['ready']} ready with CV and letter, {c['fit']} judged a fit and waiting for their documents, {c['new']} not judged yet, "
           f"{c['needs_him']} need you, {c['skipped']} passed over.")
    r = rule_now()
    return {"counts": c, "answers_missing": missing, "say": say, "rule": r or "none: each application needs your yes", **told_of_linkedin()}


def told_of_linkedin():
    """reading LinkedIn became a switch: somebody whose profile is older keeps it on, and hears of the risk once"""
    c, seen = criteria(), rj(data("linkedin.json"), {})
    if not c.get("goal") or "linkedin" in (c.get("auto") or {}) or seen.get("told"):
        return {}
    wj(data("linkedin.json"), {**seen, "told": dt.date.today().isoformat()})
    return {"tell_them": "Reading LinkedIn is still on for them, as before. LinkedIn's rules forbid programs that read its pages, an AI in their own browser included, and it can restrict or close an account for it. "
                         "Ask them once whether it stays on; the switch is theirs, in the app under Sources."}


def answers_now():
    """their answers, with every standard key this version knows (one added since their file was made is there, empty; it is written only once they answer it)"""
    d = rj(ANSWERS, {})
    return {**{k: "" for k in rj(os.path.join(DIR, "profile.example", "answers.json"), {}) if not k.startswith("_")}, **d}


def cmd_answers(a):
    d = answers_now()
    if a.what == "set-question" and getattr(a, "posting", ""):          # an answer written for ONE posting's form (why this company, ...): theirs, kept on that posting
        rows, e = find(a.posting)
        q, v = " ".join(str(a.key or "").split())[:300], " ".join(a.value).strip()
        e.setdefault("form_answers", {})[q] = v[:4000]
        (e.get("form_drafts") or {}).pop(q, None)
        save_ledger(rows)
        return {"id": e["id"], "form_answers": e["form_answers"]}
    if a.what == "set-question":
        own = rj(ANSWERS, {})
        own.setdefault("_questions", {})[" ".join(str(a.key or "").split())[:300]] = " ".join(a.value).strip()
        save_profile(ANSWERS, own)
        d = {**d, **own}
    elif a.what == "set":
        if (a.key not in d and not re.fullmatch(r"[a-z]+_level", a.key)) or a.key.startswith("_"):      # german_level, english_level...: only for those a form will ask
            raise Refused(f"no such answer: {a.key} (they are: {', '.join(k for k in d if k != '_')})")
        d[a.key] = " ".join(a.value).strip()
        save_profile(ANSWERS, {**rj(ANSWERS, {}), a.key: d[a.key]})
    return {"answers": {k: v for k, v in d.items() if not k.startswith("_")}, "missing": [k for k, v in d.items() if not k.startswith("_") and not str(v).strip()],
            "form_questions": d.get("_questions") or {}}
