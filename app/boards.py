"""The person's own job sites: a saved search address each, and how its page is read."""
import datetime as dt, html, json, os, re, time

from . import log
from .base import (BOARDS, BOARD_NOTES, Refused, criteria, fold, ledger, rj, save_profile, wj)
from .postings import (key_of, plainly_not, put, twin_of)
from .checks import (words)
from .search import (feed_text, keep_new, plain)


slug_of = lambda name: re.sub(r"[^a-z0-9.-]+", "-", fold(name)).strip("-")[:40]


def board_of(name):
    rows = rj(BOARDS, [])
    hit = [b for b in rows if b["key"] == slug_of(name)] or [b for b in rows if slug_of(name) in b["key"]]
    if len(hit) != 1:
        raise Refused(f"no job site {name!r} is saved" if not hit else f"{name!r} fits several saved sites" + ": " + ", ".join(b["key"] for b in rows))
    return rows, hit[0]


def board_notes(key):
    try:
        return open(os.path.join(BOARD_NOTES, key + ".md"), encoding="utf-8").read()
    except OSError:
        return ""


def postings_in(page, base):
    """the job postings a page carries as data (schema.org JobPosting, the way search engines are told about them)"""
    import urllib.parse
    found = []

    def walk(x):
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            kind = x.get("@type")
            if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
                org = x.get("hiringOrganization")
                loc = x.get("jobLocation")
                loc = loc[0] if isinstance(loc, list) and loc else loc
                adr = (loc or {}).get("address") if isinstance(loc, dict) else None
                where = ", ".join(str(adr.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry") if isinstance(adr, dict) and isinstance(adr.get(k), str)) if adr else ""
                found.append({"title": plain(x.get("title") or x.get("name")), "company": plain(org.get("name") if isinstance(org, dict) else org) or "",
                              "location": where, "url": urllib.parse.urljoin(base, str(x.get("url") or "")) if x.get("url") else "", "text": plain(x.get("description")),
                              "published": str(x.get("datePosted") or "")[:10]})
            for v in x.values():
                walk(v)
    for block in re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page):
        try:
            walk(json.loads(html.unescape(block.strip())))
        except ValueError:
            pass
    return [p for p in found if p["title"]]


def links_in(page, base):
    """[(address, words of the link)] of a page, each address once, the longest words kept"""
    import urllib.parse
    out = {}
    for m in re.finditer(r"""(?is)<a\b[^>]*?href\s*=\s*["']([^"'#]+)["'][^>]*>(.*?)</a>""", page):
        href = urllib.parse.urljoin(base, html.unescape(m.group(1).strip()))
        if not href.startswith("http"):
            continue
        words = " ".join(plain(m.group(2)).split())[:140]
        if len(words) > len(out.get(href, "")) or href not in out:
            out[href] = words
    return list(out.items())


def posting_of(page, url, words=""):
    """the one posting a page is about: as data when the page carries it, else its heading and its text"""
    found = postings_in(page, url)
    if found:
        p = max(found, key=lambda x: len(x["text"]))
        return {**p, "url": p["url"] or url}
    h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    title = " ".join(plain(h1.group(1)).split()) if h1 else ""
    body = re.search(r"(?is)<(main|article)\b.*?</\1>", page)
    text = plain(body.group(0) if body else re.sub(r"(?is)<(header|footer|nav)\b.*?</\1>", " ", page))
    return {"title": title or words, "company": "", "location": "", "url": url, "text": text[:12000], "published": ""}


LINKS_A_READ = 25       # postings opened one by one in a read of a site learnt by its links


def in_reach(title, location, company=""):
    """an opening on an employer's own board (every country, every kind of job): worth a look for this person?"""
    if plainly_not(title, location, searched=True, company=company):
        return False
    c = criteria()
    places = [fold(p) for p in c.get("places", []) + c.get("also_ok", [])]
    return not (location and places and not any(p in fold(location) for p in places))


def site_postings(b):
    """(postings, how many the site lists) of one saved site, read as data; (None, why) when it cannot be read that way.
    An employer's own board (see ats.py) lists every opening it has: only those in reach are kept."""
    from . import ats
    try:
        if b.get("links"):               # a list page learnt by the shape of its posting links (sources.py): each new one is opened
            known = {e.get("url") for e in ledger()}
            hits = [(u, w) for u, w in links_in(feed_text(b["url"]), b["url"]) if re.search(b["links"], u)]
            out = []
            for u, w in hits:
                if u in known or len(out) >= LINKS_A_READ or (len(w) >= 8 and plainly_not(w, "", searched=True)):
                    continue
                try:
                    p = posting_of(feed_text(u), u, w)
                    time.sleep(0.5)
                except Exception:
                    log.caught("boards site_postings")
                    continue
                if p["title"] and len(p["text"]) >= 200:
                    out.append({**p, "url": u, "company": p["company"] or (b["name"] if b.get("employer") else "")})
            return out, len(hits)
        fam, _ = ats.detect(b.get("ats") or b["url"])
        if fam and not b.get("ats"):
            b["ats"] = b["url"]
        if not fam:
            page = feed_text(b["url"])
            found = postings_in(page, b["url"])
            if found:
                return found, len(found)
            fam, m = ats.detect(page)            # a careers page that shows the board of a hiring system
            if fam:
                b["ats"] = "https://" + m.group(0)
        if not fam:
            return [], 0
        every = ats.read(b.get("ats") or b["url"], want=lambda t, where: in_reach(t, where, b["name"]), company=b["name"]) or []
        return [p for p in every if in_reach(p["title"], p["location"], p["company"] or b["name"])], len(every)
    except Exception as ex:
        log.caught("boards site_postings")
        return None, f"the site could not be read plainly ({str(ex)[:80]})"


def take_in(found, source):
    """postings found on a site, into the ledger: the same filters and the same check for one seen before as any search"""
    rows, fresh, added, skipped, thin = ledger(), [], [], 0, []
    for p in found if isinstance(found, list) else []:
        title, company = str(p.get("title") or "").strip(), str(p.get("company") or "").strip() or "(company not named)"
        if not title:
            continue
        text = str(p.get("text") or "").strip()
        e, new = put(rows, str(p.get("url") or ""), title, company, str(p.get("location") or ""), source, text, searched=True,
                     **({"published": p["published"]} if p.get("published") else {}), apply={"method": "external", "url": str(p.get("url") or ""), "questions": []})
        if not new:
            continue
        if e["state"] == "new" and len(text) < 200:      # a title alone cannot be judged: it is not kept until its text comes with it
            rows.remove(e)
            thin.append({"title": title, "company": company, "url": p.get("url")})
            continue
        fresh.append(e)
        if e["state"] == "new":
            added.append({"id": e["id"], "title": title, "company": company, "location": e["location"]})
        else:
            skipped += 1
    if fresh:
        keep_new(fresh)
    return added, skipped, thin


def cmd_board(a):
    rows = rj(BOARDS, [])
    if a.what == "list":
        return {"sites": [{**b, "notes": board_notes(b["key"]) or None} for b in rows],
                "say": f"{len(rows)} job sites of their own are saved." if rows else "No job site of their own is saved.",
                "next": "each one: jobs.py board read NAME" if rows else "jobs.py board add NAME --url \"the address of their search there, filters included\""}
    if a.what == "add":
        if not a.name or not re.match(r"https?://", a.url or ""):
            raise Refused("board add NAME --url https://... : the address of their search on that site, with its filters in it (a bookmark is exactly that)")
        key = slug_of(a.name)
        rows = [b for b in rows if b["key"] != key] + [{"key": key, "name": a.name.strip(), "url": a.url.strip(), "how": "", "added": dt.date.today().isoformat()}]
        save_profile(BOARDS, rows)
        return {"site": key, "saved": True, "next": f"jobs.py board read {key}: it tries the page by plain fetch first and says what to do when that is not enough"}
    if a.what == "remove":
        rows, b = board_of(a.name)
        save_profile(BOARDS, [x for x in rows if x is not b])
        return {"removed": b["key"]}
    rows, b = board_of(a.name)
    if a.what == "learn":
        text = open(a.file, encoding="utf-8", errors="replace").read().strip()
        if len(text) < 40:
            raise Refused("notes that short teach nothing: how the list is laid out, how to get the next page, where a posting's full text is, what tripped you")
        if re.search(r"(?i)\b(password|passwort|mot de passe)\s*[:=]\s*\S+", text):
            raise Refused("no password belongs in notes")
        os.makedirs(BOARD_NOTES, exist_ok=True)
        with open(os.path.join(BOARD_NOTES, b["key"] + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(f"<!-- {b['name']}: learnt {dt.date.today()} -->\n" + text[:6000] + "\n")
        return {"site": b["key"], "notes_saved": True}
    if a.what == "sift":
        # the titles of a list, before any posting is opened: which are worth opening (not seen before, not ruled out by the title)
        rows_l = ledger()
        listed = rj(a.file, None)
        if not isinstance(listed, list):
            raise Refused("--file is a JSON list of {title, company, location, url} as the list shows them")
        open_these, known, out = [], 0, 0
        for p in listed:
            title, company = str(p.get("title") or ""), str(p.get("company") or "")
            if not title:
                continue
            if twin_of(rows_l, key_of(str(p.get("url") or ""), title, company), title, company):
                known += 1
            elif plainly_not(title, str(p.get("location") or ""), searched=True, company=company):
                out += 1
            else:
                open_these.append(p)
        return {"open": open_these, "seen_before": known, "ruled_out_by_title": out,
                "next": f"open each of `open`, take its full text, then: jobs.py board take {b['key']} --file found.json (a JSON list of {{title, company, location, url, text}})"}
    if a.what == "take":
        found = rj(a.file, None)
        if not isinstance(found, list):
            raise Refused("--file is a JSON list of {title, company, location, url, text}")
        added, skipped, thin = take_in(found, b["name"])
        b.update({"how": b.get("how") or "browser", "read": dt.date.today().isoformat()})
        wj(BOARDS, rows)
        return {"new": added, "found": len(added), "passed_over": skipped, **({"without_text": thin, "hint": "these came without their text and were not kept: open each and send it again with its text"} if thin else {}),
                "next": "judge them: jobs.py next" if added else None}
    if a.what == "read":
        by_hand = {"how": "browser", "site": b["key"], "url": b["url"], "notes": board_notes(b["key"]) or None, "steps": [
            "1. Open the address in the person's own browser (one new tab). A sign-in wall, a CAPTCHA or a cookie wall you cannot decline: stop and say so; never sign in for them.",
            "2. Notes exist: follow them. None: read the page as text and work out how the list is laid out, how to reach the next page (two or three pages at most), where a posting's full text is.",
            f"3. Collect what the list shows as a JSON list of {{title, company, location, url}}, then: jobs.py board sift {b['key']} --file list.json. It answers which ones to open.",
            f"4. Open only those, take each one's full text, and: jobs.py board take {b['key']} --file found.json.",
            f"5. The first time, or when something changed: write what you learnt and jobs.py board learn {b['key']} --file notes.md. Close the tab.",
            "Read only: never apply, save, follow or message from here."]}
        if b.get("how") == "browser":
            return by_hand
        found, listed = site_postings(b)
        if found is None:
            return {**by_hand, "fetch": listed}
        if b.get("ats"):
            wj(BOARDS, rows)
        if not found and not b.get("ats") and not b.get("links"):
            b["how"] = "browser"
            wj(BOARDS, rows)
            return {**by_hand, "fetch": "the page does not carry its postings as data: it is read in the browser from now on"}
        added, skipped, thin = take_in(found, b["name"])
        b.update({"how": "fetch", "read": dt.date.today().isoformat()})
        wj(BOARDS, rows)
        return {"how": "fetch", "site": b["key"], "listed": listed if isinstance(listed, int) else len(found), "new": added, "found": len(added), "passed_over": skipped,
                **({"without_text": thin[:20], "hint": "the list gives these without their text: open each address and send it with its text through `board take`"} if thin else {}),
                "next": "judge them: jobs.py next" if added else None}
    raise Refused("board list | add NAME --url U | read NAME | sift NAME --file F | take NAME --file F | learn NAME --file F | remove NAME")
