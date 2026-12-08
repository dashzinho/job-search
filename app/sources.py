"""Where to look, for THIS person: job boards of their country and field, and employers that hire people like them.

The agent on this computer is asked, from what it knows, for job boards and employers that fit the person's search.
What it names is only a guess until checked: each address is tried, and a site is kept only when the app can really
read openings from it (as data on the page, or through the employer's hiring system, see ats.py). A site that
exists but can only be read in a browser is kept apart: an agent with a browser can read those (SKILL.md).
Nothing is applied to, signed into or sent anywhere: public pages are read, that is all."""
import json, os, re, threading, time
from types import SimpleNamespace as NS

from . import assist as A, ats, core as C, writer as W

RULES = """A person is looking for a job. From what you know, name where openings for THEM are published. Answer with ONE JSON
object and nothing else, no code fence:

{"boards": [{"name": "...", "url": "https://..."}], "employers": [{"name": "...", "url": "https://..."}]}

boards: up to 8 job boards people in their country and field really use (national boards, boards of their sector or
  profession, public employment services). "url" is the address of a search RESULTS page there for their main kind
  of job in their place, written the way that site writes its search addresses, so that opening it shows a list.
employers: up to 20 employers in their area that hire people for this kind of work: the large ones and the
  specialised ones, of every sector they named. "url" is the employer's careers page; where you know that the
  employer's openings are on Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio or Workday,
  give that board's address instead (boards.greenhouse.io/NAME, jobs.lever.co/NAME, NAME.wd3.myworkdayjobs.com/SITE...).
Leave out LinkedIn, Indeed and Glassdoor (they cannot be read this way), every employer they ruled out, and anything
you are not fairly sure exists. Real addresses only; fewer is better than invented."""


SAY_READ = "I can read {n} places by myself from now on: {names}."
SAY_NONE = "I found no site that I can read by myself."
SAY_BROWSER = ("{n} job boards only open in a real browser ({names}): I saved them, but a search skips them unless an agent that can "
               "drive your browser reads them (Claude Code with its Chrome extension).")
SAY_EDIT = "You can add or remove any under Sources."


def try_site(name, url, kind=""):
    """can the app read openings there? -> {"name", "url", "how": "fetch" | "browser" | "", "listed": n, "ats": address}"""
    out = {"name": name, "url": url, "how": "", "listed": 0}
    try:
        fam, _ = ats.detect(url)
        if fam:
            got = ats.read(url, want=lambda t, w: False, pages=1) or []
            return {**out, "how": "fetch" if got else "", "listed": len(got), "ats": url}
        page = C.feed_text(url)
        found = C.postings_in(page, url)
        if found:
            return {**out, "how": "fetch", "listed": len(found)}
        fam, m = ats.detect(page)
        if fam and kind != "boards":          # an employer's page links to its own board; on a job board such a link is some advertiser's
            board = "https://" + m.group(0)
            got = ats.read(board, want=lambda t, w: False, pages=1) or []
            if got:
                return {**out, "how": "fetch", "listed": len(got), "ats": board}
        learnt = learn_links(page, url)
        if learnt:
            return {**out, "how": "fetch", "listed": learnt[1], "links": learnt[0]}
        return {**out, "how": "browser" if len(page) > 2000 else ""}
    except Exception:
        return out


LINK_RULES = """Below are the links of a web page that should list job openings: one per line, the address, then the words of the
link. Answer with ONE JSON object and nothing else: {"pattern": "..."}

"pattern" is a regular expression (Python, searched in the address) that matches the addresses of the SINGLE JOB
POSTINGS listed on this page, all of them, and nothing else on it (no categories, no companies, no pages of the
list, no login, no articles). Write it from what the posting addresses have in common (a path such as /job/ or
/vagas/ followed by an id). The page lists no single postings: {"pattern": ""}."""


def learn_links(page, url):
    """(pattern, how many links it matches) when the page lists postings as plain links that can each be opened and read, else None"""
    import urllib.parse
    host = urllib.parse.urlsplit(url).netloc.split(":")[0].removeprefix("www.")
    links = [(u, w) for u, w in C.links_in(page, url) if host.split(".")[-2] in urllib.parse.urlsplit(u).netloc][:400]
    if len(links) < 5:
        return None
    try:
        pattern = str(A.answer_json(LINK_RULES + "\n\nTHE PAGE: " + url + "\n\n" + "\n".join(f"{u}  |  {w}" for u, w in links)).get("pattern") or "")
        if not pattern or len(pattern) > 200:
            return None
        hits = [(u, w) for u, w in links if re.search(pattern, u)]
    except (C.Refused, re.error):
        return None
    if not 3 <= len(hits) <= 250:
        return None
    good = 0
    for u, w in hits[:2]:                       # two of them, opened: is there a posting to read?
        try:
            p = C.posting_of(C.feed_text(u), u, w)
            good += bool(p["title"] and len(p["text"]) >= 300)
            time.sleep(0.4)
        except Exception:
            pass
    return (pattern, len(hits)) if good == 2 else None


def suggest(note=lambda **k: None, lock=None):
    c, f = C.criteria(), C.facts()
    if not c.get("goal"):
        raise C.Refused("say what you are looking for first")
    about = {"what they look for": c.get("goal"), "country": c.get("country"), "places": c.get("places"), "searches": (c.get("searches") or [])[:12],
             "employers ruled out": c.get("not_companies"), "their jobs so far": [f"{r.get('title')} at {x.get('employer')}" for x in f.get("experience") or [] for r in x.get("roles") or []][:6]}
    note(step="thinking of job boards and employers that fit you")
    d = A.answer_json(RULES + "\n\nTHE PERSON:\n" + json.dumps(about, ensure_ascii=False, indent=1))
    have = {b["url"].rstrip("/").lower() for b in C.rj(C.BOARDS, [])} | {C.slug_of(b["name"]) for b in C.rj(C.BOARDS, [])}
    named, seen = [], set()
    for kind in ("boards", "employers"):
        for x in d.get(kind) or []:
            if isinstance(x, dict) and re.match(r"https?://[^\s/]+\.[^\s]+$", str(x.get("url") or "")) and str(x.get("name") or "").strip():
                name, url = " ".join(str(x["name"]).split())[:60], str(x["url"]).strip()
                if re.search(r"linkedin\.|indeed\.|glassdoor\.", url) or url.rstrip("/").lower() in have or C.slug_of(name) in have or C.slug_of(name) in seen:
                    continue
                if any(C.fold(n) in C.fold(name) for n in c.get("not_companies") or []):
                    continue
                seen.add(C.slug_of(name))
                named.append((kind, name, url))
    read, browser, dead = [], [], []
    for i, (kind, name, url) in enumerate(named[:28]):
        note(step=f"trying {name} ({i + 1} of {min(len(named), 28)})")
        r = {**try_site(name, url, kind), "kind": kind}
        (read if r["how"] == "fetch" else browser if r["how"] == "browser" else dead).append(r)

    def keep():
        rows = C.rj(C.BOARDS, [])
        for r in read:
            if not any(b["key"] == C.slug_of(r["name"]) for b in rows):
                rows.append({"key": C.slug_of(r["name"]), "name": r["name"], "url": r["url"], "how": "fetch", "added": time.strftime("%Y-%m-%d"), "suggested": True,
                             **({"ats": r["ats"]} if r.get("ats") else {}), **({"links": r["links"]} if r.get("links") else {}), **({"employer": True} if r["kind"] == "employers" else {})})
        for r in [x for x in browser if x["kind"] == "boards"][:6]:        # job boards that only open in a browser: kept for their agent to read
            if not any(b["key"] == C.slug_of(r["name"]) for b in rows):
                rows.append({"key": C.slug_of(r["name"]), "name": r["name"], "url": r["url"], "how": "browser", "added": time.strftime("%Y-%m-%d"), "suggested": True})
        C.cmd_setup(None)
        C.wj(C.BOARDS, rows)
    kept = [r["name"] for r in browser if r["kind"] == "boards"][:6]
    if read or kept:
        if lock:
            with lock:
                keep()
        else:
            keep()
    if not C.rj(C.BOARDS, []):                      # nothing the app can read by itself: the built-in boards and their agent do the looking
        cr = C.rj(C.prof("criteria.json"), {})
        cr["no_own_sites"] = True
        C.wj(C.prof("criteria.json"), cr)
    out = {"added": [{"name": r["name"], "listed": r["listed"], "kind": r["kind"]} for r in read], "browser": [{"name": r["name"], "url": r["url"]} for r in browser],
           "not_found": [r["name"] for r in dead], "made": int(time.time())}
    out["parts"] = ([[SAY_READ, {"n": len(read), "names": ", ".join(r["name"] for r in read[:12]) + ("…" if len(read) > 12 else "")}]] if read else [[SAY_NONE, {}]]) \
        + ([[SAY_BROWSER, {"n": len(kept), "names": ", ".join(kept)}]] if kept else []) + [[SAY_EDIT, {}]]
    out["say"] = " ".join(t.format(**v) for t, v in out["parts"])
    C.wj(os.path.join(A.PROPOSALS, "sources.json"), out)
    return out


def start(lock=None):
    if (W.STATE.get("sources") or {}).get("running"):
        raise C.Refused("it is looking already")
    if not W.agent()[1]:
        raise C.Refused("no agent on this computer to ask: add your sites by hand under Sources")
    W.STATE["sources"] = {"running": True, "step": "starting", "error": "", "done": 0, "started": int(time.time())}

    def work():
        try:
            suggest(note=lambda **k: W.STATE["sources"].update(k), lock=lock)
        except Exception as ex:
            W.STATE["sources"]["error"] = str(ex)[:300]
        finally:
            W.STATE["sources"].update({"running": False, "step": "", "done": int(time.time())})
    threading.Thread(target=work, daemon=True).start()
    return {"started": True}


def last():
    return C.rj(os.path.join(A.PROPOSALS, "sources.json"), None)
