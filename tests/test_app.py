"""python -m unittest discover tests      (from the project folder; touches nothing in ./data)"""
import json, os, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from types import SimpleNamespace as NS
from unittest import mock

HOME = tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_STRICT"] = "1"                      # a posting with a field that app/posting.py does not know is an error here
os.environ["JOBS_HOME"] = HOME                      # before the app is imported: it reads this once
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import base, core as C, feeds, server as S, store      # noqa: E402

CRITERIA = {
    "goal": "work in supply planning", "country": "CH", "min_fit": 70,
    "rubric": [{"key": "work", "name": "The work", "weight": 60, "guide": ""}, {"key": "reach", "name": "Within reach", "weight": 40, "guide": ""}],
    "exclude": ["night shifts only"], "not": ["intern ", "ERP", "nurse"], "not_companies": ["Acme Consulting"],
    "title_any": ["planner", "buyer", "AI", "analyst"], "places": ["Bern", "Basel"],
    "regions": [{"key": "west", "name": "West", "words": ["bern", "thun"]}, {"key": "rest", "name": "Rest"}],
    "folder": os.path.join(HOME, "applications"),
}


def reset():
    for n in ("jobs.db", "jobs.db-wal", "jobs.db-shm", "accounts.json", "rule.json"):
        try:
            os.remove(C.data(n))
        except OSError:
            pass
    shutil.rmtree(C.PROFILE, ignore_errors=True)
    os.makedirs(C.PROFILE)
    C.wj(C.prof("criteria.json"), CRITERIA)
    C.wj(C.ANSWERS, {"work_permit": "", "notice_period": "3 months"})


def add(title, company="Firm One", location="Bern", url="", text="some text"):
    rows = C.ledger()
    e, new = C.put(rows, url, title, company, location, "test", text)
    C.save_ledger(rows)
    return e, new


class Store(unittest.TestCase):
    def setUp(self):
        reset()

    def test_only_what_changed_is_written(self):
        a, _ = add("Planner Analyst")
        b, _ = add("Buyer")
        rows = C.ledger()
        self.assertEqual(store.save(C.LEDGER, rows), 0)
        rows[0]["note"] = "x"
        self.assertEqual(store.save(C.LEDGER, rows), 1)

    def test_two_writers_do_not_undo_each_other(self):
        a, _ = add("Planner Analyst")
        b, _ = add("Buyer")
        mine = C.ledger()                                   # this program read both ...
        other = store.one(C.LEDGER, b["id"])                # ... then another program changed b
        other["state"] = "applied"
        db = sqlite3.connect(C.LEDGER)
        with db:
            db.execute("UPDATE postings SET data = ?, state = 'applied' WHERE id = ?", (json.dumps(other), b["id"]))
        db.close()
        next(e for e in mine if e["id"] == a["id"])["note"] = "mine"
        C.save_ledger(mine)                                 # saving a must not put the old b back
        self.assertEqual(store.one(C.LEDGER, b["id"])["state"], "applied")
        self.assertEqual(store.one(C.LEDGER, a["id"])["note"], "mine")

    def test_found_again_is_not_taken_twice(self):
        e, _ = add("Planner Analyst")
        store.add(C.LEDGER, [{**e, "state": "new", "title": "changed"}])
        self.assertEqual(store.one(C.LEDGER, e["id"])["title"], "Planner Analyst")


class Filter(unittest.TestCase):
    def setUp(self):
        reset()

    def test_short_words_match_whole_only(self):
        self.assertIsNone(C.plainly_not("International Planner Analyst", "Bern"))         # "intern " is not in International
        self.assertIsNone(C.plainly_not("Enterprise Buyer", "Bern"))                   # ERP is not in enterprise
        self.assertIn("intern", C.plainly_not("Buying Intern", "Bern"))
        self.assertIn("ERP", C.plainly_not("ERP Analyst", "Bern"))

    def test_title_must_say_something_when_searched(self):
        self.assertIsNotNone(C.plainly_not("Airline Pilot", "Bern", searched=True))     # AI is not in airline
        self.assertIsNone(C.plainly_not("AI Engineer", "Bern", searched=True))

    def test_company_and_place(self):
        self.assertIn("employer", C.plainly_not("Planner", "Bern", company="Acme Consulting AG"))
        self.assertIn("outside", C.plainly_not("Planner", "Paris"))

    def test_an_employer_is_ruled_out_by_whole_words(self):
        for name, company, out in (("EY", "EY (Ernst & Young AG)", True), ("EY", "EY-Parthenon", True), ("Bain & Company", "Bain & Company", True), ("Zürich Re", "Zurich Re AG", True),
                                   ("EY", "3rd-eyes analytics AG", False), ("EY", "Voegtlin - Meyer AG", False), ("Bain & Company", "Bain Capital", False), ("", "Any", False)):
            self.assertEqual(C.is_firm(name, company), out, (name, company))
        C.wj(C.prof("criteria.json"), {**C.criteria(), "not_companies": ["EY"]})
        self.assertIn("employer", C.plainly_not("Planner", "Bern", company="EY"))
        self.assertIsNone(C.plainly_not("Planner", "Bern", company="3rd-eyes analytics AG"))

    def test_who_pays_a_contractor_is_not_the_job(self):
        C.wj(C.prof("criteria.json"), {**C.criteria(), "not": ["payroll"]})
        self.assertIsNone(C.plainly_not("Planner 100% (Contract through our external payroll partner, 12 months)", "Bern"))
        self.assertIn("payroll", C.plainly_not("Payroll Specialist", "Bern"))
        self.assertIn("payroll", C.plainly_not("Payroll Specialist (contract through our payroll partner)", "Bern"))

    def test_same_posting_from_two_boards_is_one(self):
        a, new_a = add("Planner Analyst (80-100%)", "Firm One SA", url="https://a.example/1")
        b, new_b = add("Planner Analyst", "Firm One", url="https://b.example/9")
        self.assertTrue(new_a)
        self.assertFalse(new_b)
        self.assertEqual(a["id"], b["id"])

    def test_region(self):
        self.assertEqual(C.region_of("Thun, Switzerland"), "west")
        self.assertEqual(C.region_of("Basel"), "rest")


class Judging(unittest.TestCase):
    def setUp(self):
        reset()

    def judge(self, e, work, reach, out=""):
        return C.cmd_judge(NS(id=e["id"], fit=None, scores=f"work={work},reach={reach}", out=out, why="because of the work"))

    def test_fit_is_the_weighted_average(self):
        e, _ = add("Planner Analyst")
        r = self.judge(e, 10, 5)
        self.assertEqual(r["fit"], 80)                       # (60*10 + 40*5) / 100 * 10
        self.assertEqual(r["state"], "fit")

    def test_below_the_floor_is_passed_over(self):
        e, _ = add("Planner Analyst")
        self.assertEqual(self.judge(e, 5, 5)["state"], "skipped")

    def test_an_exclusion_wins_over_any_score(self):
        e, _ = add("Planner Analyst")
        r = self.judge(e, 10, 10, out="night shifts only")
        self.assertEqual((r["state"], r["fit"]), ("skipped", 40))

    def test_every_dimension_is_needed(self):
        e, _ = add("Planner Analyst")
        with self.assertRaises(C.Refused):
            C.cmd_judge(NS(id=e["id"], fit=None, scores="work=9", out="", why="x"))
        with self.assertRaises(C.Refused):
            self.judge(e, 11, 5)

    def test_rejudge_leaves_declined_ones_alone(self):
        a, _ = add("Planner Analyst")
        b, _ = add("Buyer")
        self.judge(a, 10, 10)
        self.judge(b, 10, 10)
        C.cmd_decline(NS(id=b["id"], why="not for me"))
        C.cmd_rejudge(NS(above=55))
        self.assertEqual(store.one(C.LEDGER, a["id"])["state"], "new")
        self.assertEqual(store.one(C.LEDGER, b["id"])["state"], "skipped")


class Sending(unittest.TestCase):
    def setUp(self):
        reset()

    def test_no_standing_rule_can_be_set_alone(self):
        """with no host program nothing can check a spoken yes, so no rule can exist"""
        if C.HOST is not None:
            self.skipTest("running under a host program")
        with self.assertRaises(C.Refused):
            C.cmd_allow(NS(what="rule", a_day=3, until="", confirm=""))
        self.assertFalse(C.rule_now())


class AfterSending(unittest.TestCase):
    def setUp(self):
        reset()

    def sent(self, days_ago=0):
        e, _ = add("Planner Analyst")
        rows, e = C.find(e["id"])
        e.update({"state": "applied", "applied_on": (C.dt.date.today() - C.dt.timedelta(days=days_ago)).isoformat()})
        C.save_ledger(rows)
        return e

    def stage(self, e, **kw):
        return C.cmd_stage(NS(id=e["id"], **{"stage": "", "event": "", "note": "", "when": "", "outcome": "", **kw}))

    def test_an_application_moves_on_and_remembers(self):
        e = self.sent()
        self.assertEqual(C.stage_of(e), "applied")
        self.stage(e, stage="interview", note="with the team lead", when="2030-01-15")
        e = C.find(e["id"])[1]
        self.assertEqual((e["stage"], e["when"], [x["what"] for x in e["history"]]), ("interview", "2030-01-15", ["applied", "interview"]))
        with self.assertRaises(C.Refused):
            self.stage(e, stage="closed")                           # how did it end?
        self.stage(e, stage="closed", outcome="rejected")
        self.assertEqual(C.find(e["id"])[1]["outcome"], "rejected")

    def test_an_application_that_was_sent_is_not_undone_by_a_click(self):
        e = self.sent()
        self.stage(e, stage="replied")
        with self.assertRaises(C.Refused):
            C.cmd_decline(NS(id=e["id"], why=""))                   # passing it over would lose the record
        rows, e = C.find(e["id"])
        with self.assertRaises(C.Refused):
            C.mark_applied(e, "by hand")                            # marking it applied again would reset it
        self.assertEqual((C.find(e["id"])[1]["state"], C.stage_of(C.find(e["id"])[1])), ("applied", "replied"))

    def test_an_interview_day_is_a_day_however_it_is_typed(self):
        e = self.sent()
        self.stage(e, stage="interview", when="15.01.2030")
        self.assertEqual(C.find(e["id"])[1]["when"], "2030-01-15")
        self.assertEqual(C.day_of("15/01/2030 14:30"), "2030-01-15 14:30")
        for bad in ("next tuesday", "31.02.2030"):
            with self.assertRaises(C.Refused):
                self.stage(e, stage="interview", when=bad)

    def test_only_what_was_sent_has_stages(self):
        e, _ = add("Buyer")
        with self.assertRaises(C.Refused):
            self.stage(e, stage="interview")

    def test_silence_calls_for_a_follow_up_until_something_happens(self):
        e = self.sent(days_ago=30)
        self.assertTrue(C.follow_up_due(C.find(e["id"])[1]))
        self.stage(e, event="followed up")
        self.assertFalse(C.follow_up_due(C.find(e["id"])[1]))
        self.assertFalse(C.follow_up_due(self.sent(days_ago=2)))


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = S.Server(("127.0.0.1", 0), S.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        reset()

    def call(self, path, method="GET", body=None, headers=None):
        h = {"X-Jobs-Token": S.token(), "Content-Type": "application/json"} if headers is None else headers
        req = urllib.request.Request(self.base + path, method=method, headers=h, data=None if method == "GET" else json.dumps(body or {}).encode())
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as ex:
            with ex:
                return ex.code, json.loads(ex.read())

    def test_a_port_in_use_is_not_shared(self):
        with self.assertRaises(OSError):
            S.Server(("127.0.0.1", self.srv.server_address[1]), S.Handler)

    def test_a_burst_of_requests_is_not_refused(self):
        with S.Server(("127.0.0.1", 0), S.Handler) as busy:                               # it listens, and has not come round to answering yet
            asked = [socket.create_connection(busy.server_address, timeout=5) for _ in range(20)]
            for s in asked:
                s.close()

    def test_the_key_is_not_replaced_while_its_file_cannot_be_read(self):
        key, real, refused = S.token(), open, [PermissionError(13, "in use")]
        with mock.patch("builtins.open", lambda *a, **k: (_ for _ in ()).throw(refused.pop()) if refused and str(a[0]) == C.data("token") else real(*a, **k)):
            self.assertEqual(S.token(), key)
        self.assertEqual(S.token(), key)

    def test_several_who_open_a_new_file_at_once_all_get_it(self):
        failed = []

        def first(path, together):
            together.wait()
            try:
                store.every(path)
            except sqlite3.Error as ex:
                failed.append(str(ex))
        for n in range(10):
            args = (C.data(f"new-{n}.db"), threading.Barrier(8))
            at_once = [threading.Thread(target=first, args=args) for _ in range(8)]
            for t in at_once:
                t.start()
            for t in at_once:
                t.join()
        self.assertEqual(failed, [])

    def test_the_first_requests_of_a_new_person_find_whole_files(self):
        shutil.rmtree(C.PROFILE, ignore_errors=True)
        real, answers = shutil.copy, []

        def slowly(a, b):
            open(b, "w").close()
            time.sleep(0.02)
            return real(a, b)
        with mock.patch.object(shutil, "copy", slowly):
            at_once = [threading.Thread(target=lambda: answers.append(self.call("/api/summary")[0])) for _ in range(6)]
            for t in at_once:
                t.start()
            for t in at_once:
                t.join()
        self.assertEqual(answers, [200] * 6)

    def test_the_page_is_served(self):
        with urllib.request.urlopen(self.base + "/", timeout=10) as r:
            self.assertIn(b"<title>Job search</title>", r.read())

    def test_a_posting_from_add_to_applied(self):
        code, r = self.call("/api/postings", "POST", {"title": "Planner Analyst", "company": "Firm One", "location": "Bern", "text": "the posting"})
        self.assertEqual((code, r["state"]), (200, "new"))
        pid = r["id"]
        self.assertEqual(self.call("/api/next")[1]["id"], pid)
        code, r = self.call(f"/api/postings/{pid}/judge", "POST", {"scores": {"work": 9, "reach": 8}, "why": "close to the work"})
        self.assertEqual((r["state"], r["fit"]), ("fit", 86))
        code, r = self.call("/api/postings?state=fit&region=west")
        self.assertEqual([p["id"] for p in r["postings"]], [pid])
        self.assertNotIn("text", r["postings"][0])
        self.assertEqual(r["postings"][0]["next"], {"key": "documents", "word": "needs its CV and letter", "questions": []})
        self.assertEqual(self.call("/api/postings?state=fit&region=rest")[1]["total"], 0)
        self.call(f"/api/postings/{pid}/note", "POST", {"note": "call them"})
        self.call(f"/api/postings/{pid}/applied", "POST", {"note": "sent on their site"})
        code, r = self.call("/api/postings/" + pid)
        self.assertEqual((r["state"], r["note"], r["text"]), ("applied", "call them", "the posting"))
        self.assertNotIn("next", r)
        self.assertEqual(self.call("/api/summary")[1]["counts"]["applied"], 1)

    def test_decline_and_restore(self):
        pid = self.call("/api/postings", "POST", {"title": "Buyer", "company": "Firm Two"})[1]["id"]
        self.assertEqual(self.call(f"/api/postings/{pid}/decline", "POST", {"why": "too far"})[1]["ok"], True)
        self.assertEqual(self.call("/api/postings/" + pid)[1]["state"], "skipped")
        self.call(f"/api/postings/{pid}/restore", "POST")
        self.assertEqual(self.call("/api/postings/" + pid)[1]["state"], "new")

    def test_i_applied_can_be_taken_back(self):
        pid = self.call("/api/postings", "POST", {"title": "Buyer", "company": "Firm Two"})[1]["id"]
        before = C.find(pid)[1]
        for state in ("new", "fit", "ready", "needs_him", "skipped"):
            rows, e = C.find(pid)
            e["state"] = state
            C.save_ledger(rows)
            self.call(f"/api/postings/{pid}/applied", "POST")
            self.call(f"/api/postings/{pid}/restore", "POST")
            self.assertEqual(C.find(pid)[1], {**before, "state": state})             # as if never sent: no day, no stage, no history

    def test_an_application_with_a_life_of_its_own_is_no_slip(self):
        pid = self.call("/api/postings", "POST", {"title": "Buyer", "company": "Firm Two"})[1]["id"]
        here = f"/api/postings/{pid}/"

        def moved_on():
            self.call(here + "applied", "POST")
            self.call(here + "stage", "POST", {"stage": "interview", "when": "2030-01-15"})

        def told_by_the_site():
            rows, e = C.find(pid)
            C.mark_applied(e, "you pressed send on the form filled for you", "Thank you for applying")
            e["auto"] = {"result": "sent"}
            C.save_ledger(rows)

        def sent_by_an_agent():
            C.cmd_applied(NS(id=pid, proof="Thank you, we received your application"))
        for sent in (moved_on, told_by_the_site, sent_by_an_agent):
            with self.subTest(sent.__name__):
                rows, e = C.find(pid)
                for k in ("history", "auto", "applied_on"):
                    e.pop(k, None)
                e["state"] = "ready"
                C.save_ledger(rows)
                sent()
                before = dict(C.find(pid)[1])
                self.assertEqual(before["state"], "applied")
                code, r = self.call(here + "restore", "POST")
                self.assertEqual(code, 400)
                self.assertIn("withdrawn", r["error"])
                self.assertEqual(C.find(pid)[1], before)

    def test_a_ruled_out_title_is_passed_over_at_once(self):
        r = self.call("/api/postings", "POST", {"title": "Nurse", "company": "Clinic"})[1]
        self.assertEqual(r["state"], "skipped")

    def test_nothing_without_the_key(self):
        for path, method in (("/api/postings", "POST"), ("/api/summary", "GET"), ("/api/ping", "GET"), ("/api/preview/cv", "GET")):
            code, r = self.call(path, method, {"title": "Buyer", "company": "X"}, headers={"Content-Type": "application/json", "Origin": self.base})
            self.assertEqual(code, 401, path)
            self.assertEqual(self.call(path, method, {}, headers={"X-Jobs-Token": "x" * 32})[0], 401, path)
        req = urllib.request.Request(self.base + "/?t=" + S.token())
        opener = urllib.request.build_opener(type("Stay", (urllib.request.HTTPRedirectHandler,), {"redirect_request": lambda *a: None}))
        try:
            opener.open(req, timeout=10)
        except urllib.error.HTTPError as ex:
            self.assertEqual((ex.code, ex.headers["Location"]), (302, "/"))
            jar = ex.headers["Set-Cookie"]
        self.assertIn("HttpOnly", jar)
        self.assertIn("SameSite=Strict", jar)
        self.assertEqual(self.call("/api/summary", headers={"Cookie": jar.split(";")[0]})[0], 200)       # the page, with its cookie
        self.assertEqual(self.call("/api/summary", headers={"Cookie": "jobs1=" + S.token().upper()})[0], 401)

    def test_another_host_name_is_refused(self):
        code, r = self.call("/api/summary", headers={"Host": "evil.example"})
        self.assertEqual(code, 403)

    def test_nothing_here_sends_or_allows(self):
        pid = self.call("/api/postings", "POST", {"title": "Buyer", "company": "Firm Two"})[1]["id"]
        for path in (f"/api/postings/{pid}/apply", f"/api/postings/{pid}/send", "/api/rule", "/api/rule/start", "/api/allow"):
            self.assertEqual(self.call(path, "POST", {"a_day": 5})[0], 404, path)
        self.assertFalse(os.path.exists(C.RULE))

    def test_profile_is_checked_before_it_is_kept(self):
        code, _ = self.call("/api/profile/criteria", "PUT", {"value": {**CRITERIA, "min_fit": 400}})
        self.assertEqual(code, 400)
        code, _ = self.call("/api/profile/criteria", "PUT", {"value": {**CRITERIA, "rubric": [{"name": "no key"}]}})
        self.assertEqual(code, 400)
        self.assertEqual(self.call("/api/profile/criteria", "PATCH", {"value": {"min_fit": 65}})[0], 200)
        code, _ = self.call("/api/profile/criteria", "PUT", {"value": {**CRITERIA, "min_fit": 60}})
        self.assertEqual(code, 200)
        self.assertEqual(self.call("/api/summary")[1]["min_fit"], 60)
        self.assertEqual(self.call("/api/profile/passwords", "PUT", {"value": {}})[0], 404)

    def test_answers(self):
        self.assertEqual(self.call("/api/summary")[1]["answers_missing"], ["work_permit"])
        self.call("/api/answers", "POST", {"key": "work_permit", "value": "B"})
        self.assertEqual(self.call("/api/summary")[1]["answers_missing"], [])

    def test_only_a_postings_own_documents_are_served(self):
        pid = self.call("/api/postings", "POST", {"title": "Buyer", "company": "Firm Two"})[1]["id"]
        folder = os.path.join(HOME, "applications", "one")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "CV.pdf"), "wb") as f:
            f.write(b"%PDF-1.4")
        with open(os.path.join(HOME, "applications", "secret.txt"), "w") as f:
            f.write("no")
        rows, e = C.find(pid)
        e["folder"] = folder
        C.save_ledger(rows)
        with urllib.request.urlopen(urllib.request.Request(f"{self.base}/api/file/{pid}/CV.pdf", headers={"X-Jobs-Token": S.token()}), timeout=10) as r:
            self.assertEqual(r.read(), b"%PDF-1.4")
        for name in ("..%2Fsecret.txt", "..%5Csecret.txt", "nothing.pdf"):
            self.assertEqual(self.call(f"/api/file/{pid}/{name}")[0], 404, name)

    def test_own_sites(self):
        code, r = self.call("/api/sites", "POST", {"name": "Some Firm careers", "url": "https://careers.example/jobs?q=planner"})
        self.assertEqual(code, 200)
        sites = self.call("/api/sites")[1]["sites"]
        self.assertEqual(len(sites), 1)
        self.assertEqual(self.call("/api/sites/" + sites[0]["key"], "DELETE")[0], 200)
        self.assertEqual(self.call("/api/sites")[1]["sites"], [])
        self.assertEqual(self.call("/api/sites", "POST", {"name": "bad", "url": "javascript:alert(1)"})[0], 400)


class Fresh(unittest.TestCase):
    """somebody who only just started, without an AI"""

    def setUp(self):
        reset()
        shutil.rmtree(C.PROFILE)
        C.cmd_setup(None)

    def open(self, area=""):
        return [t["step"] for t in C.cmd_setup(None)["to_do"] if t["area"].startswith(area)]

    def test_the_example_is_no_answer(self):
        c = C.criteria()
        self.assertEqual({k: v for k, v in c.items() if v and k in ("goal", "rubric", "exclude", "experience", "places", "search_places", "searches", "title_any", "not", "not_companies")}, {})
        self.assertFalse(any(feeds.land(c).values()))
        C.wj(C.prof("facts.json"), {**C.facts(), "name": "Robin Example"})
        self.assertIn("who you are", self.open("about"))                                # a name alone is no CV
        self.assertEqual(self.open("want"), ["what you want", "what is out", "where", "how a posting is scored", "what to look for"])

    def test_nothing_is_searched_without_words_to_search_for(self):
        for old in ({}, {"searches": ["what to type into a job board: role names, in the languages of the country"], "country": {"name": "Switzerland", "code": "CH"}}):
            C.wj(C.prof("criteria.json"), {**C.rj(C.prof("criteria.json"), {}), "goal": "planning", **old})        # a profile from before still holds the example's sentences
            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("nothing may be asked")):
                with self.assertRaises(C.Refused):
                    C.cmd_search(NS(query="", region="", source="", days=0))
                with self.assertRaises(C.Refused):
                    S.api("POST", "/api/search", {}, {})
        self.assertFalse(S.C.PROGRESS["running"])

    def test_an_older_profile_that_still_holds_the_examples_sentences(self):
        C.wj(C.prof("criteria.json"), {"goal": "", "experience": "how many years they have and which seniority they want", "places": ["cities or regions a posting may be in", "Bern"],
                                       "not_companies": ["their current employer", "employers they do not want"], "rubric": [{"key": k, "name": k, "weight": w, "guide": g} for k, w, g in base.EXAMPLE_RUBRIC]})
        c = C.criteria()
        self.assertEqual((c["experience"], c["places"], c["not_companies"], c["rubric"]), ("", ["Bern"], [], []))
        self.assertEqual(S.api("GET", "/api/profile", {}, {})["criteria"], c)
        own = [{"key": "work", "name": "The work", "weight": 50, "guide": "10: plans."}]
        C.wj(C.prof("criteria.json"), {"rubric": own})
        self.assertEqual(C.criteria()["rubric"], own)

    def test_four_answers_are_enough_to_start(self):
        self.assertEqual(self.open("applying"), ["what forms ask"])
        for k, v in (("authorised_to_work", "Yes"), ("notice_period", "3 months"), ("earliest_start", "in spring")):
            C.cmd_answers(NS(what="set", key=k, value=[v], posting=""))
        self.assertEqual(self.open("applying"), ["what forms ask"])
        C.cmd_answers(NS(what="set", key="salary_expectation", value=["ask me"], posting=""))
        self.assertEqual(self.open("applying"), [])
        self.assertIn("date_of_birth", S.summary()["answers_missing"])                  # asked when a form asks it


class CommandLine(unittest.TestCase):
    """as somebody types it: one line of JSON, whatever they typed"""

    def run_it(self, *words):
        r = subprocess.run([sys.executable, os.path.join(C.ROOT, "jobs.py"), *words], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "JOBS_HOME": HOME}, timeout=60)
        self.assertEqual(r.stderr, "")
        return json.loads(r.stdout)

    def test_alone_it_lists_every_command(self):
        said = "\n".join(self.run_it()["commands"])
        for word in ("jobs.py app", "jobs.py write ID", "jobs.py material add FILE", "jobs.py auto", "jobs.py boards", "jobs.py version", "judge ID", "search [", "tailor ID", "board list", "stage ID", "book"):
            self.assertIn(word, said)

    def test_a_file_that_is_not_there(self):
        gone = os.path.join(HOME, "gone.pdf")
        for words in (["material", "add", gone], ["add", "--title", "Nurse", "--company", "Acme", "--text-file", gone], ["import", gone], ["learn", "acme.example", "--file", gone]):
            r = self.run_it(*words)
            self.assertFalse(r["ok"], words)
            self.assertIn("gone.pdf", r["error"], words)
        self.assertFalse(self.run_it("add", "--title", "Nurse", "--company", "Acme", "--text-file", HOME)["ok"])          # a folder
        with open(gone, "w") as f:
            f.write("a CV, not a ledger")
        self.assertIn("material add", self.run_it("import", gone)["error"])
        self.assertNotIn("~", self.run_it("material", "add", "~/no-such-cv.pdf")["error"])


def tearDownModule():
    shutil.rmtree(HOME, ignore_errors=True)


class EmployerBoards(unittest.TestCase):
    """employers' own job boards (ats.py): told apart by their address; nothing is fetched here"""

    def test_addresses(self):
        from app import ats
        for url, fam in (("https://boards.greenhouse.io/acme", "greenhouse"), ("https://job-boards.greenhouse.io/acme/jobs/1", "greenhouse"), ("https://jobs.lever.co/acme", "lever"),
                         ("https://jobs.ashbyhq.com/acme", "ashby"), ("https://careers.smartrecruiters.com/Acme", "smartrecruiters"), ("https://apply.workable.com/acme/", "workable"),
                         ("https://acme.jobs.personio.de/", "personio"), ("https://acme.recruitee.com/", "recruitee"), ("https://acme.wd3.myworkdayjobs.com/en-US/External", "workday")):
            self.assertEqual(ats.detect(url)[0], fam, url)
        self.assertEqual(ats.detect("https://www.acme.com/careers")[0], None)
        self.assertEqual(ats.detect('<script src="https://boards.greenhouse.io/embed/job_board/js?for=acme"></script>')[1].group(1), "acme")
        m = ats.detect("https://acme.wd3.myworkdayjobs.com/en-US/External")[1]
        self.assertEqual((m.group(1), m.group(2), m.group(3)), ("acme", "wd3", "External"))

    def test_links_and_a_posting_page(self):
        from app import core
        page = '<a href="/job/123-analyst">Data Analyst</a><a href="/job/123-analyst"><img></a><a href="/about">About</a><a href="#top">Top</a>'
        self.assertEqual(core.links_in(page, "https://x.example/list"), [("https://x.example/job/123-analyst", "Data Analyst"), ("https://x.example/about", "About")])
        p = core.posting_of("<header>menu</header><h1>Data Analyst</h1><main><p>" + "We build dashboards. " * 20 + "</p></main>", "https://x.example/job/1")
        self.assertEqual(p["title"], "Data Analyst")
        self.assertNotIn("menu", p["text"])



class OtherLanguages(unittest.TestCase):
    def test_german_nouns_are_not_taken_for_names(self):
        text = "Ich habe die Planung und die Steuerung der Lieferungen für das Werk übernommen und mit dem Einkauf abgestimmt, SAP und 12 Lieferanten."
        self.assertTrue(C.german(text))
        self.assertFalse(C.german("I planned and steered the deliveries for the plant and agreed them with purchasing."))
        self.assertEqual(C.unsupported(text, " sap 12 ", "de"), [])                 # only the number and the abbreviation are facts
        self.assertIn("Lieferungen", C.unsupported(text, " sap 12 "))                  # read as English, every noun would be one

    def test_names_keep_their_letters_in_file_names(self):
        self.assertEqual(C.slug("Jürgen Weißenböck"), "Jurgen-Weissenbock")
        self.assertEqual(C.slug("Zoë Łukasz Ørsted"), "Zoe-Lukasz-Orsted")

    def test_a_letter_is_dated_in_its_own_language(self):
        day = C.dt.date(2026, 12, 8)
        self.assertEqual([C.date_in(k, day) for k in ("en", "fr", "de", "pt")], ["8 December 2026", "8 décembre 2026", "8. Dezember 2026", "8 de dezembro de 2026"])
        self.assertEqual(C.language_of("Je coordonne les retours à domicile avec les familles et les médecins du service, et je prépare les dossiers pour le réseau de soins."), "fr")

    def test_a_models_answer_is_read_even_when_it_is_sloppy(self):
        d, wrong = C.obj('Here it is:\n```json\n{"cv": {"headline": "Je suis "motivée"\npar ce poste"}, "letter": {"paragraphs": ["a", "b",],}}\n```')
        self.assertEqual((d["cv"]["headline"], d["letter"]["paragraphs"], wrong), ('Je suis "motivée"\npar ce poste', ["a", "b"], ""))
        self.assertIsNone(C.obj("no object here")[0])


if __name__ == "__main__":
    unittest.main()
