"""python -m unittest tests.test_auto      an application form filled by itself: the decisions, and (when Playwright
is installed) a real browser on a form served from this computer. Nothing here opens a site on the internet."""
import json, os, sys, tempfile, threading, unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS

HOME = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_STRICT"] = "1"                      # a posting with a field that app/posting.py does not know is an error here
os.environ["JOBS_HOME"] = HOME
os.environ.pop("JOBS_HOST", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import account as K, autofill as A, autopilot as P, core as C, mailbox as M, server as S, vault as V      # noqa: E402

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

    def test_a_consent_drawn_as_a_list(self):
        for label in ("Privacy Statement*", "Confidentiality Acknowledgement*"):
            self.assertEqual(D("select", label, options=["Select...", "I Agree"], required=True), {"do": "pick", "index": 1})
        self.assertEqual(D("select", "Privacy Statement", options=["I Agree"])["do"], "leave")
        self.assertEqual(D("select", "Background check", options=["I Agree"], required=True)["do"], "ask")
        self.assertEqual(D("select", "Do you agree to work nights?", options=["I agree", "I do not"], required=True)["do"], "ask")          # a real question is not a consent
        self.assertEqual(D("check", "J\u2019accepte la conservation de mes donn\u00e9es pendant 24 mois, conform\u00e9ment \u00e0 la politique de confidentialit\u00e9*", required=True), {"do": "check"})
        self.assertEqual(D("check", "J\u2019accepte qu\u2019on me contacte pour de futurs postes", required=True)["do"], "ask")
        self.assertEqual(D("check", "I confirm I have read the above.", about="We run a background check on every applicant", required=True)["do"], "ask")

    def test_a_day_for_a_date_box(self):
        now = A.dt.date(2026, 12, 21)
        for said, is_ in (("3 months notice", "2027-04-01"), ("2 weeks", "2027-01-04"), ("immediately", "2026-12-21"), ("1.2.2027", "2027-02-01"), ("2027-02-01", "2027-02-01"), ("31.02.2027", ""), ("when we agree", "")):
            self.assertEqual(A.day(said, now), is_, said)
        self.assertEqual(D("text", "Earliest start", date=True, required=True)["do"], "ask")

    def test_where_the_posting_was_found(self):
        opts = ["Social Media", "LinkedIn Jobs", "Search Engine", "Job board", "Career website"]
        self.assertEqual([A.found(opts, s) for s in ("jobs.ch", "linkedin", "careers page", "")], [3, 1, 4, None])
        self.assertIsNone(A.found(["A friend", "An event"], "jobs.ch"))

    def test_their_own_papers(self):
        p = {**P_, "papers": ["x/Diploma Bern.pdf", "x/Diploma Basel.pdf", "x/Permit.pdf", "x/Arbeitszeugnis Example.pdf"]}
        f = lambda label, **m: A.decide(F("file", label, required=True, **m), p)
        self.assertEqual(f("Vos certificats de travail*"), {"do": "upload", "file": "papers", "paths": ["x/Arbeitszeugnis Example.pdf"]})
        self.assertEqual(f("Vos dipl\u00f4mes*")["do"], "ask")                         # two, and room for one: they choose
        self.assertEqual(len(f("Vos dipl\u00f4mes*", multiple=True)["paths"]), 2)
        self.assertEqual(A.decide(F("file", "Vos dipl\u00f4mes*", required=True), {**p, "said": {"vos diplomes": "Diploma Bern.pdf"}})["paths"], ["x/Diploma Bern.pdf"])
        self.assertEqual(f("Residence permit")["do"], "ask")                          # never sent by itself
        self.assertEqual(A.decide(F("file", "Diplomas"), p)["do"], "leave")           # nor anything the form does not demand

    def test_the_country_beside_the_number(self):
        self.assertEqual(D("text", "T\u00e9l\u00e9phone*", combo=True, required=True, value="CH +41")["do"], "leave")
        self.assertEqual(D("text", "T\u00e9l\u00e9phone*", combo=True, required=True), {"do": "type_pick", "value": "+41"})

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
        n = S.api("GET", "/api/postings/" + self.id, {}, {})["next"]           # the posting says itself what it waits for
        self.assertEqual((n["key"], n["word"], [q["question"] for q in n["questions"]]), ("questions", "1 question of its form needs you", ["Password"]))
        self.assertEqual(S.api("GET", "/api/postings", {"state": "ready"}, {})["postings"][0]["next"], n)

    def test_a_sitting_takes_only_the_ones_they_ticked(self):
        rows = C.ledger()
        for i in range(2, 5):
            e, _ = C.put(rows, f"https://boards.greenhouse.io/northwind/jobs/{i}", f"Planner {i}", f"Wind {i}", "Bern", "test", "We plan.")
            e.update({"state": "ready", "fit": 90 - i})
        C.save_ledger(rows)
        ids, ran = [e["id"] for e in rows], []
        with mock.patch.object(P, "one", lambda jid, **how: ran.append(jid) or {"id": jid, "result": "sent"}):
            r = P.session(yes=True, ids=[ids[1], ids[3]])
            self.assertEqual((ran, r["say"]), ([ids[1], ids[3]], "2 of 2 sent."))
            self.assertEqual([bool(C.find(i)[1].get("yes_at")) for i in ids], [False, True, False, True])
            ran.clear()
            P.session(yes=True, limit=3)
            self.assertEqual(len(ran), 3)

    def test_after_one_send_without_a_proof_a_hiring_system_waits_for_them(self):
        folder = os.path.join(HOME, "applications", "stop")
        os.makedirs(folder, exist_ok=True)
        rows = C.ledger()
        for i, url in enumerate(["https://boards.greenhouse.io/northwind/jobs/1", "https://boards.greenhouse.io/southwind/jobs/2", "https://jobs.lever.co/westwind/3"]):
            e, _ = C.put(rows, url, "Planner " + "ABC"[i], "Wind " + "ABC"[i], "Bern", "test", "We plan.")
            e = e or rows[0]
            e.update({"state": "ready", "fit": 90 - i, "folder": folder, **{k: os.path.join(folder, k + ".pdf") for k in ("cv", "letter")}})
            open(e["cv"], "wb").close(); open(e["letter"], "wb").close()
        C.save_ledger(rows)
        ids, answer, seen = [e["id"] for e in rows], {}, []
        with mock.patch.object(P, "worker", lambda job, seconds: seen.append((job["packet"]["id"], job["mode"])) or dict(answer)), mock.patch.object(P, "pace", lambda *a: (0, "")):
            answer.update({"result": "unsure", "why": "no confirming page came"})
            P.one(ids[0], yes=True)
            self.assertEqual([x["system"] for x in P.stopped()], ["greenhouse"])
            with self.assertRaises(C.Refused) as no:                            # another employer on the same system: not sent with nobody watching
                P.one(ids[1], yes=True, review=False)
            self.assertIn("greenhouse", str(no.exception))
            answer.update({"result": "filled"})
            self.assertEqual(P.one(ids[1], yes=True)["mode"], "review")         # in a window they can still send it themselves
            answer.update({"result": "sent", "by": "auto", "proof": "Thank you for applying."})
            self.assertEqual(P.one(ids[2], yes=True)["mode"], "send")           # another system goes on
            for n in range(450):
                P.note("example.org", "x", "check", "checked")
            self.assertEqual([x["system"] for x in P.stopped()], ["greenhouse"])  # it does not run out by itself
            self.assertEqual(P.board()["stopped"][0]["system"], "greenhouse")
            P.trust("greenhouse")                                               # their word, from the page
            self.assertEqual(P.stopped(), [])
            self.assertEqual(P.one(ids[1], yes=True)["mode"], "send")

    def test_ashby_is_theirs_to_send_in_their_own_browser(self):
        rows, e = C.find(self.id)
        e["apply"] = {"method": "application_url", "url": "https://jobs.ashbyhq.com/northwind/1"}
        C.save_ledger(rows)
        key, word = P.stage_of(C.find(self.id)[1])
        self.assertEqual(key, "by_hand")
        self.assertIn("own browser", word)
        from app import server
        p = server.posting(self.id)
        self.assertEqual(p["next"]["word"], word)
        self.assertIn({"what": "Notice period", "say": "3 months"}, p["to_copy"])
        self.assertIn({"what": "E-mail", "say": "robin@example.org"}, p["to_copy"])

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
SITE = {"users": {}, "in": False, "code": "481516", "registered": [], "tries": []}      # the pretend career site that wants an account
MAILS = os.path.join(HOME, "mails.json")


class Reading(unittest.TestCase):
    """a sign-in, a sign-up and a "we sent you a code" page told apart, and the mail that belongs to a site"""
    f = staticmethod(lambda label, type="", **more: {"n": 0, "kind": "check" if type == "checkbox" else "text", "label": label, "name": "", "type": type, "seen": True, "value": "", **more})
    b = staticmethod(lambda text, **more: {"n": 0, "text": text, "submit": False, "inform": True, "off": False, **more})

    def test_pages(self):
        f, b = self.f, self.b
        self.assertEqual(K.kind([f("Email", "email"), f("Password", "password")], [b("Sign in")], "sign in"), "signin")
        self.assertEqual(K.kind([f("Email", "email"), f("Password", "password"), f("Confirm password", "password")], [b("Create account")], ""), "signup")
        self.assertEqual(K.kind([f("First name"), f("Email", "email"), f("Password", "password")], [b("Register")], ""), "signup")
        self.assertEqual(K.kind([f("Verification code")], [b("Verify")], "we sent a verification code to your e mail"), "verify")
        self.assertEqual(K.kind([f("First name"), f("Email", "email")], [b("Submit application")], "apply"), "")
        self.assertEqual(K.kind([f("Password", "password", seen=False), f("Email", "email")], [], ""), "")           # a password box nobody sees is no sign-in

    def test_buttons(self):
        b = self.b
        bs = [dict(b("Sign in with LinkedIn"), n=1), dict(b("Sign in"), n=0), dict(b("Create an account"), n=2), dict(b("Continue with Google"), n=3)]
        self.assertEqual(K.press(bs, K.SIGNIN_BTN)["n"], 0)                    # never through another company's door
        self.assertEqual(K.to_signup(bs)["n"], 2)
        self.assertIsNone(K.to_signup([b("Sign up with Google")]))

    def test_only_what_an_account_needs_is_ticked(self):
        f = self.f
        boxes = [f("I agree to the terms of use and the privacy notice", "checkbox"), f("Keep me posted about future opportunities and the newsletter", "checkbox"), f("Add me to the talent pool. I agree.", "checkbox")]
        self.assertEqual([x["label"][:9] for x in K.consents(boxes)], ["I agree t"])

    def test_the_mail_that_belongs_to_the_site(self):
        spam = {"from": "Win <a@lottery.example>", "subject": "Your code 999999", "text": "verification code 999999"}
        own = {"from": "Example Works <no-reply@exampleworks.com>", "subject": "Confirm", "text": "Your verification code is 482913. Founded in 1999."}
        self.assertEqual(M.pick([spam, own], "careers.exampleworks.com"), {"code": "482913"})
        self.assertEqual(M.pick([spam], "careers.exampleworks.com"), {})
        link = {"from": "x@mail.successfactors.eu", "subject": "Activate", "text": "Go to https://evil.example/verify?token=1 or https://career5.successfactors.eu/activate?token=abc."}
        self.assertEqual(M.pick([link], "career5.successfactors.eu~acme"), {"link": "https://career5.successfactors.eu/activate?token=abc"})      # a link is followed only to the same site
        self.assertEqual(M.pick([{"from": "hr@exampleworks.com", "subject": "Hello", "text": "We have 12000 staff since 1999."}], "careers.exampleworks.com"), {})

    @unittest.skipUnless(V.where(), "this computer has no keychain")
    def test_a_password_is_kept_by_the_computer(self):
        p = V.new_password()
        self.assertTrue(len(p) == 20 and any(c.isdigit() for c in p) and any(c.isupper() for c in p))
        self.assertNotEqual(p, V.new_password())
        V.put(HOME, "careers.test~x", p)
        self.assertEqual(V.get(HOME, "careers.test~x"), p)
        try:
            self.assertNotIn(p, open(os.path.join(HOME, "data", "vault.json"), encoding="utf-8").read())      # never in a file as it is
        except OSError:
            pass
        V.forget(HOME, "careers.test~x")
        self.assertEqual(V.get(HOME, "careers.test~x"), "")


class Site(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0].strip("/") or "posting.html"
        if path == "cookies":
            GOT["cookies"].append(self.path.split("?")[-1])
        if path == "portal.html":                                 # the career site that wants an account: its form only when signed in
            path = "form.html" if SITE["in"] else "signin.html"
        full = os.path.join(FORMS, os.path.basename(path))
        body = b"<html><body></body></html>"
        if os.path.isfile(full):
            with open(full, "rb") as f:
                body = f.read()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        out, what = {}, self.path.strip("/")
        if what == "register":
            SITE["registered"].append(d)
            if d.get("email") in SITE["users"]:
                out = {"ok": False, "why": "An account with this e-mail already exists."}
            else:
                SITE["users"][d["email"]] = d["password"]
                json.dump([{"from": "Lottery <win@lottery.example>", "subject": "Your code 999999", "text": "verification code 999999"},
                           {"from": "Example Works careers <no-reply@127.0.0.1>", "subject": "Your code", "text": f"Your verification code is {SITE['code']}."}], open(MAILS, "w"))
                out = {"ok": True}
        elif what == "verify":
            SITE["in"] = d.get("code") == SITE["code"]
            out = {"ok": SITE["in"]}
        elif what == "signin":
            SITE["tries"].append(d)
            SITE["in"] = bool(d.get("u")) and SITE["users"].get(d.get("u")) == d.get("p")
            out = {"ok": SITE["in"]}
        else:
            GOT["submits"].append(d)
        body = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)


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

    def test_a_form_of_the_other_kind(self):
        """a notice over the button, a date box with a calendar, Yes / No as buttons, consents as lists, a country list, their own papers"""
        jid = self.posting("covered.html")
        papers = os.path.join(HOME, "applications", "papers")
        os.makedirs(papers, exist_ok=True)
        open(os.path.join(papers, "Diploma Bern.pdf"), "wb").write(b"%PDF-1.4\n")
        C.wj(C.prof("criteria.json"), {**C.rj(C.prof("criteria.json"), {}), "documents_folder": "papers"})
        a = C.rj(C.ANSWERS, {})
        a.update(earliest_start="1.4.2027", how_did_you_hear="somewhere online")
        C.wj(C.ANSWERS, a)
        rows, e = C.find(jid)
        e["source"] = "jobs.ch"
        C.save_ledger(rows)
        r = P.one(jid, yes=True)
        self.assertEqual((r["result"], r.get("questions")), ("asks", ["Can you work from our Bern office three days a week?"]), r)
        a["_questions"]["Can you work from our Bern office three days a week?"] = "Yes"
        C.wj(C.ANSWERS, a)
        self.assertEqual(P.still_open(C.find(jid)[1]), [])
        os.remove(C.data("auto.json"))                            # the pause between two visits to one site
        r = P.one(jid, yes=True, again=True)
        self.assertEqual(r["result"], "sent", r)
        d = GOT["submits"][0]
        self.assertEqual((d["start"], d["office"], d["heard"], d["privacy"], d["code"], d["diploma"], d["keep"]), ("04/01/2027", "yes", "Job board", "I Agree", "Schweiz", "Diploma Bern.pdf", "on"))
        self.assertNotIn("later", d)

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

    def alone(self, **auto):
        c = C.criteria()
        c["auto"] = {"gap_minutes": 1, **auto}
        c["mail"] = {"host": "imap.test.example", "user": "robin@example.org", "file": MAILS}
        C.wj(C.prof("criteria.json"), c)
        V.put(C.HOME, "mail", "not-a-real-one")
        SITE.update({"users": {}, "in": False, "registered": [], "tries": []})
        try:
            os.remove(MAILS)
        except OSError:
            pass

    @unittest.skipUnless(V.where(), "this computer has no keychain")
    def test_an_account_is_made_confirmed_by_mail_and_used(self):
        jid = self.posting("portal.html")
        self.alone(accounts=True)
        V.forget(C.HOME, C.host_of(self.base))
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "sent", r)
        reg = SITE["registered"][0]
        self.assertEqual((reg["first_name"], reg["last_name"], reg["email"]), ("Robin", "Example", "robin@example.org"))
        self.assertEqual(reg["password"], reg["password2"])
        self.assertEqual((reg.get("terms"), reg.get("news"), reg.get("nickname", "")), ("on", None, ""))      # the terms an account needs; never the newsletter, never the trap
        kept = V.get(C.HOME, C.host_of(self.base))
        self.assertEqual(kept, reg["password"])                   # the keychain has it
        acct = C.rj(C.ACCOUNTS, [])[0]
        self.assertEqual((acct["login"], acct["made_by"], acct["verified"]), ("robin@example.org", "the app", True))
        self.assertNotIn(kept, json.dumps(C.rj(C.ACCOUNTS, [])) + json.dumps(r) + json.dumps(C.find(jid)[1], default=str))      # and nothing else does
        self.assertEqual(GOT["submits"][0]["email"], "robin@example.org")
        self.assertEqual(C.find(jid)[1]["state"], "applied")
        # the next time: signed out there, the app signs in with what it kept
        users = dict(SITE["users"])
        jid = self.posting("portal.html")
        self.alone(accounts=True)
        SITE["users"] = users
        r = P.one(jid, yes=True, again=True)
        self.assertEqual(r["result"], "sent", r)
        self.assertEqual(SITE["registered"], [])
        self.assertEqual(SITE["tries"], [{"u": "robin@example.org", "p": kept}])
        # a password the site no longer takes: theirs, and said so
        jid = self.posting("portal.html")
        self.alone(accounts=True)
        SITE["users"] = {"robin@example.org": "changed by hand"}
        r = P.one(jid, yes=True, again=True)
        self.assertEqual(r["result"], "needs_him", r)
        self.assertIn("refused", C.find(jid)[1]["needs"])
        V.forget(C.HOME, C.host_of(self.base))

    @unittest.skipUnless(V.where(), "this computer has no keychain")
    def test_no_mailbox_and_the_code_stays_theirs(self):
        jid = self.posting("portal.html")
        self.alone(accounts=True)
        V.forget(C.HOME, "mail")
        V.forget(C.HOME, C.host_of(self.base))
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "needs_him", r)
        self.assertIn("code", C.find(jid)[1]["needs"])
        self.assertEqual(GOT["submits"], [])
        V.forget(C.HOME, C.host_of(self.base))

    def test_without_their_switch_no_account_is_made(self):
        jid = self.posting("portal.html")
        self.alone()
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "needs_him", r)
        self.assertEqual(SITE["registered"], [])

    def test_a_checked_draft_goes_unread_only_by_their_switch(self):
        q = "Describe your favourite forecasting method"
        for answers, want in (("ask", "asks"), ("checked", "sent")):
            jid = self.posting("form.html?ask=1")
            self.alone(answers=answers)
            rows, e = C.find(jid)
            e["form_questions"] = [{"question": q, "kind": "write", "options": [], "theirs": False}]
            e["form_drafts"] = {q: {"text": "I plan with what the facts say.", "problems": []}}
            C.save_ledger(rows)
            r = P.one(jid, yes=True)
            self.assertEqual(r["result"], want, r)
        self.assertEqual(GOT["submits"][0]["method"], "I plan with what the facts say.")

    def test_the_rule_set_in_the_app_and_a_run_that_needs_nobody(self):
        jid = self.posting("form.html")
        self.assertIsNone(C.rule_now())
        C.rule_here(3, 14)
        self.assertEqual((C.rule_now()["a_day"], C.rule_now()["approved_by"]), (3, "the person, in the app"))
        r = P.queue(3)
        self.assertEqual([x["result"] for x in r["ran"]], ["sent"], r)
        self.assertEqual(C.find(jid)[1]["by"], "rule")
        C.cmd_allow(NS(what="stop", a_day=0, until="", confirm=""))

    def test_their_press_in_the_app_is_their_yes_to_that_one(self):
        jid = self.posting("form.html")
        P.said_yes(jid)
        r = P.one(jid, review=False)                              # no rule, no yes in a chat: the press in their own page
        self.assertEqual(r["result"], "sent", r)
        self.assertEqual(C.find(jid)[1]["by"], "his yes")
        other = self.posting("form.html")                         # and it is a yes to that one only
        self.assertEqual(P.one(other, review=False)["result"], "filled")

    def test_what_only_they_allow_is_not_set_from_a_command_line(self):
        with self.assertRaises(C.Refused):
            C.cmd_allow(NS(what="accounts", a_day=0, until="", confirm="", off=False))
        self.assertEqual(C.cmd_allow(NS(what="accounts", a_day=0, until="", confirm="", off=True))["alone"]["accounts"], False)      # taking it back needs no yes

    def test_no_confirming_page_is_not_an_application(self):
        jid = self.posting("form.html?silent=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "unsure", r)
        self.assertEqual(C.find(jid)[1]["state"], "failed")

    def test_a_form_that_takes_only_a_pdf_gets_the_drawn_one(self):
        for path, want in (("form.html?pdf=1", "CV Robin Example.pdf"), ("form.html", "CV Robin Example.docx")):
            jid = self.posting(path)
            rows, e = C.find(jid)
            e["cv_pdf"], e["cv"] = e["cv"], e["cv"][:-4] + ".docx"
            open(e["cv"], "wb").write(b"PK a test file")
            C.save_ledger(rows)
            r = P.one(jid, yes=True)
            self.assertEqual(r["result"], "sent", r)
            self.assertEqual(GOT["submits"][0]["resume"], want)

    def test_a_press_that_sends_nothing_is_not_a_sent_application(self):
        jid = self.posting("form.html?swallow=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "not_sent", r)
        self.assertIn("own browser", r["say"])
        self.assertEqual(GOT["submits"], [])
        self.assertEqual(C.find(jid)[1]["state"], "needs_him")                  # still open, and theirs
        self.assertEqual(P.status()["sent_today"], 0)
        self.assertEqual([x["result"] for x in P.stopped()], ["not_sent"])

    def test_a_closed_posting_is_passed_over(self):
        jid = self.posting("form.html?closed=1")
        r = P.one(jid, yes=True)
        self.assertEqual(r["result"], "closed", r)
        self.assertEqual(C.find(jid)[1]["state"], "skipped")


if __name__ == "__main__":
    unittest.main()
