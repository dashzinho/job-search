"""Job search: one entry for everything.

    python jobs.py app                   open the app in your browser (starts it in the background when it is not running)
    python jobs.py serve                 run the app in this window (http://127.0.0.1:8770); --port N, --no-open
    python jobs.py <command> [args]      the same things from a command line, one line of JSON each (python jobs.py for the list)
    python jobs.py write ID              the app writes the CV and the letter for one fit itself (with Claude Code or Codex on this computer)
    python jobs.py material add FILE | remove NAME | list    your documents: a CV, letters, notes about you
    python jobs.py draft profile | draft criteria "what you want" | accept profile | accept criteria    the profile drafted from them
    python jobs.py ai                    which AI writes, and what there is to choose
    python jobs.py boards                the built-in job boards: which are read for you
    python jobs.py version               is there a newer version? (--now asks at once)
    python jobs.py auto ID | check | queue | status   an application form filled by itself (and sent, when your yes holds)
    python jobs.py linkedin <command>    the LinkedIn helper (plan, script, save, take)
    python jobs.py import FILE.json      take in the postings of an older ledger kept as one JSON file

Your data (postings, profile, accounts) is in .job-search in your user folder unless JOBS_HOME says otherwise."""
import json, os, subprocess, sys, time, urllib.request, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def running(core):
    """the address of the app when it answers, else None"""
    url = core.rj(core.data("server.json"), {}).get("url")
    if not url:
        return None
    try:
        from app import server
        with urllib.request.urlopen(urllib.request.Request(url + "api/ping", headers={"X-Jobs-Token": server.token()}), timeout=2) as r:       # this app, on this data (not another copy on the same port)
            return url if os.path.normcase(json.loads(r.read()).get("home") or "") == os.path.normcase(core.HOME) else None
    except Exception:
        return None


def app(argv):
    from app import core
    url = running(core)
    started = False
    if not url:
        quiet = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}     # no window, and it outlives this call
        subprocess.Popen([sys.executable, os.path.join(HERE, "jobs.py"), "serve", "--no-open"], cwd=HERE, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet)
        for _ in range(40):
            time.sleep(0.25)
            url = running(core)
            if url:
                break
        started = True
    if not url:
        print(json.dumps({"ok": False, "error": "the app did not start: run `python jobs.py serve` to see why"}))
        sys.exit(1)
    if "--no-open" not in argv:
        from app import server
        webbrowser.open(url + "?t=" + server.token())             # the page keeps the key as a cookie, and the address drops it
    print(json.dumps({"ok": True, "url": url, "started": started, "say": "The job search app is open." if "--no-open" not in argv else "The job search app is running."}))


def take_in(path):
    from app import core, store
    if not os.path.isfile(path):
        print(json.dumps({"ok": False, "error": f"there is no file {path}"}, ensure_ascii=True))
        sys.exit(1)
    try:
        rows = json.load(open(path, encoding="utf-8-sig"))
    except ValueError:
        print(json.dumps({"ok": False, "error": f"{path} is not a ledger: import takes the JSON file of an older version, a CV goes in with `material add`"}))
        sys.exit(1)
    rows = [e for e in rows if isinstance(e, dict) and e.get("id") and e.get("state")]
    core.ledger()                                   # what is here already, so only what differs is written
    n = store.save(core.LEDGER, rows)
    print(json.dumps({"ok": True, "read": len(rows), "written": n, "say": f"{n} postings taken in or brought up to date."}))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "serve":
        from app import server
        server.main(sys.argv[2:])
    elif what == "app":
        app(sys.argv[2:])
    elif what == "import" and len(sys.argv) > 2:
        take_in(sys.argv[2])
    elif what == "write" and len(sys.argv) > 2:
        from app import core, writer
        try:
            res = writer.write(sys.argv[2], note=lambda **k: print("  " + k.get("step", ""), file=sys.stderr, flush=True))
        except core.Refused as ex:
            res = {"ok": False, "error": str(ex)}
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    elif what in ("material", "draft", "accept"):
        from app import assist
        assist.main(sys.argv[1:])
    elif what == "ai":
        from app import ai, core
        try:
            res = ai.cmd(sys.argv[2:])
        except core.Refused as ex:
            res = {"ok": False, "error": str(ex)}
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    elif what == "version":
        from app import update
        print(json.dumps(update.check(now="--now" in sys.argv), ensure_ascii=False))
    elif what == "boards":
        from app import feeds
        rows = feeds.state()
        print(json.dumps({"boards": rows, "say": "Read on every search: " + (", ".join(r["label"] for r in rows if r["on"]) or "none") + ". The switches and keys are the person's, under Sources."}, ensure_ascii=False))
    elif what == "auto":
        from app import autopilot
        autopilot.main(sys.argv[2:])
    elif what == "linkedin":
        from app import linkedin
        sys.argv = ["jobs.py linkedin"] + sys.argv[2:]
        linkedin.main()
    else:
        from app import core
        core.main(__doc__)
