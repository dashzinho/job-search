"""A posting found on a job board: is the same opening on the employer's own hiring page?

Applying on a job board means an account there and a form that a program must not fill (their terms). Many employers
publish the same opening on their own page through a hiring system that gives its list out publicly (ats.py). This
looks there, by the employer's name, for an opening with the same title, and when it finds exactly that, notes its
address as where to apply. Nothing is guessed: no match, no change.

Only public lists are read (no account, no browser), a handful of requests per employer, and what was learnt about an
employer is remembered for a month."""
import re, time, urllib.error

from . import ats, core as C

KNOWN = C.data("employers.json")
BOARDS = [("greenhouse", "https://boards.greenhouse.io/{}"), ("lever", "https://jobs.lever.co/{}"), ("ashby", "https://jobs.ashbyhq.com/{}"),
          ("smartrecruiters", "https://careers.smartrecruiters.com/{}"), ("workable", "https://apply.workable.com/{}"),
          ("recruitee", "https://{}.recruitee.com"), ("personio", "https://{}.jobs.personio.de"), ("personio", "https://{}.jobs.personio.com")]
ON_A_BOARD = r"linkedin\.|indeed\.|xing\.|efinancialcareers\.|jobs\.ch|jobup\.ch|stepstone\.|monster\.|glassdoor\."


def slugs(company):
    """how an employer may be named in an address: 'Example Works AG' -> exampleworks, example-works, example"""
    words = [w for w in re.findall(r"[a-z0-9]+", C.fold(company)) if w not in C.FIRM_WORDS] or re.findall(r"[a-z0-9]+", C.fold(company))
    out = ["".join(words), "-".join(words), words[0] if words else ""]
    return [s for i, s in enumerate(out) if len(s) >= 3 and s not in out[:i]]


def board_of(company):
    """the employer's public job list, by name: {family, url, n} or None. Remembered."""
    key = " ".join(sorted(C.firm(company))) or C.fold(company)
    known = C.rj(KNOWN, {})
    hit = known.get(key)
    if hit and time.time() - hit.get("at", 0) < 30 * 86400:
        return hit.get("board")
    found = None
    for slug in slugs(company):
        for fam, pattern in BOARDS:
            url = pattern.format(slug)
            try:
                posts = ats.read(url, want=lambda t, l: False, company=company, pages=1)
            except (urllib.error.URLError, ValueError, OSError, KeyError, AttributeError):
                posts = None
            time.sleep(0.25)
            if posts:
                named = {C.fold(p.get("company")) for p in posts if p.get("company")}
                if named and not any(C.firm(n) & C.firm(company) or n == C.fold(company) for n in named):
                    continue                    # a list under that name, of another employer
                found = {"family": fam, "url": url, "n": len(posts)}
                break
        if found:
            break
    known[key] = {"at": int(time.time()), "company": company, "board": found}
    C.wj(KNOWN, known)
    return found


def needs(e):
    """is this posting's way to apply one a program must not take (a board), or unknown?"""
    ap = e.get("apply") or {}
    url = ap.get("url") or ""
    if ap.get("resolved"):
        return False
    return not url or bool(re.search(ON_A_BOARD, C.host_of(url))) or ap.get("method") in ("form", "linkedin_easy_apply", "efinancialcareers", "external")


def find(e):
    """the same opening on the employer's own page: its address, or None"""
    fam, m = ats.detect((e.get("text") or "") + " " + (e.get("url") or ""))      # the posting itself names a hiring system
    board = {"family": fam, "url": m.group(0) if m.group(0).startswith("http") else "https://" + m.group(0)} if fam else board_of(e.get("company") or "")
    if not board:
        return None
    try:
        posts = ats.read(board["url"], want=lambda t, l: C.same_title(t, e.get("title")), company=e.get("company") or "", pages=6) or []
    except (urllib.error.URLError, ValueError, OSError, KeyError, AttributeError):
        return None
    same = [p for p in posts if C.same_title(p.get("title"), e.get("title"))]
    if len(same) > 1:                              # the same title in several places: the one in the posting's place
        place = {w for w in re.findall(r"[a-z]{4,}", C.fold(e.get("location")))}
        there = [p for p in same if place & set(re.findall(r"[a-z]{4,}", C.fold(p.get("location"))))]
        same = there if len(there) == 1 else []
    return {"url": same[0]["url"], "family": board["family"], "location": same[0].get("location")} if len(same) == 1 and same[0].get("url") else None


def run(limit=12, note=lambda **k: None):
    """every open fit whose way to apply is a board: look for the employer's own form"""
    rows = C.ledger()
    todo = [e for e in rows if e["state"] in ("fit", "ready") and needs(e) and time.time() - (e.get("resolve_at") or 0) > 7 * 86400][:limit]
    found = []
    for e in todo:
        note(step=f"looking for {e['company']}'s own form")
        hit = find(e)
        fresh, x = C.find(e["id"])
        x["resolve_at"] = int(time.time())
        if hit:
            x["apply"] = {"method": "application_url", "url": hit["url"], "resolved": True, "was": x.get("apply") or None}
            found.append({"id": x["id"], "title": x["title"], "company": x["company"], "at": hit["url"], "family": hit["family"]})
        C.save_ledger(fresh)
    return {"looked": len(todo), "found": found,
            "say": (f"{len(found)} of {len(todo)} board postings are also on the employer's own page: they can be applied to there." if todo else "No posting waits to be looked up.")}
