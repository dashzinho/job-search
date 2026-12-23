"""A posting coming in and being judged: whether it is plainly not for them, whether it is known already, its scores and its fit."""
import hashlib, re, time

from . import store
from .base import (Refused, criteria, find, fold, ledger, save_ledger)


PAID_THROUGH = re.compile(r"\bpayroll (partner|provider|company|firm)")          # who pays a contractor, not what the job is (linkedin_page.js has the same)


def is_firm(name, company):
    """is this employer the one named? Whole words only: EY is EY and EY-Parthenon, not 3rd-eyes or Meyer"""
    n = fold(name).strip()
    return bool(n) and re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", fold(company)) is not None


def plainly_not(title, location, text="", searched=False, company=""):
    """a reason when the posting is plainly outside criteria.json (a role he excluded, a place outside the area), else None"""
    c = criteria()
    t = " " + PAID_THROUGH.sub(" ", fold(title)) + " "

    def has(n):  # from the start of a word (ERP is not in "enterprise"); a short word or one written with a space after it only whole (AI is not in "airline")
        f = fold(n)
        return re.search(r"(?<![a-z])" + re.escape(f.strip()) + (r"(?![a-z])" if f.endswith(" ") or len(f.strip()) <= 3 else ""), t)
    for n in c.get("not_companies", []):
        if is_firm(n, company):
            return f"an employer you ruled out ({n})"
    for n in c.get("not", []):
        if has(n):
            return f"a kind of role you ruled out ({n.strip()})"
    if searched:  # found by a search in one of his places: the place is right, the title has to say something
        any_of = c.get("title_any", [])
        if any_of and not any(has(w) for w in any_of):
            return "the title has none of the words you look for"
        return None
    where = fold(location) + " " + fold(text)[:1500]
    places = [fold(p) for p in c.get("places", []) + c.get("also_ok", [])]
    if location and places and not any(p in where for p in places):
        return f"outside the area ({location})"
    return None


def sweep():
    """the title words or the ruled-out employers changed: open postings they now rule out are passed over (no model needed). How many."""
    rows, n = ledger(), 0
    for e in rows:
        if e["state"] in ("new", "fit"):
            why = plainly_not(e.get("title") or "", "", company=e.get("company") or "")
            if why:
                e.update({"state": "skipped", "why": why, "fit_before": e.get("fit"), "why_before": e.get("why")})
                n += 1
    if n:
        save_ledger(rows)
    return n



def key_of(url, title, company):
    key = fold(url.split("?")[0].rstrip("/")) if url else fold(f"{company}|{title}")
    return hashlib.sha256(key.encode()).hexdigest()[:8]


FIRM_WORDS = set("sa ag sarl gmbh ltd llc plc inc co cie group groupe gruppe bank banque banca the and et und suisse schweiz switzerland swiss international "
                 "holding holdings partners management services".split())


def firm(name):
    return {w for w in re.findall(r"[a-z0-9]+", fold(name)) if w not in FIRM_WORDS and len(w) > 2}


def bare(title):
    """a title without what boards add to it: (80-100%), (m/f/d), a percentage, punctuation"""
    t = re.sub(r"\(.*?\)|\b[mfhw]\s*/\s*[mfhwdx](\s*/\s*[mfhwdx])*\b|\d+\s*-?\s*\d*\s*%", " ", fold(title))
    return " ".join(re.findall(r"[a-z0-9+#&]+", t))


def same_title(a, b):
    a, b = bare(a), bare(b)
    short, long = sorted((a, b), key=len)
    return bool(short) and (a == b or (len(short) >= 18 and long.startswith(short)))


def twin_of(rows, jid, title, company):
    """the entry that is this posting already: the same address, or the same title at the same employer (also named a little differently on another board)"""
    f = firm(company)
    return next((e for e in rows if e["id"] == jid or (same_title(e.get("title"), title) and (fold(e.get("company")) == fold(company) or (f and f & firm(e.get("company")))))), None)


def put(rows, url, title, company, location, source, text, searched=False, **more):
    """one posting into the ledger (rows is changed, not saved): the entry and whether it was new"""
    jid = key_of(url, title, company)
    twin = twin_of(rows, jid, title, company)
    if twin:
        return twin, False
    why = plainly_not(title, location, text, searched, company)
    e = store.Row({"id": jid, "source": source or "", "url": url or "", "title": title.strip(), "company": company.strip(), "location": (location or "").strip(), "text": (text or "").strip()[:20000],
         "found": int(time.time()), "state": "skipped" if why else "new", **({"why": why} if why else {}), **more})
    rows.append(e)
    return e, True


def cmd_add(a):
    text = ""
    if a.text_file:
        text = open(a.text_file, encoding="utf-8", errors="replace").read()
    rows = ledger()
    e, new = put(rows, a.url, a.title, a.company, a.location, a.source, text)
    if not new:
        return {"id": e["id"], "already": e["state"], "title": e["title"], "company": e["company"]}
    save_ledger(rows)
    return {"id": e["id"], "state": e["state"], **({"why": e["why"]} if e.get("why") else {"next": "judge it: jobs.py next"})}


JUDGE_KEYS = ("goal", "rubric", "exclude", "experience", "location_rule", "target_companies", "notes", "min_fit")


def rubric():
    """the dimensions a posting is scored on (criteria.json `rubric`): [{key, name, weight, guide}], or [] when the profile has none"""
    return [d for d in (criteria().get("rubric") or []) if isinstance(d, dict) and d.get("key")]


def fit_of(scores):
    rub = rubric()
    total = sum(float(d.get("weight", 1)) for d in rub) or 1
    return round(10 * sum(float(d.get("weight", 1)) * scores[d["key"]] for d in rub) / total)


def cmd_next(a):
    new = [e for e in ledger() if e["state"] == "new"]
    if not new:
        return {"none": True, "say": "No new postings wait for a judgement."}
    e = new[0]
    c = criteria()
    rub = rubric()
    if rub:
        how = ("Judge the WORK the posting describes, not its keywords, against criteria.goal. Score each dimension of criteria.rubric from 0 to 10 as its guide says: "
               f"jobs.py judge ID --scores {','.join(d['key'] + '=N' for d in rub)} --why \"one sentence: what the work is, and what speaks against it\". "
               "If one of criteria.exclude applies, add --out \"which one\": the posting is passed over whatever its scores. "
               "The tool computes the fit from the weights and ranks; never bend a score to reach a fit you have in mind.")
    else:
        how = "jobs.py judge ID --fit 0-100 --why \"one sentence\": how well the WORK fits criteria.goal (not the keywords), and what speaks against it."
    return {"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "url": e["url"], "text": e["text"][:7000], "waiting": len(new),
            "criteria": {k: c[k] for k in JUDGE_KEYS if k in c}, "next": how}


def reads_linkedin():
    """may LinkedIn's pages be read for them? Off for somebody new until they switch it on; a profile from before the switch keeps what it had"""
    return (criteria().get("auto") or {}).get("linkedin") is not False


def cmd_judge(a):
    rows, e = find(a.id)
    rub = rubric()
    more = {}
    if rub and a.scores:
        try:
            scores = {k.strip(): float(v) for k, v in (p.split("=") for p in a.scores.split(",") if p.strip())}
        except ValueError:
            raise Refused("--scores is key=number pairs, like " + ",".join(d["key"] + "=7" for d in rub))
        lack = [d["key"] for d in rub if d["key"] not in scores]
        if lack or any(not 0 <= v <= 10 for v in scores.values()):
            raise Refused("every dimension gets a score from 0 to 10; missing or out of range: " + ", ".join(lack or [k for k, v in scores.items() if not 0 <= v <= 10]))
        fit = fit_of(scores)
        more["scores"] = {d["key"]: scores[d["key"]] for d in rub}
    elif rub:
        raise Refused("this profile scores by dimension: --scores " + ",".join(d["key"] + "=N" for d in rub) + " (jobs.py next shows the guides)")
    elif a.fit is None or not 0 <= a.fit <= 100:
        raise Refused("--fit is 0 to 100")
    else:
        fit = a.fit
    out = (a.out or "").strip()
    if out:
        fit = min(fit, 40)
    floor = int(criteria().get("min_fit", 70))
    e.pop("scores", None)
    e.pop("judged_by", None)
    if getattr(a, "by", ""):
        more["judged_by"] = a.by
    e.update({"fit": fit, "why": (("out: " + out + ". ") if out else "") + a.why.strip()[:400], "state": "fit" if fit >= floor and not out else "skipped", "judged": int(time.time()), **more})
    save_ledger(rows)
    return {"id": e["id"], "state": e["state"], "fit": fit, **({"next": f"write his CV and letter for it, then: jobs.py tailor {e['id']} --cv cv.json --letter letter.json"} if e["state"] == "fit" else {})}


def cmd_rejudge(a):
    """the criteria changed: postings judged before go back to `new` to be judged again (never one he declined, one applied to, or one already written for)"""
    rows = ledger()
    n = 0
    live = [e for e in rows if e["state"] in ("fit", "new")]
    for i, e in enumerate(live):          # the same posting kept twice from two boards: one stays
        for o in live[:i]:
            if o["state"] != "skipped" and same_title(o["title"], e["title"]) and firm(o["company"]) & firm(e["company"]):
                e.update({"state": "skipped", "twin": o["id"], "why": f"the same posting as {o['id']} ({o['source']})"})
                break
    for e in rows:
        again = e["state"] == "fit" or (e["state"] == "skipped" and e.get("judged") and not e.get("declined") and not e.get("twin") and (e.get("fit") or 0) >= a.above)
        if again:
            e.update({"state": "new", "fit_before": e.get("fit"), "why_before": e.get("why")})
            n += 1
    save_ledger(rows)
    return {"again": n, "say": f"{n} postings go back to be judged under the criteria as they are now.", "next": "jobs.py next"}
