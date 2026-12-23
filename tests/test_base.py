"""What everything stands on: several writers on the same postings, what a posting is, the background work, the log."""
import json, os, sqlite3, subprocess, sys, tempfile, threading, time, unittest

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import core as C, log, posting, store, work      # noqa: E402


def a_posting(n=1, **more):
    return store.Row({"id": f"{n:012x}", "state": "new", "title": f"Planner {n}", "company": "Acme", "location": "Bern", "found": n, **more})


class Store(unittest.TestCase):
    def setUp(self):
        self.db = os.path.join(tempfile.mkdtemp(prefix="jobs-db-"), "jobs.db")

    def test_two_who_change_the_same_posting_both_keep_their_change(self):
        store.save(self.db, [a_posting(note="old", needs="x")])
        a, b = store.every(self.db)[0], store.every(self.db)[0]
        a["form_answers"] = {"q": "yes"}
        a.pop("needs")
        b["note"] = "new"
        store.save(self.db, [b])
        store.save(self.db, [a])
        e = store.one(self.db, a["id"])
        self.assertEqual((e["note"], e["form_answers"]), ("new", {"q": "yes"}))
        self.assertNotIn("needs", e)
        self.assertEqual(a, e)                       # and whoever saved last holds what is really there
        self.assertEqual(store.save(self.db, [a]), 0)

    def test_sent_stays_sent(self):
        store.save(self.db, [a_posting(state="ready")])
        slow, quick = store.every(self.db)[0], store.every(self.db)[0]
        quick["state"] = "applied"
        store.save(self.db, [quick])
        slow.update({"state": "skipped", "why": "no longer open"})
        store.save(self.db, [slow])
        self.assertEqual(store.one(self.db, slow["id"])["state"], "applied")
        e = store.one(self.db, slow["id"])           # but somebody who knows it was sent may take that back
        e["state"] = "ready"
        store.save(self.db, [e])
        self.assertEqual(store.one(self.db, e["id"])["state"], "ready")

    def test_found_twice_at_once_is_kept_once(self):
        store.save(self.db, [a_posting(state="fit", fit=80)])
        store.save(self.db, [a_posting()])           # another search, which had not seen it
        self.assertEqual(store.one(self.db, a_posting()["id"])["state"], "fit")

    def test_many_at_once_lose_nothing(self):
        store.save(self.db, [a_posting(form_answers={}, form_drafts={})])
        errors = []

        def one(k):
            try:
                for i in range(15):
                    e = store.every(self.db)[0]
                    e[k] = {"n": i} if k.startswith("form") else str(i)
                    store.save(self.db, [e])
            except Exception as ex:
                errors.append(ex)
        ts = [threading.Thread(target=one, args=(k,)) for k in ("note", "why", "form_answers", "form_drafts", "needs", "proof")]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(errors, [])
        e = store.every(self.db)[0]
        self.assertEqual([e["note"], e["why"], e["needs"], e["proof"], e["form_answers"], e["form_drafts"]], ["14"] * 4 + [{"n": 14}] * 2)

    def test_a_file_from_before_and_one_from_a_newer_app(self):
        db = sqlite3.connect(self.db)                # as the app made it before it counted versions
        db.execute("CREATE TABLE postings (id TEXT PRIMARY KEY, state TEXT, fit REAL, found INTEGER, source TEXT, company TEXT, title TEXT, location TEXT, data TEXT NOT NULL, updated INTEGER)")
        e = dict(a_posting())
        db.execute("INSERT INTO postings (id, state, data) VALUES (?,?,?)", (e["id"], "new", json.dumps(e)))
        db.commit(); db.close()
        self.assertEqual(store.every(self.db), [e])
        db = sqlite3.connect(self.db)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], len(store.STEPS))
        db.execute("PRAGMA user_version = 99"); db.close()
        with self.assertRaisesRegex(RuntimeError, "newer version"):
            store.every(self.db)

    def test_part_of_an_id(self):
        store.save(self.db, [store.Row(a_posting(), id="abc100000000"), store.Row(a_posting(), id="abc200000000")])
        self.assertEqual([len(store.like(self.db, s)) for s in ("abc1", "abc", "abc200000000", "%", "zz")], [1, 2, 1, 0, 0])

    def test_a_field_nobody_knows(self):
        with self.assertRaisesRegex(AssertionError, "compnay"):
            store.save(self.db, [a_posting(compnay="Acme")])
        self.assertEqual(store.every(self.db), [])
        self.assertEqual(posting.wrong(a_posting(_how="x")), [])
        self.assertTrue(posting.wrong(a_posting(state="lost")) and posting.wrong(a_posting(fit="80")))


class Work(unittest.TestCase):
    def until_done(self, key):
        for _ in range(200):
            if not work.running(key):
                return work.STATE[key]
            time.sleep(0.02)
        self.fail("it never ended")

    def test_one_at_a_time_and_how_it_ended(self):
        go = threading.Event()
        work.start("t1", lambda note: (note(step="half way"), go.wait(5), {"say": "Done."})[-1])
        with self.assertRaisesRegex(C.Refused, "busy with that"):
            work.start("t1", lambda note: {}, busy="busy with that")
        go.set()
        s = self.until_done("t1")
        self.assertEqual((s["say"], s["error"], s["running"]), ("Done.", "", False))

    def test_only_so_many_of_a_kind(self):
        go = threading.Event()
        for k in ("w1", "w2"):
            work.start(k, lambda note: go.wait(5) and {}, kind="w", most=2)
        with self.assertRaisesRegex(C.Refused, "enough"):
            work.start("w3", lambda note: {}, kind="w", most=2, full="enough")
        go.set()
        self.until_done("w1"), self.until_done("w2")

    def test_what_breaks_is_told_and_written_down(self):
        work.start("t2", lambda note: 1 / 0)
        self.assertIn("division", self.until_done("t2")["error"])
        time.sleep(0.05)
        text = open(log.path(), encoding="utf-8").read()
        self.assertRegex(text, r"error work t2: ZeroDivisionError: .*\[work\.py:\d+\]")


class Log(unittest.TestCase):
    def test_only_the_first_line_of_an_error(self):
        try:
            raise ValueError("it broke\nfill('hunter2')")
        except ValueError:
            log.caught("a test")
        text = open(log.path(), encoding="utf-8").read()
        self.assertIn("a test: ValueError: it broke", text)
        self.assertNotIn("hunter2", text)


class Modules(unittest.TestCase):
    def test_each_stands_on_the_ones_before_it(self):
        """every part of the core loads by itself: none needs the front door, none goes round in a circle"""
        for m in ("base", "postings", "checks", "search", "boards", "ownfile", "documents", "applying", "tracking", "page"):
            r = subprocess.run([sys.executable, "-c", f"import sys, app.{m}; assert 'app.core' not in sys.modules"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, m + r.stderr)


if __name__ == "__main__":
    unittest.main()
