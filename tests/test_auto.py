"""python -m unittest tests.test_auto      an application form filled by itself: the decisions, and (when Playwright
is installed) a real browser on a form served from this computer. Nothing here opens a site on the internet."""
import json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS

HOME = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_HOME"] = HOME
os.environ.pop("JOBS_HOST", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import autofill as A, autopilot as P, core as C      # noqa: E402

PACKET = {"him": {"first_name": "Robin", "last_name": "Example", "email": "robin@example.org", "phone": "+41 79 555 01 02", "city": "Bern, Switzerland", "linkedin": "https://www.linkedin.com/in/robin-example", "github": ""},
          "answers": {"salary_expectation": "95'000 CHF", "notice_period": "3 months", "work_permit": "C permit", "current_salary": "ask me when a form needs it"},
          "form_answers": {"Are you legally authorised to work in Switzerland?": "Yes"}, "letter_text": "Dear team,\n\nI plan things."}
P_ = A.profile(PACKET)
F = lambda kind, label, **more: {"n": 0, "kind": kind, "label": label, "name": "", "type": "", "required": False, "seen": True, "options": [], "value": "", **more}
D = lambda kind, label, **more: A.decide(F(kind, label, **more), P_)


class Decisions(unittest.TestCase):
    def test_who_they_are(self):
        self.assertEqual(D("text", "First Name *")["value"], "Robin")
        self.assertEqual(D("text", "Nachname")["value"], "Example")
        self.assertEqual(D("text", "Full name")["value"], "Robin Example")
        self.assertEqual(D("text", "", type="email")["value"], "robin@example.org")
        self.assertEqual(D("text", "City")["value"], "Bern")
        self.assertEqual(D("text", "LinkedIn Profile")["value"], "https://www.linkedin.com/in/robin-example")

    def test_a_field_nobody_sees_is_never_touched(self):
        self.assertEqual(D("text", "Email", seen=False), {"do": "trap"})
        self.assertEqual(D("check", "I agree to the privacy notice", required=True, seen=False), {"do": "trap"})

    def test_nothing_is_guessed(self):
        self.assertEqual(D("text", "Twitter")["do"], "leave")
        self.assertEqual(D("text", "Twitter", required=True)["do"], "ask")
        self.assertEqual(D("area", "Describe your favourite forecasting method", required=True)["do"], "ask")
        self.assertEqual(D("text", "Current salary", required=True)["do"], "ask")          # "ask me" is not an answer to type
        self.assertEqual(D("text", "GitHub", required=True)["do"], "ask")

    def test_what_only_they_may_type(self):
        for label in ("Password", "Verification code", "Passport number", "IBAN"):
            d = D("text", label)
            self.assertEqual((d["do"], d.get("theirs")), ("ask", True), label)

    def test_answers_and_what_they_said_before(self):
        self.assertEqual(D("text", "Salary expectations")["value"], "95'000 CHF")
        self.assertEqual(D("text", "Expected salary", type="number")["value"], "95000")
        self.assertEqual(D("radio", "Are you legally authorised to work in Switzerland? *", options=["Yes", "No"], required=True), {"do": "pick", "index": 0})
        self.assertEqual(D("radio", "Do you need sponsorship?", options=["Yes", "No"], required=True)["do"], "ask")
        self.assertEqual(D("select", "Notice period", options=["Select...", "1 month", "3 months", "6 months"]), {"do": "pick", "index": 2})
        self.assertEqual(D("select", "Notice period", options=["Short", "Long"], required=True)["do"], "ask")

    def test_private_questions(self):
        self.assertEqual(D("select", "Gender", options=["Please select", "Female", "Male", "Decline to self-identify"]), {"do": "pick", "index": 3})
        self.assertEqual(D("select", "Gender", options=["Female", "Male"])["do"], "leave")
        self.assertEqual(D("radio", "Veteran status", options=["Yes", "No"], required=True)["do"], "ask")

    def test_boxes_to_tick(self):
        self.assertEqual(D("check", "I have read the privacy notice and agree to the processing of my personal data *", required=True), {"do": "check"})
        self.assertEqual(D("check", "I agree to the privacy notice")["do"], "leave")
        self.assertEqual(D("check", "Keep me posted about future opportunities and the newsletter")["do"], "leave")
        self.assertEqual(D("check", "Add me to the talent pool", required=True)["do"], "ask")

    def test_files_and_the_letter(self):
        self.assertEqual(D("file", "Resume/CV *"), {"do": "upload", "file": "cv"})
        self.assertEqual(D("file", "Cover Letter"), {"do": "upload", "file": "letter"})
        self.assertEqual(D("file", "Autofill from resume")["do"], "leave")
        self.assertEqual(D("file", "Transcripts")["do"], "leave")
        self.assertEqual(D("area", "Cover letter")["value"], PACKET["letter_text"])
        self.assertEqual(A.decide(F("area", "Additional information"), P_, {"has_letter_file": True})["do"], "leave")
        self.assertEqual(A.decide(F("area", "Additional information"), P_, {"has_letter_file": False})["do"], "fill")

    def test_choosing_an_option(self):
        self.assertEqual(A.choose(["Yes", "No"], "yes, a C permit"), 0)
        self.assertEqual(A.choose(["Ja", "Nein"], "No"), 1)
        self.assertIsNone(A.choose(["Yes, with sponsorship", "Yes, without"], "Yes"))
        self.assertEqual(A.choose(["Switzerland", "Sweden"], "Switzerland"), 0)
        self.assertIsNone(A.choose(["Bern", "Berne"], "Basel"))

    def test_buttons(self):
        self.assertEqual(A.button("Submit application"), "send")
        self.assertEqual(A.button("Bewerbung absenden"), "send")
        self.assertEqual(A.button("Save and Continue"), "next")
        self.assertEqual(A.button("I'm interested"), "open")
        self.assertEqual(A.button("Apply with LinkedIn"), "")
        self.assertEqual(A.button("Sign in"), "")

    def test_what_is_never_automated(self):
        self.assertIn("never automated", P.can({"start_at": "https://www.linkedin.com/jobs/view/1", "host": "linkedin.com", "family": "linkedin"}))
        self.assertIn("account", P.can({"start_at": "https://x.wd3.myworkdayjobs.com/a/job/1", "host": "x.wd3.myworkdayjobs.com", "family": "workday"}))
        self.assertEqual(P.can({"start_at": "https://boards.greenhouse.io/acme/jobs/1", "host": "boards.greenhouse.io~acme", "family": "greenhouse"}), "")


class Around(unittest.TestCase):
    """what stands around the form: the questions it asked, where a posting stands, the employer's own page, drafted answers"""

    def setUp(self):
        for n in ("jobs.db", "jobs.db-wal", "jobs.db-shm", "auto.json", "accounts.json"):
            try:
                os.remove(C.data(n))
            except OSError:
                pass
        os.makedirs(C.PROFILE, exist_ok=True)
        C.wj(C.prof("criteria.json"), {"goal": "planning", "min_fit": 70, "title_any": ["planner"], "folder": os.path.join(HOME, "applications")})
        C.wj(C.prof("facts.json"), {"name": "Robin Example", "email": "robin@example.org", "experience": [{"company": "Example Works", "roles": [{"title": "Planner", "bullets": ["Planned supply for 40 products in SAP"]}]}]})
        C.wj(C.ANSWERS, {"notice_period": "3 months", "_questions": {}})
        rows = C.ledger()
        e, _ = C.put(rows, "https://boards.greenhouse.io/northwind/jobs/1", "Planner", "Northwind Foods", "Bern", "test", "We plan supply with SAP.")
        e.update({"state": "ready", "fit": 80})
        C.save_ledger(rows)
        self.id = e["id"]

    def test_the_same_thing_in_other_words(self):
        p = A.profile({"him": {}, "answers": {"needs_sponsorship": "No", "authorised_to_work": "Yes", "german_level": "C1", "how_did_you_hear": "LinkedIn"}})
        f = lambda label, opts: A.decide(F("radio", label, options=opts, required=True), p)
        self.assertEqual(f("Will you now or in the future require sponsorship for an employment visa?", ["Yes", "No"]), {"do": "pick", "index": 1})
        self.assertEqual(f("Do you currently have the legal right to work in the country where this role is based?", ["Yes", "No"]), {"do": "pick", "index": 0})
        self.assertEqual(f("Please indicate your German language proficiency level using the CEFR scale", ["A1", "B2", "C1", "C2"]), {"do": "pick", "index": 2})
        self.assertEqual(A.decide(F("text", "Please tell us how you heard about this opportunity. \u2731", required=True), p)["value"], "LinkedIn")
        self.assertEqual(A.standard("Will you require visa sponsorship?"), "needs_sponsorship")
        self.assertEqual(A.decide(F("text", "Gender", combo=True), p), {"do": "open"})          # a list that must be opened to be read

    def test_a_new_standard_answer_reaches_an_older_profile(self):
        self.assertIn("needs_sponsorship", C.answers_now())
        self.assertEqual(C.answers_now()["notice_period"], "3 months")
        self.assertNotIn("needs_sponsorship", C.rj(C.ANSWERS, {}))                # written only once they answer it
        C.cmd_answers(NS(what="set", key="needs_sponsorship", value=["No"], posting=""))
        self.assertEqual(C.rj(C.ANSWERS, {})["needs_sponsorship"], "No")

    def test_what_a_form_asked_and_where_the_posting_stands(self):
        self.assertEqual(P.stage_of(C.find(self.id)[1])[0], "to_check")
        P.asked(self.id, [{"question": "Do you need sponsorship?", "kind": "choice", "options": ["Yes", "No"]}, {"question": "Why do you want to work at Northwind Foods?", "kind": "write"},
                          {"question": "Password", "kind": "short", "theirs": True}], checked="2026-01-01")
        e = C.find(self.id)[1]
        self.assertEqual(len(P.still_open(e)), 3)
        self.assertEqual(P.stage_of(e)[0], "questions")
        qs = C.rj(C.ANSWERS, {})["_questions"]
        self.assertIn("Do you need sponsorship?", qs)                       # a fact about them: asked once, for every form
        self.assertNotIn("Why do you want to work at Northwind Foods?", qs)  # written for this posting only
        self.assertNotIn("Password", qs)
        C.cmd_answers(NS(what="set-question", key="Do you need sponsorship?", value=["No"], posting=""))
        C.cmd_answers(NS(what="set-question", key="Why do you want to work at Northwind Foods?", value=["I plan supply."], posting=self.id))
        e = C.find(self.id)[1]
        self.assertEqual([q["question"] for q in P.still_open(e)], ["Password"])
        self.assertEqual(e["form_answers"], {"Why do you want to work at Northwind Foods?": "I plan supply."})
        self.assertEqual(P.board()["counts"]["questions"], 1)

    def test_where_a_program_must_not_apply(self):
        rows, e = C.find(self.id)
        e["apply"] = {"method": "linkedin_easy_apply", "url": "https://www.linkedin.com/jobs/view/1"}
        C.save_ledger(rows)
        self.assertEqual(P.stage_of(C.find(self.id)[1])[0], "by_hand")
        from app import resolve as R
        self.assertTrue(R.needs(C.find(self.id)[1]))
        self.assertEqual(R.slugs("Northwind Foods AG"), ["northwindfoods", "northwind-foods", "northwind"])
        self.assertFalse(R.needs({"apply": {"method": "application_url", "url": "https://boards.greenhouse.io/northwind/jobs/1"}}))

    def test_a_drafted_answer_is_checked_against_their_facts(self):
        from app import essays as E
        e = C.find(self.id)[1]
        self.assertEqual(E.check("I planned supply for 40 products in SAP, and Northwind Foods plans supply too.", e), [])
        self.assertTrue(E.check("I led a team of 12 at Globex and built it in Kubernetes.", e))
        self.assertTrue(E.check("See https://example.org/my-work for more.", e))
        self.assertTrue(E.writable({"question": "Why us?", "kind": "write"}))
        self.assertFalse(E.writable({"question": "Sponsorship?", "kind": "choice", "options": ["Yes", "No"]}))

    def test_a_draft_is_typed_only_where_they_read_the_form(self):
        rows, e = C.find(self.id)
        folder = os.path.join(HOME, "applications", "d")
        os.makedirs(folder, exist_ok=True)
        for k in ("cv", "letter"):
            e[k] = os.path.join(folder, k + ".pdf")
            with open(e[k], "wb") as f:
                f.write(b"%PDF-1.4")
        e["form_drafts"] = {"Why us?": {"text": "A checked draft.", "problems": []}, "Why you?": {"text": "A refused draft.", "problems": ["x"]}}
        C.save_ledger(rows)
        packet = C.cmd_apply(NS(id=self.id, confirm="", ask=False))
        self.assertEqual(packet["form_drafts"], {"Why us?": "A checked draft."})
        self.assertNotIn("Why us?", packet["form_answers"])


try:
    import playwright      # noqa: F401
    BROWSER = True
except ImportError:
    BROWSER = False
FORMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forms")
GOT = {"submits": [], "cookies": []}


class Site(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0].strip("/") or "posting.html"
        if path == "cookies":
            GOT["cookies"].append(self.path.split("?")[-1])
        full = os.path.join(FORMS, os.path.basename(path))
        body = b"<html><body></body></html>"
        if os.path.isfile(full):
            with open(full, "rb") as f:
                body = f.read()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        GOT["submits"].append(json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"))
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers()
        self.wfile.write(b"{}")


@unittest.skipUnless(BROWSER, "Playwright is not installed")
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def posting(self, path):
        for n in ("jobs.db", "jobs.db-wal", "jobs.db-shm", "auto.json", "rule.json", "accounts.json"):
            try:
                os.remove(C.data(n))
            except OSError:
                pass
        os.makedirs(C.PROFILE, exist_ok=True)
        C.wj(C.prof("criteria.json"), {"goal": "planning", "min_fit": 70, "title_any": ["planner"], "folder": os.path.join(HOME, "applications"), "auto": {"gap_minutes": 1}})
        C.wj(C.prof("facts.json"), {"name": "Robin Example", "email": "robin@example.org", "phone": "+41 79 555 01 02", "location": "Bern, Switzerland", "linkedin": "https://www.linkedin.com/in/robin-example"})
        C.wj(C.ANSWERS, {"salary_expectation": "95'000 CHF", "work_permit": "C permit", "how_did_you_hear": "LinkedIn", "notice_period": "3 months", "_questions": {"Are you legally authorised to work in Switzerland?": "Yes"}})
        folder = os.path.join(HOME, "applications", "one")
        os.makedirs(folder, exist_ok=True)
        files = {}
        for k, n in (("cv", "CV Robin Example.pdf"), ("letter", "Letter Robin Example.pdf")):
            files[k] = os.path.join(folder, n)
            open(files[k], "wb").write(b"%PDF-1.4\n% a test file\n")
        rows = C.ledger()
        e, _ = C.put(rows, self.base + path, "Planner", "Example Works", "Bern", "test", "we plan")
        e.update({"state": "ready", "fit": 80, "folder": folder, **files})
        C.save_ledger(rows)
        GOT["submits"].clear(); GOT["cookies"].clear()
        return e["id"]

    def test_filled_and_sent_and_no_trap_touched(self):
        jid = self.posting("posting.html")                       # the form is one "Apply now" away, behind a cookie banner
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "sent", r)
        self.assertEqual(len(GOT["submits"]), 1)
        d = GOT["submits"][0]
        self.assertEqual((d["first_name"], d["last_name"], d["email"]), ("Robin", "Example", "robin@example.org"))
        self.assertEqual((d["resume"], d["cover_letter"]), ("CV Robin Example.pdf", "Letter Robin Example.pdf"))
        self.assertEqual((d["auth"], d["permit"], d["salary"], d["privacy"]), ("yes", "C permit", "95'000 CHF", "on"))
        self.assertEqual(d["gender"], "Decline to self-identify")
        self.assertEqual((d["source"], d["notice"]), ("LinkedIn", "3 months"))          # two lists the page draws itself: over a hidden <select>, and with nothing underneath
        for trap in ("website", "fax", "confirm_email", "company_hp"):
            self.assertEqual(d.get(trap, ""), "", trap)
        self.assertNotIn("robot", d)
        self.assertNotIn("news", d)                               # never the newsletter
        self.assertEqual(d["twitter"], "")
        self.assertGreaterEqual(r["never_touched"], 5)
        self.assertEqual(GOT["cookies"], ["reject"])
        e = C.find(jid)[1]
        self.assertEqual(e["state"], "applied")
        self.assertIn("Thank you for applying", e["proof"])
        self.assertTrue(os.path.isfile(os.path.join(e["folder"], "form-before-send.png")))

    def test_without_a_yes_nothing_is_sent(self):
        jid = self.posting("form.html")
        r = P.one(jid, review=False)                              # no yes, and nobody at a window: filled, pictured, left
        self.assertEqual(r["result"], "filled", r)
        self.assertEqual(GOT["submits"], [])
        self.assertEqual(C.find(jid)[1]["state"], "ready")

    def test_a_question_only_they_can_answer_stops_it(self):
        jid = self.posting("form.html?ask=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "asks", r)
        self.assertEqual(GOT["submits"], [])
        self.assertEqual(r["questions"], ["Describe your favourite forecasting method"])
        self.assertEqual(C.find(jid)[1]["state"], "needs_him")
        self.assertEqual([q["kind"] for q in C.find(jid)[1]["form_questions"]], ["write"])          # asked in writing: kept on this posting, to be drafted

    def test_a_human_check_is_theirs(self):
        jid = self.posting("form.html?human=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "needs_him", r)
        self.assertEqual(GOT["submits"], [])
        self.assertEqual(C.find(jid)[1]["state"], "needs_him")

    def test_a_sign_in_is_theirs(self):
        jid = self.posting("form.html?wall=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "needs_him", r)
        self.assertIn("sign-in", C.find(jid)[1]["needs"])
        self.assertEqual(P.stage_of(C.find(jid)[1])[0], "needs_you")

    def test_no_confirming_page_is_not_an_application(self):
        jid = self.posting("form.html?silent=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "unsure", r)
        self.assertEqual(C.find(jid)[1]["state"], "failed")

    def test_a_closed_posting_is_passed_over(self):
        jid = self.posting("form.html?closed=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "closed", r)
        self.assertEqual(C.find(jid)[1]["state"], "skipped")


if __name__ == "__main__":
    unittest.main()
