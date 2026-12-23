"""The job boards built in: each one a file in this folder, each one read as data, no browser, no account.

A board says who it is for and how its postings are read; this file does everything else the same way for all of
them: which ones are on for this person, what was seen before, what is too old, what the title rules out, a pause
between requests, and what went wrong, in words.

A board is a module with:
    NAME        its key in criteria.json "sources" (the person's switches) and in the ledger
    LABEL, WHAT what the page shows
    COUNTRIES   the country codes it covers, or None for every country
    FIELD       a pattern the person's search must match (a board of one trade), or None
    REMOTE      True when it only lists work from home: then on only when they want that
    KEY         None, or {"env": [...], "get": "where to get one", "parts": ["app id", "key"]}: a free key of theirs
    HOSTS       the sites of the board: its "apply" is the board's own and never taken by a program
    read(ctx)   yields postings: {id, url, title, company, location, published, text, apply, more}
                `more` (optional) is called only for a posting worth its full text: -> (text, {apply...})

A new board is one more file and one more line in ALL."""
import datetime as dt, json, re, time, urllib.parse, urllib.request

from .. import log, vault
from ..base import HOME, Refused, criteria, fold, ledger
from ..postings import key_of, plainly_not, put, twin_of
from ..search import UA, keep_new, plain, progress
from . import efinancialcareers, jobs_ch, arbeitsagentur, arbeitnow, adzuna, himalayas

ALL = [efinancialcareers, jobs_ch, arbeitsagentur, arbeitnow, adzuna, himalayas]
BY = {f.NAME: f for f in ALL}
ALIAS = {"efc": "efinancialcareers", "jobs.ch": "jobs_ch", "jobup.ch": "jobs_ch"}
HOSTS = "|".join(re.escape(h) for f in ALL for h in f.HOSTS)          # for a pattern: an address on one of the boards
PAUSE = 0.7


def land(c):
    """{name, code} of the country they look in; written by hand it may be only CH or Switzerland"""
    x = c.get("country") or {}
    if isinstance(x, str):
        x = {"code": x} if len(x.strip()) == 2 else {"name": x}
    two = str(x.get("code") or "").strip().upper()
    return {"name": str(x.get("name") or "").strip(), "code": "GB" if two == "UK" else two}


def code(c):
    return land(c)["code"]


def wants(f, c):
    """does this board fit what they look for? (their switch aside)"""
    if f.COUNTRIES is not None and code(c) not in f.COUNTRIES:
        return False
    said = fold(" ".join([str(c.get("goal") or ""), str(c.get("location_rule") or "")] + [str(x) for x in (c.get("searches") or []) + (c.get("title_any") or [])]))
    if f.FIELD and not re.search(f.FIELD, said):
        return False
    return not f.REMOTE or bool(re.search(r"remote|home ?office|telework|t[eé]l[eé]travail|work from home|from anywhere|fully distributed", said))


def key(f):
    if not f.KEY:
        return ""
    k = vault.get(HOME, "feed-" + f.NAME)
    if k:
        return k
    parts = [__import__("os").environ.get(e, "").strip() for e in f.KEY["env"]]
    return ":".join(parts) if all(parts) else ""


def lacks_key(c):
    """the boards that would be read for them, were it not for a free key they have not got yet"""
    return [f for f in ALL if f.KEY and not key(f) and wants(f, c) and (c.get("sources") or {}).get(f.NAME) is not False]


def on(f, c):
    """is it read for them? Their switch first; else whether it fits. Never outside the countries it covers, never without its key"""
    if f.COUNTRIES is not None and code(c) not in f.COUNTRIES:
        return False
    if f.KEY and not key(f):
        return False
    said = (c.get("sources") or {}).get(f.NAME)
    return wants(f, c) if said is None else bool(said)


def state(c=None):
    """every board, for the page: the ones of their country first"""
    c = c or criteria()
    rows = [{"name": f.NAME, "label": f.LABEL, "what": f.WHAT, "covers": f.COUNTRIES is None or code(c) in f.COUNTRIES, "countries": sorted(f.COUNTRIES or []),
             "on": on(f, c), "fits": wants(f, c), "takes_key": bool(f.KEY), "has_key": bool(key(f)), "parts": (f.KEY or {}).get("parts"), "get": (f.KEY or {}).get("get")} for f in ALL]
    return sorted(rows, key=lambda r: not r["covers"])


def set_key(name, secret=None, forget=False):
    """a key the person pasted on their page (never one an agent typed): kept by vault.py, never written anywhere else"""
    f = BY.get(ALIAS.get(name, name))
    if not f or not f.KEY:
        raise Refused("that board takes no key")
    if forget:
        vault.forget(HOME, "feed-" + f.NAME)
    elif secret is not None:
        parts = [str(p).strip() for p in (secret if isinstance(secret, list) else str(secret).split(":"))]
        if len(parts) != len(f.KEY["parts"]) or not all(parts) or any(re.search(r"[\s:]", p) or not p.isascii() for p in parts):
            raise Refused(f"{f.LABEL} needs: " + " and ".join(f.KEY["parts"]))
        if not vault.put(HOME, "feed-" + f.NAME, ":".join(parts)):
            raise Refused("this computer has no place to keep a key safely: install the keyring package, or set " + " and ".join(f.KEY["env"]) + " before starting the app")
    return state()


def searches(c, query=""):
    """what is typed into the boards: the one search asked for, or theirs"""
    said = [query] if query else [s for s in c.get("searches") or [] if str(s).strip()]
    if not said:
        raise Refused("there is nothing to search for yet: say what you look for first (Profile, What you want; the field \"Typed into job boards\")")
    return said


class Ctx:
    """what a board needs to read: the person's search, polite requests, and a place for what went wrong"""
    def __init__(self, f, c, a, errors):
        self.f, self.c, self.errors = f, c, errors
        self.country = land(c)
        self.code = code(c)
        self.query = a.query or ""
        self.searches = searches(c, a.query)
        rest = getattr(a, "region", "") == "rest"
        self.places = (c.get("search_places_rest") or [""]) if rest else (c.get("search_places") or [""])
        self.days = a.days or int(c.get("max_age_days", 30))
        self.languages = c.get("languages") or []
        self.key = key(f)
        self.now = dt.datetime.now(dt.timezone.utc)

    def get(self, url, headers=None, text=False):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html" if text else "application/json", "Accept-Language": "en,de;q=0.8,fr;q=0.6", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read(8_000_000).decode("utf-8", "replace")
        finally:
            time.sleep(PAUSE)
        return raw if text else json.loads(raw)

    def age(self, stamp):
        """days since a date: an ISO date or time, or seconds since 1970"""
        try:
            if isinstance(stamp, (int, float)) or re.fullmatch(r"\d{9,11}", str(stamp or "")):
                t = dt.datetime.fromtimestamp(float(stamp), dt.timezone.utc)
            else:
                t = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
                t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
            return (self.now - t).days
        except (TypeError, ValueError, OverflowError):
            return 0

    def old(self, stamp):
        return self.age(stamp) > self.days

    def say(self, step, found):
        progress(f"{self.f.LABEL}: {step}" if step else self.f.LABEL, found)

    def failed(self, what, ex):
        log.caught(f"search {self.f.NAME}")
        self.errors.append(f"{self.f.LABEL} {what}: {str(ex)[:80]}")


def day(stamp, ctx):
    if not stamp:
        return ""
    try:
        return (ctx.now - dt.timedelta(days=ctx.age(stamp))).date().isoformat()
    except OverflowError:
        return ""


def nothing_read(c):
    """why no built-in board was read, and what would change it"""
    if land(c)["name"] and not code(c):
        return f"No built-in job board was read: the two letters of {land(c)['name']} are missing (Profile, What you want), and they say which boards cover it."
    keyless = lacks_key(c)
    if keyless:
        return " ".join(f"No built-in job board was read: {f.LABEL} covers your country and needs a free key of yours. Get one at {f.KEY['get']} and keep it under Sources." for f in keyless)
    return "No built-in job board covers your search, so nothing is read there: your own sites are what counts."


def cmd_search(a):
    """what is new on the boards that are on for this person, newest first; a posting seen before costs nothing; saved
    board by board, so that a run cut short keeps what it found"""
    c = criteria()
    searches(c, a.query)
    only = ALIAS.get(getattr(a, "source", "") or "", getattr(a, "source", "") or "")
    rows, seen, added, skipped, errors = ledger(), set(), [], 0, []
    known = {e.get("feed_id") for e in rows if e.get("feed_id")} | {e.get("efc_id") for e in rows if e.get("efc_id")}
    read = [f for f in ALL if on(f, c) and (not only or f.NAME == only)]
    for f in read:
        ctx, fresh = Ctx(f, c, a, errors), []
        try:
            for p in f.read(ctx):
                fid = str(p.get("id") or "")
                if not fid or fid in seen or fid in known or not p.get("title"):
                    continue
                seen.add(fid)
                if p.get("published") and ctx.old(p["published"]):
                    continue
                title, company, where = p["title"].strip(), (p.get("company") or "").strip() or "(company not named)", (p.get("location") or "").strip()
                more = {"feed_id": fid, "published": day(p.get("published"), ctx)}
                text, apply = p.get("text") or "", p.get("apply")
                if p.get("more") and not plainly_not(title, where, searched=True, company=company):
                    if twin_of(rows, key_of(p.get("url") or "", title, company), title, company):
                        continue
                    try:
                        text, extra = p["more"]()
                        apply = {**(apply or {}), **(extra or {})}
                    except Exception as ex:
                        ctx.failed(title[:40], ex)
                        continue
                e, new = put(rows, p.get("url") or "", title, company, where, f.NAME if f.NAME != "jobs_ch" else "jobs.ch", plain(text) if "<" in text else text, searched=True,
                             **more, **({"apply": apply} if apply else {}))
                if not new:
                    continue
                fresh.append(e)
                if e["state"] == "new":
                    added.append({"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "source": e["source"]})
                    ctx.say("", len(added))
                else:
                    skipped += 1
                if len(fresh) >= 50:
                    keep_new(fresh)
                    fresh = []
        except Exception as ex:
            ctx.failed("", ex)
        if fresh:
            keep_new(fresh)
    waiting = sum(1 for e in ledger() if e["state"] == "new")
    by = {}
    for x in added:
        by[x["source"]] = by.get(x["source"], 0) + 1
    from ..base import BOARDS, rj
    names = {f.NAME if f.NAME != "jobs_ch" else "jobs.ch": f.LABEL for f in ALL}
    return {"new": added[:60], "found": len(added), "by_source": by, "passed_over": skipped, "waiting": waiting, "read": [f.LABEL for f in read], **({"errors": errors[:5]} if errors else {}),
            "say": f"{len(added)} new postings ({', '.join(f'{n} on {names.get(k, k)}' for k, n in by.items())}), {waiting} waiting for a judgement." if added
            else ("Nothing new on " + ", ".join(f.LABEL for f in read) + "." if read else nothing_read(c)),
            **({"own_sites": [b["key"] for b in rj(BOARDS, [])], "own_sites_next": "their own job sites are read one by one: jobs.py board read NAME"} if rj(BOARDS, []) and not a.query else {}),
            **({"next": "judge them one by one: jobs.py next"} if waiting else {})}
