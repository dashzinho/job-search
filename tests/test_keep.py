"""What is theirs is never lost: a file that cannot be read stays as it is, a change keeps the copy it replaces."""
import glob, json, os, shutil, sqlite3, sys, tempfile, threading, unittest
from types import SimpleNamespace as NS

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import ai as AI, assist as A, autopilot as P, core as C, flow as F, interview as I, server as S, sources as SRC, store      # noqa: E402

CRITERIA = {"goal": "work in supply planning", "min_fit": 70, "rubric": [{"key": "work", "name": "The work", "weight": 100, "guide": ""}], "title_any": ["planner"],
            "auto": {"accounts": True, "answers": "checked"}, "mail": {"host": "imap.example.org", "user": "robin@example.org"}}
FACTS = {"name": "Robin Example", "email": "robin@example.org", "experience": [{"employer": "Northwind", "period": "2020 - 2024", "roles": [{"title": "Planner", "bullets": ["Planned stock."]}]}]}
FILES = {C.prof("criteria.json"): CRITERIA, C.prof("facts.json"): FACTS, C.ANSWERS: {"notice_period": "3 months", "work_permit": ""}, C.PROJECTS: {"projects": {"Garden": "A garden plan."}},
         C.LAYOUT: {"design": "classic"}, C.BOARDS: [{"key": "one", "name": "One", "url": "https://one.example/jobs"}],
         C.ACCOUNTS: [{"host": "jobs.one.example", "login": "robin@example.org"}], C.RULE: {"on": True, "a_day": 2, "until": "2999-01-01"}}


def before(name):
    return sorted(glob.glob(C.prof(os.path.join("before", "* " + name))))


class Theirs(unittest.TestCase):
    def setUp(self):
        for f in glob.glob(C.data("jobs.db*")):
            os.remove(f)
        shutil.rmtree(C.PROFILE, ignore_errors=True)
        for path, value in FILES.items():
            C.wj(path, value)
        self.kept = AI.ask, AI.ready

    def tearDown(self):
        AI.ask, AI.ready = self.kept
        for path in (C.ACCOUNTS, C.RULE):
            os.remove(path)

    def put(self, which, value, method="PUT"):
        return S.api(method, "/api/profile/" + which, {}, {"value": value})

    def talk(self, **answer):
        AI.ask, AI.ready = lambda prompt: json.dumps(answer), lambda: True
        I.turn("My notice period is 2 months, I run marathons, robin@new.example is my address", None)

    def writers(self):
        """everything that changes a file of theirs, by the file it changes"""
        c = C.prof("criteria.json")
        yield c, lambda: self.put("criteria", {"min_fit": 60})
        yield c, lambda: self.put("criteria", {"min_fit": 60}, "PATCH")
        yield c, lambda: P.set_alone("answers", False)
        yield c, lambda: P.set_mail("", "")
        yield c, lambda: self.talk(accounts_allowed="robin@new.example")
        AI.ask, AI.ready = lambda prompt: json.dumps({"actions": [{"do": "criteria", "min_fit": 55}]}), lambda: True
        yield c, lambda: F.ask("lower the lowest fit to 55", threading.RLock(), None)
        yield C.prof("facts.json"), lambda: self.put("facts", {"name": "R"}, "PATCH")
        yield C.prof("facts.json"), lambda: self.talk(contact={"email": "robin@new.example"})
        yield C.PROJECTS, lambda: self.put("projects", {"projects": {}})
        yield C.PROJECTS, lambda: self.talk(interests={"Running": "I run marathons"})
        yield C.LAYOUT, lambda: self.put("layout", {"design": "compact"})
        yield C.LAYOUT, lambda: self.talk(look={"design": "compact"})
        yield C.ANSWERS, lambda: self.put("answers", {"work_permit": "yes"})
        yield C.ANSWERS, lambda: C.cmd_answers(NS(what="set", key="work_permit", value=["yes"], posting=""))
        yield C.ANSWERS, lambda: C.cmd_answers(NS(what="set-question", key="Why?", value=["so"], posting=""))
        yield C.ANSWERS, lambda: self.talk(answers={"notice_period": "2 months"})
        yield C.BOARDS, lambda: C.cmd_board(NS(what="add", name="Two", url="https://two.example/jobs", file=""))
        yield C.BOARDS, lambda: C.cmd_board(NS(what="remove", name="one", url="", file=""))
        yield C.ACCOUNTS, lambda: C.cmd_account(NS(site="jobs.two.example", company="", login="r", password_kept="", made_by="", verified=False, sign_in=""))
        yield C.RULE, lambda: C.rule_here(3, 7)
        yield C.RULE, lambda: C.cmd_allow(NS(what="stop"))

    def test_a_file_that_cannot_be_read_is_never_replaced(self):
        for i, (path, write) in enumerate(self.writers()):
            broken = b'{\n "goal": "years of work",\n "min_fit": 70,,\n}'
            with self.subTest(i=i, file=os.path.basename(path)):
                with open(path, "wb") as f:
                    f.write(broken)
                try:
                    write()
                except C.Refused as ex:
                    self.assertRegex(str(ex), re_name(path) + ".*line 3")
                with open(path, "rb") as f:
                    self.assertEqual(f.read(), broken)
            C.wj(path, FILES[path])

    def test_a_file_that_is_not_there_yet_is_no_error(self):
        os.remove(C.prof("facts.json"))
        self.assertEqual(C.facts(), {})
        self.put("facts", FACTS)
        self.assertEqual((C.facts(), before("facts.json")), (FACTS, []))

    def test_a_change_keeps_the_copy_it_replaces_and_no_change_keeps_none(self):
        self.put("facts", {**FACTS, "phone": "1"})
        self.put("facts", {**FACTS, "phone": "1"})
        self.put("facts", {**FACTS, "phone": "2"})                     # in the same second as the first
        self.assertEqual([C.rj(p, None).get("phone") for p in before("facts.json")], [None, "1"])
        S.api("PUT", "/api/profile/style", {}, {"text": "- short"})
        S.api("PUT", "/api/profile/style", {}, {"text": "- shorter"})
        self.assertEqual([os.path.getsize(p) for p in before("style.md")], [len("- short")])
        for i in range(40):
            self.put("layout", {"accent": f"#0000{i:02d}"})
        self.assertEqual(len(before("layout.json")), 30)
        self.assertEqual(C.rj(before("layout.json")[-1], None), {"accent": "#000038"})
        self.assertEqual(len(before("facts.json")), 2)                 # each file has its own thirty

    def test_every_writer_keeps_the_copy(self):
        for i, (path, write) in enumerate(self.writers()):
            with self.subTest(i=i, file=os.path.basename(path)):
                shutil.rmtree(C.prof("before"), ignore_errors=True)
                write()
                self.assertEqual([C.rj(p, None) for p in before(os.path.basename(path))], [FILES[path]])
            C.wj(path, FILES[path])

    def test_a_page_that_was_read_long_ago_changes_only_what_it_sends(self):
        self.put("criteria", {"goal": "work in purchasing"}, "PATCH")            # the agent, meanwhile
        self.put("criteria", {"min_fit": 65}, "PATCH")                           # the page, with what it changed
        self.assertEqual(C.criteria(), {**CRITERIA, "goal": "work in purchasing", "min_fit": 65})
        self.put("projects", {"interests": {"Chess": "Plays."}}, "PATCH")
        self.assertEqual(C.rj(C.PROJECTS, None), {"projects": {"Garden": "A garden plan."}, "interests": {"Chess": "Plays."}})
        self.put("layout", {"accent": "#112233", "nonsense": 1}, "PATCH")
        self.assertEqual(C.layout(), {"design": "classic", "accent": "#112233"})
        with self.assertRaises(S.Bad):
            self.put("criteria", {"min_fit": 400}, "PATCH")
        with self.assertRaises(S.Bad):
            self.put("answers", {"work_permit": "yes"}, "PATCH")

    def test_what_only_their_switches_set_is_not_set_with_the_criteria(self):
        P.set_alone("accounts", False)
        P.set_alone("answers", False)
        now = C.criteria()
        for method in ("PUT", "PATCH"):                                          # the page read them when both were on
            self.put("criteria", {**CRITERIA, "mail": {"host": "x.example"}, "min_fit": 61}, method)
            self.assertEqual(C.criteria(), {**now, "min_fit": 61})
        P.set_mail("", "")
        self.put("criteria", CRITERIA)
        self.assertNotIn("mail", C.criteria())

    def test_two_at_once_never_leave_half_a_file(self):
        errors = []

        def one(k):
            for i in range(30):
                try:
                    C.wj(C.LAYOUT, {"design": k * 2000})
                    if C.layout()["design"] not in ("a" * 2000, "b" * 2000):
                        errors.append("mixed")
                except Exception as ex:
                    errors.append(ex)
        ts = [threading.Thread(target=one, args=(k,)) for k in "ab"]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(errors, [])


class Copies(unittest.TestCase):
    def test_one_copy_a_day_of_the_postings_and_the_last_seven(self):
        home = tempfile.mkdtemp(prefix="jobs-db-")
        db, folder = os.path.join(home, "jobs.db"), os.path.join(home, "backup")
        store.snapshot(db, folder)                                     # nothing to copy yet
        self.assertFalse(os.path.exists(folder))
        store.save(db, [store.Row({"id": "a" * 12, "state": "new", "title": "Planner", "company": "Acme", "location": "Bern", "found": 1})])
        os.makedirs(folder)
        for d in range(1, 9):
            open(os.path.join(folder, f"jobs 2020-01-0{d}.db"), "w").close()
        store.snapshot(db, folder)
        names = sorted(os.listdir(folder))
        self.assertEqual((len(names), names[0]), (7, "jobs 2020-01-03.db"))
        self.assertEqual(store.every(os.path.join(folder, names[-1])), store.every(db))
        store.save(db, [store.Row({"id": "b" * 12, "state": "new", "title": "Buyer", "company": "Acme", "location": "Bern", "found": 2})])
        store.snapshot(db, folder)                                     # the day's first copy stays
        self.assertEqual(len(store.every(os.path.join(folder, names[-1]))), 1)

    def test_a_copy_that_fails_stops_nothing(self):
        home = tempfile.mkdtemp(prefix="jobs-db-")
        db = os.path.join(home, "jobs.db")
        with open(db, "wb") as f:
            f.write(b"not a database" * 100)
        store.snapshot(db, os.path.join(home, "backup"))
        self.assertFalse(any(n.endswith(".db") for n in os.listdir(os.path.join(home, "backup"))))


def re_name(path):
    return os.path.basename(path).replace(".", r"\.")


if __name__ == "__main__":
    unittest.main()
