"""One round, from found to sent, and when the next is due. The boards, the model and the browser are stand-ins."""
import datetime as dt, json, os, subprocess, sys, tempfile, threading, time, unittest

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import ai, autopilot as P, autostart, core as C, feeds, flow as F, resolve, rounds as R, server as S, store, work, writer as W      # noqa: E402

CRITERIA = {"goal": "planning", "min_fit": 70, "rubric": [{"key": "work", "name": "The work", "weight": 100, "guide": ""}], "folder": os.path.join(C.HOME, "applications")}


class Round(unittest.TestCase):
    def setUp(self):
        for f in (C.LEDGER, C.LEDGER + "-wal", C.LEDGER + "-shm", R.ROUNDS, R.SETTINGS, C.RULE, P.TRIED):
            if os.path.isfile(f):
                os.remove(f)
        C.wj(C.prof("criteria.json"), CRITERIA)
        C.wj(C.prof("facts.json"), {"name": "Robin Example", "experience": [{"title": "Planner"}]})
        self.kept = [(o, n, getattr(o, n)) for o, n in ((F, "look"), (F, "judge_new"), (ai, "ready"), (W, "write"), (resolve, "run"), (P, "check"), (P, "one"), (time, "sleep"))]
        self.wrote, self.sent = [], []
        ai.ready = lambda: True
        resolve.run = lambda note=None: {"found": []}
        P.check = lambda limit=8, again_days=0: {"postings": []}
        F.look = self.look
        F.judge_new = self.judge
        W.write = self.write
        P.one = self.one

    def tearDown(self):
        for o, n, v in self.kept:
            setattr(o, n, v)

    def look(self, note=None, **k):
        C.save_ledger([store.Row({"id": f"{i:012x}", "state": "new", "title": f"Planner {i}", "company": f"Firm{i}", "location": "Bern", "url": u, "found": i})
                       for i, u in ((1, "https://careers.firm1.example/1"), (2, "https://www.linkedin.com/jobs/2"), (3, "https://careers.firm3.example/3"))])
        return {"found": 3, "errors": [], "say": "3 new."}

    def judge(self, lock=None, note=None, limit=0):
        rows = C.ledger()
        for e in rows:
            e.update({"state": "fit", "fit": 95 if "linkedin" in e["url"] else 80})
        C.save_ledger(rows)
        return {"judged": 3, "fits": 3, "failed": 0, "say": "3 scored."}

    def write(self, pid, lock=None, note=None):
        self.wrote.append(pid)
        rows, e = C.find(pid)
        if e["company"] == "Firm3":
            return {"ok": False, "refused": ["'SAP' is not in the facts"]}
        e.update({"state": "ready", **self.files()})
        C.save_ledger(rows)
        return {"id": pid}

    def files(self):
        out = {k: os.path.join(C.HOME, k + ".pdf") for k in ("cv", "letter")}
        for f in out.values():
            with open(f, "wb") as h:
                h.write(b"%PDF-1.4")
        return {**out, "folder": C.HOME}

    def one(self, pid, **k):
        self.sent.append(pid)
        rows, e = C.find(pid)
        C.mark_applied(e, "rule", "Thank you for applying")
        C.save_ledger(rows)
        return {"id": pid, "title": e["title"], "company": e["company"], "result": "sent"}

    def test_from_found_to_sent(self):
        C.rule_here(3, 7)
        r = R.go()
        self.assertEqual((r["found"], r["fits"], len(r["written"]), len(r["not_written"])), (3, 3, 2, 1))
        self.assertEqual(self.wrote[-1], f"{2:012x}")                  # the board's one last, though it fits best: the app cannot apply to it
        self.assertEqual(self.sent, [f"{1:012x}"])                     # and it is not sent
        self.assertIn("Applied to Firm1.", r["say"])
        self.assertEqual(r["trouble"], [])
        self.assertEqual(R.last()["say"], r["say"])
        # the next round: what was refused is not written again until their facts change
        self.wrote.clear()
        F.look = lambda **k: {"found": 0, "errors": [], "say": ""}
        R.go()
        self.assertEqual(self.wrote, [])
        soon = time.time() + 5
        os.utime(C.prof("facts.json"), (soon, soon))
        R.go()
        self.assertEqual(self.wrote, [f"{3:012x}"])

    def test_without_a_rule_nothing_is_sent(self):
        r = R.go()
        self.assertEqual(self.sent, [])
        self.assertEqual(len(r["written"]), 2)

    def test_one_step_that_breaks_does_not_stop_the_rest(self):
        self.look()
        F.look = lambda **k: 1 / 0
        r = R.go()
        self.assertEqual(len(r["written"]), 2)
        self.assertIn("look broke", r["trouble"][0])
        self.assertIn("Not done: look broke", r["say"])

    def test_what_it_says_is_not_cut_in_the_middle(self):
        self.look(); self.judge()
        whys = ["the site asks who is there (a human check) before the form: that step is yours", "the site wants a sign-in or an account before the form",
                "the form asks what only you can answer: " + "how many hours of supervised practice you have on a ward like this one, and where; " * 4]
        for i, why in enumerate(whys, 1):
            rows, e = C.find(f"{i:012x}")
            e.update({"state": "needs_him", "url": f"https://careers.firm{i}.example/{i}", **self.files(), "auto": {"at": "2026-01-01 10:00", "result": "needs_him", "why": why}})
            C.save_ledger(rows)
        F.look = lambda **k: (_ for _ in ()).throw(C.Refused("the boards could not be asked: " + "this computer is not online, or the line is slow; " * 3 + "try again later."))
        say = R.go()["say"]
        self.assertIn("(the site asks who is there (a human check) before the form: open it, and that step is yours in the window)", say)
        self.assertIn("(the site wants a sign-in or an account before the form: open it, and that step is yours in the window)", say)
        self.assertRegex(say, r"Firm3 \(the form asks .* how many hours of…\)")
        self.assertIn("slow; try again later.", say)
        self.assertNotIn("..", say)
        self.assertNotIn(": )", say)

    def test_a_page_that_did_not_open_is_no_form(self):
        self.look(); self.judge()
        e = {**C.find(f"{1:012x}")[1], **self.files(), "state": "ready", "auto": {"at": "2026-01-01 10:00", "result": "failed", "why": "the page did not open: no such address"}}
        self.assertEqual(P.stage_of(e), ("to_check", "the page did not open: no such address"))
        e["auto"]["why"] = "no button to go on"
        self.assertEqual(P.stage_of(e)[1], "its form was not understood: no button to go on")

    def test_a_round_that_can_look_nowhere_says_so(self):
        F.look = next(v for o, n, v in self.kept if n == "look")
        C.wj(C.prof("criteria.json"), {**CRITERIA, "searches": ["plumber"], "country": {"name": "United Kingdom", "code": "GB"}})
        kept, feeds.key = feeds.key, lambda f: ""
        try:
            say = R.go()["say"]
        finally:
            feeds.key = kept
        self.assertIn("Adzuna covers your country and needs a free key", say)
        self.assertNotIn("0 new postings", say)
        self.assertIn("2 fits among those you had.", R.tell({"look": {"found": 0, "nowhere": "No board."}, "judge": {"fits": 2}}, [], {"counts": {"go": 0}}, []))

    def test_a_refused_document_says_where_the_reason_is(self):
        self.look(); self.judge()
        W.write = lambda pid, lock=None, note=None: {"ok": False, "refused": ["'Kubernetes' is not in the facts of this person"] * 30}
        self.assertIn("3 could not be written from your facts: open them under Jobs to see why.", R.go()["say"])
        self.assertRegex(C.find(f"{1:012x}")[1]["write_failed"]["why"], r"(is|not|in|the|facts|of|this|person|'Kubernetes')…$")

    def test_only_so_many_documents(self):
        C.wj(C.prof("criteria.json"), {**CRITERIA, "auto": {"documents": 1}})
        r = R.go()
        self.assertEqual((len(self.wrote), r["documents_left"]), (1, 2))

    def test_a_form_that_waits_for_them_is_not_opened_again(self):
        self.look(); self.judge()
        rows, e = C.find(f"{1:012x}")
        e.update({"state": "ready", **self.files(), "auto": {"at": "2026-01-01 10:00", "result": "failed", "why": "not understood"}})
        C.save_ledger(rows)
        C.rule_here(3, 7)
        self.assertEqual(P.queue(5)["ran"], [])
        rows, e = C.find(f"{1:012x}")                                  # looked at again since, and understood: it goes
        e.update({"form_checked": "2026-01-03", "auto": {"at": "2026-01-03 10:00", "result": "checked"}})
        C.save_ledger(rows)
        self.assertEqual(len(P.queue(5)["ran"]), 1)

    def test_only_one_on_this_computer(self):
        code = "import sys; sys.path.insert(0, sys.argv[1])\nfrom app import rounds as R, core as C\ntry:\n    with R.alone(): print('mine')\nexcept C.Refused: print('refused')"
        run = lambda: subprocess.run([sys.executable, "-c", code, ROOT], capture_output=True, text=True, env={**os.environ, "JOBS_HOME": C.HOME}).stdout.strip()
        with R.alone():
            self.assertEqual(run(), "refused")                         # another program
            with self.assertRaises(C.Refused):                         # and this one
                with R.alone():
                    pass
        self.assertEqual(run(), "mine")

    def test_when_the_next_is_due(self):
        day = dt.datetime(2026, 12, 21)
        at = lambda h, m=0, d=0: (day + dt.timedelta(days=d, hours=h, minutes=m)).timestamp()
        self.assertFalse(R.due(at(12)))                                # never unless they said so
        R.set_daily("7:30")
        s = C.rj(R.SETTINGS, {}); s["daily"]["since"] = at(9, d=-1); C.wj(R.SETTINGS, s)
        self.assertFalse(R.due(at(12, d=-1)))                          # set at nine: not that same morning
        self.assertFalse(R.due(at(7, 29)))
        self.assertTrue(R.due(at(7, 30)))
        self.assertTrue(R.due(at(15)))                                 # the computer was off
        C.wj(R.ROUNDS, [{"began": at(2, 30)}])                         # one ran in the night: that was today's
        self.assertFalse(R.due(at(8)))
        self.assertTrue(R.due(at(7, 30, d=1)))
        C.wj(R.ROUNDS, [{"began": at(7, 31)}])                         # begun and cut off: not a second time today
        self.assertFalse(R.due(at(8)))
        for bad in ("25:00", "soon", "7"):
            with self.assertRaises(C.Refused):
                R.set_daily(bad)
        R.set_daily("off")
        self.assertIsNone(R.daily())

    def test_the_running_app_starts_it_once(self):
        F.look = lambda **k: {"found": 0, "errors": [], "say": ""}
        now = dt.datetime.now()
        C.wj(R.SETTINGS, {"daily": {"at": now.strftime("%H:%M"), "since": 1}})
        stop = threading.Event()
        t = threading.Thread(target=S.every_day, args=(stop, 0.05))
        t.start()
        time.sleep(1.5)
        stop.set(); t.join()
        while work.running("auto"):
            time.sleep(0.05)
        self.assertEqual([r["by"] for r in R.rounds()], ["the daily round"])
        self.assertEqual(S.summary()["round"]["say"], R.last()["say"])


class WithTheComputer(unittest.TestCase):
    def test_the_file_for_each_system(self):
        path, text, enc = autostart.place("win32", "/home/x", "/roaming")
        self.assertTrue(path.endswith("job-search-app.vbs") and "Startup" in path)
        self.assertIn('""' + os.path.join(ROOT, "jobs.py") + '"" app --no-open", 0', text)
        path, text, enc = autostart.place("darwin", "/Users/x")
        import plistlib
        self.assertEqual(plistlib.loads(text.encode())["ProgramArguments"][1:], [os.path.join(ROOT, "jobs.py"), "serve", "--no-open"])
        path, text, enc = autostart.place("linux", "/home/x")
        self.assertIn("serve --no-open", text)

    def test_on_and_off(self):
        d = tempfile.mkdtemp()
        kept = autostart.place
        autostart.place = lambda: (os.path.join(d, "deep", "x.vbs"), "text é", "utf-16")
        try:
            self.assertTrue(autostart.switch(True)["autostart"])
            self.assertFalse(autostart.switch(False)["autostart"])
            self.assertFalse(autostart.switch(False)["autostart"])
        finally:
            autostart.place = kept


if __name__ == "__main__":
    unittest.main()
