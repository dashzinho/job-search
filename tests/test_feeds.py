"""python -m unittest tests.test_feeds      the built-in job boards, each against a stand-in of its answers: nothing is
asked of a real board, no key is real."""
import json, os, sys, tempfile, unittest, urllib.parse
from types import SimpleNamespace as NS

HOME = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import core as C, feeds, server, store, vault      # noqa: E402
from app.feeds import arbeitsagentur, adzuna, efinancialcareers, himalayas, jobs_ch, arbeitnow      # noqa: E402

TODAY = __import__("datetime").date.today().isoformat()
LONG = "A real description of the work, its team, what is asked and what is offered. " * 5
KEY = "id-test:key-test-not-real"


class Boards(unittest.TestCase):
    def setUp(self):
        C.cmd_setup(None)
        self.crit = C.rj(C.prof("criteria.json"), {})
        self.kept = (vault.get, vault.put, vault.forget, feeds.PAUSE, feeds.Ctx.get)
        box = self.box = {}
        vault.get, vault.put, vault.forget = (lambda h, n: box.get(n, "")), (lambda h, n, s: box.update({n: s}) or True), (lambda h, n: box.pop(n, None))
        feeds.PAUSE, self.asked, self.answers = 0, [], {}
        me = self

        def get(ctx, url, headers=None, text=False):
            me.asked.append((url, headers or {}))
            for part, answer in me.answers.items():
                if part in url:
                    return answer(url) if callable(answer) else answer
            raise OSError("no stand-in for " + url)
        feeds.Ctx.get = get
        if os.path.exists(C.LEDGER):
            os.remove(C.LEDGER)

    def tearDown(self):
        vault.get, vault.put, vault.forget, feeds.PAUSE, feeds.Ctx.get = self.kept
        C.wj(C.prof("criteria.json"), self.crit)

    def want(self, **c):
        C.wj(C.prof("criteria.json"), {**self.crit, "searches": ["Planner"], "search_places": [""], "title_any": [], "not": [], "max_age_days": 30, **c})

    def search(self, **k):
        return C.cmd_search(NS(query=k.get("query", ""), region="", source=k.get("source", ""), days=0))

    def test_a_board_that_only_lacks_a_free_key_is_named(self):
        self.want(country={"name": "France", "code": "FR"}, goal="infirmière")
        say = self.search()["say"]
        self.assertIn("Adzuna covers your country and needs a free key", say)
        self.assertIn(adzuna.KEY["get"], say)
        self.want(country={"name": "France", "code": "FR"}, goal="infirmière", sources={"adzuna": False})          # switched off by them: not offered again
        self.assertNotIn("Adzuna", self.search()["say"])
        self.want(country={"name": "France", "code": ""}, goal="infirmière")
        self.assertIn("two letters of France", self.search()["say"])

    def test_what_a_briton_writes_for_the_country(self):
        self.want(country={"name": "United Kingdom", "code": "UK"}, goal="plumber")
        self.assertTrue(next(r["covers"] for r in feeds.state() if r["name"] == "adzuna"))
        self.assertIn("Adzuna", self.search()["say"])

    def test_which_boards_are_read(self):
        self.want(country={"name": "Germany", "code": "DE"}, goal="logistics planning in industry")
        on = {r["name"] for r in feeds.state() if r["on"]}
        self.assertEqual(on, {"arbeitsagentur", "arbeitnow"})                  # not finance, not remote, no key for Adzuna
        self.want(country={"name": "Germany", "code": "DE"}, goal="risk management in a bank, remote is fine", sources={"arbeitnow": False})
        self.assertEqual({r["name"] for r in feeds.state() if r["on"]}, {"arbeitsagentur", "efinancialcareers", "himalayas"})
        self.want(country={"name": "Norway", "code": "NO"}, goal="nurse", sources={"jobs_ch": True})
        self.assertEqual({r["name"] for r in feeds.state() if r["on"]}, set())     # jobs.ch is Switzerland's, whatever the switch says
        self.assertIn("No built-in job board", self.search()["say"])
        self.want(country="CH", goal="logistics")                          # written by hand
        self.assertIn("jobs_ch", {r["name"] for r in feeds.state() if r["on"]})
        self.assertEqual(self.asked, [])

    def test_germany(self):
        self.want(country={"name": "Germany", "code": "DE"}, goal="logistics", sources={"arbeitnow": False})
        self.answers = {"/pc/v6/jobs": {"maxErgebnisse": 2, "ergebnisliste": [
            {"referenznummer": "1-A", "stellenangebotsTitel": "Controller (m/w/d)", "firma": "Acme GmbH", "datumErsteVeroeffentlichung": TODAY, "stellenlokationen": [{"adresse": {"ort": "Berlin"}}]},
            {"referenznummer": "1-B", "stellenangebotsTitel": "Controller (m/w/d)", "firma": "Old GmbH", "datumErsteVeroeffentlichung": "2020-01-01"}]},
            "/pc/v4/jobdetails/": lambda url: {"stellenangebotsBeschreibung": LONG, "externeURL": "https://acme.example/jobs/1"}}
        r = self.search()
        self.assertEqual((r["found"], r["by_source"]), (1, {"arbeitsagentur": 1}), r)
        e = C.ledger()[0]
        self.assertEqual((e["company"], e["location"], e["apply"]["url"], e["feed_id"], e["published"]), ("Acme GmbH", "Berlin", "https://acme.example/jobs/1", "ba1-A", TODAY))
        self.assertTrue(self.asked[1][0].endswith("MS1B"))                    # the reference, the way the board wants it
        self.assertEqual(self.asked[0][1].get("X-API-Key"), "jobboerse-jobsuche")
        n = len(self.asked)
        self.assertEqual(self.search()["found"], 0)
        self.assertEqual(len(self.asked), n + 1)                               # seen before: its text is not asked for again

    def test_a_title_ruled_out_costs_no_request(self):
        self.want(country={"name": "Germany", "code": "DE"}, goal="logistics", not_=None, **{"not": ["praktik"]}, sources={"arbeitnow": False})
        self.answers = {"/pc/v6/jobs": {"maxErgebnisse": 1, "ergebnisliste": [{"referenznummer": "2-A", "stellenangebotsTitel": "Praktikant Controlling", "firma": "X", "datumErsteVeroeffentlichung": TODAY}]}}
        r = self.search()
        self.assertEqual((r["found"], r["passed_over"], len(self.asked)), (0, 1, 1))

    def test_switzerland_and_finance_as_before(self):
        self.want(country={"name": "Switzerland", "code": "CH"}, goal="risk in a bank", languages=["de"])
        self.answers = {"jobs.ch/api/v1/public/search/job/": {"template_text": LONG, "application_method": "form", "application_url": ""},
                        "jobs.ch/api/v1/public/search?": {"num_pages": 1, "documents": [{"job_id": "j1", "title": "Risk Controller", "company_name": "Bank", "place": "Zürich",
                                                                                            "publication_date": TODAY, "_links": {"detail_de": {"href": "https://www.jobup.ch/de/j1"}}}]},
                        "efinancialcareers": {"meta": {"pageCount": 1}, "data": [{"jobId": 7, "title": "Risk Analyst", "companyName": "Bank", "postedDate": TODAY + "T08:00:00Z",
                                                                                   "jobLocation": {"country": "Switzerland", "displayName": "Geneva"}, "detailsPageUrl": "/jobs/7", "description": LONG}]}}
        r = self.search()
        self.assertEqual(r["by_source"], {"efinancialcareers": 1, "jobs.ch": 1}, r)
        rows = {e["source"]: e for e in C.ledger()}
        self.assertEqual((rows["jobs.ch"]["url"], rows["jobs.ch"]["apply"]["method"], rows["efinancialcareers"]["feed_id"]), ("https://www.jobs.ch/de/j1", "form", "efc7"))
        store.save(C.LEDGER, [{**e, "feed_id": None, "efc_id": "efc7"} if e["source"] == "efinancialcareers" else e for e in C.ledger()])
        self.assertEqual(self.search(source="efc")["found"], 0)                # a posting kept by an earlier version is known too
        self.assertTrue(all("efinancialcareers" in u for u, h in self.asked[-1:]))

    def test_a_board_that_needs_a_key(self):
        self.want(country={"name": "United Kingdom", "code": "GB"}, goal="nurse")
        self.assertFalse(next(r for r in feeds.state() if r["name"] == "adzuna")["on"])
        self.assertRaises(C.Refused, feeds.set_key, "adzuna", "only-one-part")
        server.api("POST", "/api/sources/key", {}, {"name": "adzuna", "key": KEY.split(":")})
        got = server.api("GET", "/api/sites", {}, {})
        self.assertTrue(next(r for r in got["boards"] if r["name"] == "adzuna")["on"])
        self.assertNotIn("key-test", json.dumps(got))
        self.answers = {"api.adzuna.com": {"results": [{"id": 5, "title": "Staff Nurse", "company": {"display_name": "NHS Trust"}, "location": {"display_name": "Leeds"},
                                                        "created": TODAY + "T09:00:00Z", "description": LONG, "redirect_url": "https://www.adzuna.co.uk/jobs/land/ad/5"}]}}
        self.assertEqual(self.search()["by_source"], {"adzuna": 1})
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.asked[0][0]).query)
        self.assertEqual((self.asked[0][0].split("/search/")[0][-2:], q["app_id"], q["app_key"]), ("gb", ["id-test"], ["key-test-not-real"]))
        self.answers = {}
        r = self.search()
        self.assertNotIn("key-test-not-real", json.dumps(r))                   # what went wrong is told without the key
        feeds.set_key("adzuna", forget=True)
        self.assertFalse(next(r for r in feeds.state() if r["name"] == "adzuna")["on"])

    def test_remote_and_whole_feeds(self):
        self.want(country={"name": "Germany", "code": "DE"}, goal="data analyst, remote", sources={"arbeitsagentur": False})
        self.answers = {"himalayas": {"jobs": [{"guid": "https://himalayas.app/x/1", "title": "Data Analyst", "companyName": "Remote Co", "locationRestrictions": ["Germany"], "pubDate": "9999999999"[:0] or str(int(__import__("time").time())), "description": LONG},
                                               {"guid": "https://himalayas.app/x/2", "title": "Data Analyst", "companyName": "US Only", "locationRestrictions": ["United States"], "description": LONG}]},
                        "arbeitnow": {"data": [{"slug": "a-1", "title": "Data Analyst", "company_name": "Berlin AG", "location": "Berlin", "remote": True, "created_at": int(__import__("time").time()),
                                                "url": "https://www.arbeitnow.com/jobs/a-1", "description": "<p>" + LONG + "</p>"}], "links": {"next": None}}}
        r = self.search()
        self.assertEqual(r["by_source"], {"arbeitnow": 1, "himalayas": 1}, r)
        e = next(x for x in C.ledger() if x["source"] == "arbeitnow")
        self.assertEqual((e["location"], e["text"][:6]), ("Berlin (remote)", "A real"))

    def test_a_board_that_fails_leaves_the_others(self):
        self.want(country={"name": "Germany", "code": "DE"}, goal="logistics")
        self.answers = {"arbeitnow": {"data": [{"slug": "a-2", "title": "Controller", "company_name": "Z", "location": "Köln", "created_at": int(__import__("time").time()), "url": "https://www.arbeitnow.com/jobs/a-2", "description": LONG}]}}
        r = self.search()
        self.assertEqual(r["found"], 1)
        self.assertTrue(any(x.startswith("Bundesagentur für Arbeit") for x in r["errors"]), r["errors"])

    def test_a_board_posting_is_never_applied_to_by_a_program(self):
        from app import autopilot, resolve
        for url in ("https://www.arbeitsagentur.de/jobsuche/jobdetail/1", "https://www.adzuna.co.uk/jobs/land/ad/5", "https://himalayas.app/x", "https://www.jobs.ch/de/1"):
            self.assertRegex(url, autopilot.NEVER)
            self.assertTrue(resolve.needs({"apply": {"url": url, "method": "x"}}))


if __name__ == "__main__":
    unittest.main()
