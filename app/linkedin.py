"""LinkedIn for a job search, in the person's OWN browser (your browser tool), where they are signed in: python jobs.py linkedin <command>.

Chrome does not let a program drive his everyday profile from outside, so the pages are driven by you with the Chrome
tools and this file gives you what to run and takes what comes back:

  plan [--query Q]     the search addresses of this run, in order, and the steps
  script               the script to run on each search page (javascript tool): it reads the list, opens the postings
                       whose title could be for him, and keeps them in the browser
  save                 the script to run once at the end: writes what was kept to his Downloads folder
  take                 reads that file into the ledger and deletes it

Only while the person has it switched on (Sources, on the page; off for somebody new): LinkedIn's rules forbid it.
Read only. Nothing here applies, saves a job, messages, connects or reacts. One run
a day at most, the pauses stay in, and when the page script answers STOP (LinkedIn asks who is there) the run is over
and he is told. Never try to get past a check."""
import argparse, glob, json, os, re, time, urllib.parse

import sys

from . import core as J

DIR = os.path.dirname(os.path.abspath(__file__))
LAST = J.data("linkedin.json")
PER_PAGE, PER_RUN, SEARCHES_A_RUN = 6, 25, 10


def js(name, cfg=None):
    s = open(os.path.join(DIR, name), encoding="utf-8").read()
    s = re.sub(r"(?m)^\s*//.*\n", "", s)
    s = re.sub(r"\s+// [^\n']*\n", "\n", s)
    return "await " + (s.strip().replace("(CFG)", "(" + json.dumps(cfg, ensure_ascii=False) + ")") if cfg is not None else s.strip())


def allowed():
    if not J.reads_linkedin():
        raise J.Refused("reading LinkedIn is switched off. Its rules forbid programs that read its pages, an AI in their own browser included, and it can restrict or close an account for it: only the person switches it on, in the app under Sources. "
                        "A posting they found there themselves can always be added by its text")


def cmd_plan(a):
    allowed()
    c = J.criteria()
    last = J.rj(LAST, {})
    if not a.force and time.time() - last.get("ran", 0) < 20 * 3600:
        return {"ok": False, "wait": True, "say": "LinkedIn was searched less than a day ago; once a day is the limit that keeps his account safe."}
    searches = [a.query] if a.query else (c.get("linkedin_searches") or c.get("searches", []))
    days = int(c.get("max_age_days", 30))
    places = c.get("linkedin_places") or [(c.get("country") or {}).get("name") or "Switzerland"]
    turn = int(last.get("turn", 0))           # each run takes the next searches of the list, so every place and search gets its day
    pairs = [(q, place) for q in searches for place in places]
    pairs = (pairs[turn % len(pairs):] + pairs[:turn % len(pairs)]) if pairs and not a.query else pairs
    urls = []
    for q, place in pairs:   # the place goes into the words: LinkedIn's search reads it from there and ignores its location field
        urls.append("https://www.linkedin.com/jobs/search/?" + urllib.parse.urlencode({"keywords": f"{q} in {place}", "f_TPR": f"r{days * 86400}", "sortBy": "DD"}, quote_via=urllib.parse.quote))
    urls = urls[:SEARCHES_A_RUN]
    J.wj(LAST, {**last, "ran": int(time.time()), "turn": turn + (0 if a.query else len(urls))})
    return {"searches": urls, "steps": [
        "1. `jobs.py linkedin script` once: keep its text, it is the same for every page.",
        "2. One tab of your browser tool. For each address in order: navigate there, wait for the list, run the script in the page (it takes up to a minute: it opens postings one by one with pauses), read its one line.",
        "3. STOP in the answer: end the run, tell him LinkedIn wants him. CEILING REACHED: go to step 4.",
        "4. `jobs.py linkedin save`: run that script once in the same tab. Then `jobs.py linkedin take`.",
        "5. Close the tab. Judge what is new with `jobs.py next`."]}


def cmd_script(a):
    allowed()
    c = J.criteria()
    return {"javascript": js("linkedin_page.js", {"not": c.get("not", []), "notco": c.get("not_companies", []), "any": c.get("title_any", []), "max": PER_PAGE, "run": PER_RUN})}


def cmd_save(a):
    return {"javascript": js("linkedin_save.js"), "then": "jobs.py linkedin take"}


def cmd_take(a):
    files = [f for f in glob.glob(os.path.join(os.path.expanduser(a.folder or "~/Downloads"), "jobs-linkedin*.json")) if time.time() - os.path.getmtime(f) < 6 * 3600]
    if not files:
        raise J.Refused("no jobs-linkedin.json in his Downloads folder: run the save script in the LinkedIn tab first (Chrome may ask him once to allow the download)")
    rows, added, skipped = J.ledger(), [], 0
    for f in sorted(files, key=os.path.getmtime):
        for j in J.rj(f, []):
            jid = re.sub(r"\D", "", str(j.get("id") or ""))
            if not jid or not j.get("title") or len(j.get("text") or "") < 200:
                continue
            url = f"https://www.linkedin.com/jobs/view/{jid}/"
            easy = bool(j.get("easy"))
            e, new = J.put(rows, url, j["title"], j.get("company") or "(company not named)", j.get("location") or "", "linkedin", j["text"], searched=True, linkedin_id=jid,
                           apply={"method": "linkedin_easy_apply" if easy else "external", "url": url, "questions": []})
            if new and e["state"] == "new":
                added.append({"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "easy_apply": easy})
            else:
                skipped += 1
    J.save_ledger(rows)
    for f in files:
        os.remove(f)
    waiting = sum(1 for e in rows if e["state"] == "new")
    return {"new": added, "found": len(added), "already_or_passed": skipped, "waiting": waiting,
            "say": f"{len(added)} new postings on LinkedIn, {waiting} waiting for a judgement." if added else "Nothing new on LinkedIn.",
            **({"next": "judge them one by one: jobs.py next"} if waiting else {})}


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="jobs.py linkedin")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan"); p.add_argument("--query", default=""); p.add_argument("--force", action="store_true")
    sub.add_parser("script"); sub.add_parser("save")
    p = sub.add_parser("take"); p.add_argument("--folder", default="")
    a = ap.parse_args()
    try:
        res = globals()["cmd_" + a.cmd](a) if a.cmd else {"commands": __doc__}
        print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    except J.Refused as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))


