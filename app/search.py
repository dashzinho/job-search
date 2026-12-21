"""Looking for postings on the boards that are read as data (eFinancialCareers, jobs.ch)."""
import datetime as dt, html, json, re, time

from . import log, store

from .base import (BOARDS, LEDGER, criteria, ledger, rj)
from .postings import (key_of, plainly_not, put, twin_of)


FEED = "https://www.jobs.ch/api/v1/public/search"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def feed(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def feed_text(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en,fr;q=0.8,de;q=0.6"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def plain(markup):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", str(markup or ""))
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/tr)\s*/?>", "\n", t)
    t = re.sub(r"(?i)<\s*li[^>]*>", "- ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


EFC = "https://job-search-api.efinancialcareers.com/v1/efc/jobs/search"   # the finance job board: public, the whole country in one call


def keep_new(fresh):
    """the postings just found, into the ledger as it is NOW (a judgement made meanwhile is not written over)"""
    store.add(LEDGER, fresh)


PROGRESS = {"running": False, "step": "", "found": 0, "started": 0, "done": 0}     # a search under way, for whoever watches (the page)


def progress(step, found=None):
    PROGRESS["step"] = step
    if found is not None:
        PROGRESS["found"] = found


def cmd_search(a):
    """what is new on the boards, newest first; a posting seen before costs nothing; saved as it goes.
    The finance board (eFinancialCareers) is read whole for the country: every posting, then the title decides.
    jobs.ch / jobup.ch (Switzerland) are asked search by search."""
    import urllib.parse
    c = criteria()
    src = {"efinancialcareers": True, "jobs_ch": (c.get("country") or {}).get("code", "CH") == "CH", **(c.get("sources") or {})}
    country = c.get("country") or {"name": "Switzerland", "code": "CH"}
    rest = getattr(a, "region", "") == "rest"
    only = getattr(a, "source", "") or ""
    searches = [a.query] if a.query else c.get("searches", [])
    places = (c.get("search_places_rest") or [""]) if rest else (c.get("search_places") or [""])
    days = a.days or int(c.get("max_age_days", 30))
    rows, seen, added, skipped, errors, fresh = ledger(), set(), [], 0, [], []
    known = {e.get("feed_id") for e in rows if e.get("feed_id")} | {e.get("efc_id") for e in rows if e.get("efc_id")}
    now = dt.datetime.now(dt.timezone.utc)

    def age_of(stamp):
        try:
            return (now - dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))).days
        except Exception:
            return 0

    def took(e, new):
        nonlocal skipped
        if not new:
            return
        fresh.append(e)
        if e["state"] == "new":
            added.append({"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "source": e["source"]})
        else:
            skipped += 1

    def efc(q, pages):
        for page in range(1, pages + 1):
            progress(f"eFinancialCareers, page {page}", len(added))
            try:
                d = feed(EFC + "?" + urllib.parse.urlencode({"q": q, "location": country["name"], "countryCode2": country["code"], "page": page, "pageSize": 50, "language": "en", "sortBy": "postedDate"}))
            except Exception as ex:
                log.caught("search efc")
                errors.append(f"efinancialcareers {q or '(all)'} p{page}: {str(ex)[:80]}")
                break
            time.sleep(0.7)
            for doc in d.get("data") or []:
                fid = "efc" + str(doc.get("jobId") or doc.get("id") or "")
                where = (doc.get("jobLocation") or {})
                if fid == "efc" or fid in seen or fid in known or (where.get("country") or country["name"]) != country["name"] or age_of(doc.get("postedDate")) > days:
                    continue
                seen.add(fid)
                url = "https://www.efinancialcareers.com" + (doc.get("detailsPageUrl") or "")
                took(*put(rows, url, doc.get("title") or "", doc.get("companyName") or "(company not named)", where.get("displayName") or country["name"], "efinancialcareers",
                          plain(doc.get("description") or doc.get("summary")), searched=True, efc_id=fid, published=(doc.get("postedDate") or "")[:10],
                          apply={"method": "external" if doc.get("isExternalApplication") else "efinancialcareers", "url": url, "questions": []}))
            if page >= int((d.get("meta") or {}).get("pageCount") or 1):
                break
            if fresh:
                keep_new(fresh)

    if src["efinancialcareers"] and only in ("", "efc"):
        if a.query:
            efc(a.query, 2)
        else:
            efc("", 40)   # the whole board for the country (about 1,500 postings for Switzerland): nothing is missed for want of a keyword
        if fresh:
            keep_new(fresh)
    for q in (searches if src["jobs_ch"] and only in ("", "jobs.ch") else []):
        for place in places:
            progress(f"jobs.ch: {q}" + (f" in {place}" if place else ""), len(added))
            docs = []
            for page in range(1, (5 if not place else 3) + 1):  # the feed gives 20 a page at most; the whole country gets more pages
                try:
                    d = feed(FEED + "?" + urllib.parse.urlencode({"query": q, "location": place, "rows": 20, "sort": "date", "page": page}))
                except Exception as ex:
                    log.caught("search cmd_search")
                    errors.append(f"{q} / {place}: {str(ex)[:80]}")
                    break
                time.sleep(0.7)
                docs += d.get("documents") or []
                if page >= int(d.get("num_pages") or 1) or (docs and age_of(docs[-1].get("publication_date")) > days):
                    break
            for doc in docs:
                fid = doc.get("job_id")
                if not fid or fid in seen or fid in known or not doc.get("is_active", True):
                    continue
                seen.add(fid)
                if age_of(doc.get("publication_date")) > days:
                    continue
                title, company, where = doc.get("title") or "", doc.get("company_name") or "(company not named)", doc.get("place") or ""
                links = doc.get("_links") or {}
                url = (next((links[k] for k in [f"detail_{x}" for x in (c.get("languages") or []) + ["en", "fr", "de"]] if links.get(k)), {}).get("href") or "").replace("jobup.ch", "jobs.ch")
                more = {"feed_id": fid, "published": (doc.get("publication_date") or "")[:10]}
                if plainly_not(title, where, searched=True, company=company):
                    took(*put(rows, url, title, company, where, "jobs.ch", "", searched=True, **more))
                    continue
                if twin_of(rows, key_of(url, title, company), title, company):
                    continue
                try:
                    det = feed(f"{FEED}/job/{fid}")
                    time.sleep(0.7)
                except Exception as ex:
                    log.caught("search cmd_search")
                    errors.append(f"{title}: {str(ex)[:80]}")
                    continue
                more["apply"] = {"method": det.get("application_method") or "", "url": det.get("application_url") or det.get("external_url") or "",
                                 "questions": det.get("application_questions") or [], "contact": det.get("contact_person") or det.get("contacts") or []}
                took(*put(rows, url, title, company, where, "jobs.ch", plain(det.get("template_text") or det.get("template") or doc.get("preview")), searched=True, **more))
        if fresh:
            keep_new(fresh)   # search by search: a run that is cut short keeps what it found
    waiting = sum(1 for e in ledger() if e["state"] == "new")
    by = {}
    for x in added:
        by[x["source"]] = by.get(x["source"], 0) + 1
    return {"new": added[:60], "found": len(added), "by_source": by, "passed_over": skipped, "waiting": waiting, **({"errors": errors[:5]} if errors else {}),
            "say": f"{len(added)} new postings ({', '.join(f'{n} on {k}' for k, n in by.items())}), {waiting} waiting for a judgement." if added else ("Nothing new on the job boards." if any(src.values()) else "The two built-in job boards (finance jobs; Switzerland) do not cover your search, so nothing is read there: your own sites are what counts."),
            **({"own_sites": [b["key"] for b in rj(BOARDS, [])], "own_sites_next": "their own job sites are read one by one: jobs.py board read NAME"} if rj(BOARDS, []) and not a.query else {}),
            **({"next": "judge them one by one: jobs.py next"} if waiting else {})}
