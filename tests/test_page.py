"""python -m unittest tests.test_page      the page itself, in the Chrome or Edge on this computer, on invented data: every page
opens, a late answer never takes the place of another page, nothing typed is lost, and the keyboard reaches everything.
Nothing here asks an AI, opens a form or leaves this computer."""
import contextlib, datetime as dt, json, os, re, shutil, sys, tempfile, threading, time, unittest
from unittest import mock

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
os.environ.pop("JOBS_HOST", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import ai, assist as A, autopilot as P, core as C, server as S, store, work, writer as W      # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

CRITERIA = {"goal": "Planning in a company that makes something, in a team that uses data.", "country": {"name": "Switzerland", "code": "CH"}, "min_fit": 70, "no_own_sites": True,
            "rubric": [{"key": "work", "name": "The work", "weight": 45, "guide": "10: planning with data every day. 0: none."}, {"key": "sector", "name": "Sector", "weight": 20, "guide": "10: food. 0: anything else."},
                       {"key": "reach", "name": "Within reach", "weight": 35, "guide": "10: asks what they have. 0: far too senior."}],
            "exclude": ["night shifts only"], "not": ["intern "], "title_any": ["planner", "analyst", "buyer", "manager"], "places": ["Bern", "Basel", "Zurich"], "searches": ["supply planner"], "languages": ["en"]}
FACTS = {"name": "Robin Example", "location": "Bern, Switzerland", "email": "robin@example.org", "phone": "+41 00 000 00 00", "skills": {"Tools": ["Excel", "SQL"]},
         "experience": [{"employer": "Northwind Foods", "place": "Bern", "period": "2022 - Present", "roles": [{"title": "Planner", "period": "2022 - Present", "bullets": ["Planned 40 products", "Cut waste"]}]}],
         "education": [{"title": "Example School - BSc", "period": "2018 - 2021", "bullets": []}]}
PLACES = {"Bern, Switzerland": (46.95, 7.44), "Basel, Switzerland": (47.56, 7.59), "Zurich, Switzerland": (47.37, 8.54), "Lausanne, Switzerland": (46.52, 6.63), "Geneva, Switzerland": (46.2, 6.14)}
OUTLINE = [[5.9, 46.1], [7.0, 45.9], [8.4, 45.9], [9.0, 45.8], [10.4, 46.6], [9.6, 47.4], [8.5, 47.8], [7.5, 47.6], [6.0, 46.4], [5.9, 46.1]]
FIRMS = ["Alpen Foods", "Birch Pharma", "Cobalt Logistics", "Delta Dairy", "Elm Medical", "Fjord Trading", "Granite Retail", "Helio Energy", "Iris Labs", "Juniper Watches"]
TITLES = ["Supply Planner", "Demand Planning Analyst", "Senior Buyer", "Supply Chain Data Analyst (80-100%)", "Operations Manager, Planning and Inventory Excellence", "S&OP Manager", "Inventory Analyst"]
WHY = ["Weekly planning with SQL in a food company; asks for three years, you have four. German is a plus, not a must.", "Half of it is planning, the other half is reporting for finance.", "The work you asked for, but the team is new and the role may change."]
TEXT = "We make things people use every day, and we are looking for a planner.\n\nYour tasks\n- Build the weekly plan with sales and the plant\n- Improve the forecast\n\nWhat you bring\n- Three years in planning\n- SQL or Python\n\n" * 3
ASKS = [{"question": "What is your level of German?", "kind": "choice", "options": ["A1", "B2", "C1"], "theirs": False}, {"question": "Why do you want to work here?", "kind": "write", "options": [], "theirs": False}]
# state, how many, and what else such a posting holds
SEED = [("fit", 24, {}), ("ready", 3, {"form_checked": "2026-01-02"}), ("ready", 1, {"form_checked": "2026-01-02", "form_questions": ASKS}), ("ready", 1, {}), ("ready", 1, {"url": "https://www.linkedin.com/jobs/view/1"}),
        ("needs_him", 2, {"needs": "a code was mailed to you", "needs_at": "https://example.org/apply"}), ("new", 6, {}), ("skipped", 12, {})]
SENT = [("applied", 14), ("applied", 2), ("replied", 5), ("interview", 6), ("offer", 20), ("closed", 30)]
PAGES = ["today", "jobs", "passed", "judge", "autopilot", "pipeline", "sources", "profile/about", "profile/want", "profile/look", "profile/applying", "profile/ai"]
WEAK = """() => {
  const rgb = (c) => { const m = c.match(/[\\d.]+/g).map(Number); return c.startsWith("color(") ? [...m.slice(0, 3).map((x) => x * 255), m[3] ?? 1] : [m[0], m[1], m[2], m[3] ?? 1]; };
  const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const behind = (el) => { const all = []; for (; el; el = el.parentElement) { const c = rgb(getComputedStyle(el).backgroundColor); if (c[3]) { all.push(c); if (c[3] === 1) break; } } return all.reverse().reduce((a, c) => over(c, a), [255, 255, 255, 1]); };
  const light = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const out = new Set();
  for (const el of document.querySelectorAll("body *")) {
    if (el.closest("svg, .mini, :disabled, iframe, select") || ![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) || !el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
    const s = getComputedStyle(el), bg = behind(el), a = light(over(rgb(s.color), bg)), b = light(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const large = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && +s.fontWeight >= 700);
    if (ratio < (large ? 3 : 4.5)) out.add(`${ratio.toFixed(2)} ${el.tagName}.${el.className} ${el.textContent.trim().slice(0, 40)}`);
  }
  return [...out];
}"""
NAMELESS = """() => [...document.querySelectorAll("input:not([type=file]), select, textarea, button, a[href], iframe")].filter((el) => el.checkVisibility()).filter((el) => {
  const said = el.getAttribute("aria-label") || el.title || [...(el.labels || [])].map((l) => l.textContent).join("") || (/INPUT|SELECT|TEXTAREA|IFRAME/.test(el.tagName) ? "" : el.textContent);
  return !said.trim() || said === el.placeholder || !/[\\p{L}\\p{N}]/u.test(said); }).map((el) => el.outerHTML.slice(0, 120))"""
OUT_OF_REACH = """() => { const can = "a[href], button, input, select, textarea, summary, label, [tabindex]";
  return [...document.querySelectorAll("#main *, #panel *")].filter((el) => el.checkVisibility() && getComputedStyle(el).cursor === "pointer" && getComputedStyle(el.parentElement).cursor !== "pointer" && !el.closest(can) && !el.querySelector(can))
    .concat([...document.querySelectorAll(".t1")].filter((el) => el.checkVisibility() && !el.closest(can))).map((el) => el.outerHTML.slice(0, 120)); }"""


def seed(profile=True):
    """a job search somebody invented could have: every stage has at least one posting"""
    for n in ("accounts.json", "rule.json", "auto.json", "rounds.json", "settings.json", "interview.json"):
        if os.path.exists(C.data(n)):
            os.remove(C.data(n))
    with contextlib.closing(store.connect(C.LEDGER)) as db:
        db.execute("DELETE FROM postings")
    shutil.rmtree(C.PROFILE, ignore_errors=True)
    C.cmd_setup(None)
    C.wj(C.data("update.json"), {"at": int(time.time()) + 10 ** 7, "version": "1.0", "behind": 0})
    if not profile:
        return
    C.wj(C.prof("criteria.json"), CRITERIA)
    C.wj(C.prof("facts.json"), FACTS)
    C.wj(C.PROJECTS, {"projects": {"Garden": "A small planner for a shared garden."}, "interests": {}})
    C.wj(C.ANSWERS, {"work_permit": "C permit", "notice_period": "3 months", "earliest_start": "in spring", "salary_expectation": "ask me", "_questions": {}})
    C.wj(C.data("geo.json"), {**{k: {"at": list(v), "cc": "ch", "country": "Switzerland"} for k, v in PLACES.items()}, "border:ch": [OUTLINE]})
    rows, i, day = C.ledger(), 0, lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat()

    def put(state, more):
        nonlocal i
        e, _ = C.put(rows, more.pop("url", f"https://boards.greenhouse.io/x{i}/jobs/{1000 + i}"), TITLES[i % 7] + (f" {i}" if i > 6 else ""), FIRMS[i % 10], list(PLACES)[(3 * i + i // 7) % 5], "test", TEXT)
        sc = {"work": 10 - i % 4, "sector": 5 + i % 6, "reach": 10 - i % 3}
        e.update({"state": state, "found": int(time.time()) - 5 * 3600 * i, **({} if state == "new" else {"scores": sc, "fit": round(4.5 * sc["work"] + 2 * sc["sector"] + 3.5 * sc["reach"]), "why": WHY[i % 3]}), **more})
        if state in ("ready", "needs_him"):
            folder = os.path.join(C.HOME, "applications", e["id"])
            os.makedirs(folder, exist_ok=True)
            for n in ("CV", "Letter"):
                with open(os.path.join(folder, f"Robin_Example_{n}.pdf"), "wb") as f:
                    f.write(b"%PDF-1.4\n")
            e.update({"folder": folder, "cv": os.path.join(folder, "Robin_Example_CV.pdf"), "letter": os.path.join(folder, "Robin_Example_Letter.pdf")})
        i += 1
    for state, n, more in SEED:
        for _ in range(n):
            put(state, dict(more))
    for stage, ago in SENT:
        put("applied", {"applied_on": day(ago), "by": "by hand, marked in the app", "stage": stage, "history": [{"at": day(ago), "what": "applied", "note": ""}] + ([] if stage == "applied" else [{"at": day(ago - 2), "what": stage, "note": ""}]),
                        **({"when": day(-4)} if stage == "interview" else {"outcome": "rejected"} if stage == "closed" else {})})
    C.save_ledger(rows)


@unittest.skipUnless(sync_playwright, "needs the playwright package")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        for channel in ("chrome", "msedge", None):
            try:
                cls.browser = cls.pw.chromium.launch(**({"channel": channel} if channel else {}))
                break
            except Exception:
                cls.browser = None
        if not cls.browser:
            cls.pw.stop()
            raise unittest.SkipTest("needs Chrome or Edge")
        cls.srv = S.Server(("127.0.0.1", 0), S.Handler)
        cls.srv.handle_error = lambda *a: None                                          # a page that was left hangs up on its answer
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}/"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.slow, real = {}, S.api
        for name, value in {"ready": lambda: True, "name": lambda: "Stand-in", "chosen": lambda: ("claude", True), "here": lambda which: False}.items():
            mock.patch.object(ai, name, value).start()
        mock.patch.object(ai, "said", side_effect=AssertionError("no AI is asked here")).start()

        def late(method, path, q, body):
            time.sleep(self.slow.get(path, 0))
            return real(method, path, q, body)
        mock.patch.object(S, "api", late).start()
        work.STATE.clear()
        seed()
        self.context = self.browser.new_context(viewport={"width": 1440, "height": 900})
        self.addCleanup(self.context.close)
        self.context.set_default_timeout(5000)
        self.context.route(lambda url: url.startswith("http") and not url.startswith(self.base), lambda r: self.wrong.append("asked for " + r.request.url) or r.abort())
        self.wrong = []
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda e: self.wrong.append(str(e)))
        self.page.goto(self.base + "?t=" + S.token())

    def tearDown(self):
        self.assertEqual(self.wrong, [])

    def go(self, where):
        self.page.evaluate("w => new Promise((ok) => { if (location.hash === '#' + w) ok(); addEventListener('hashchange', () => ok(), { once: true }); location.hash = w; })", where)
        self.settled()

    def settled(self):
        self.page.wait_for_function("() => !document.querySelector('[aria-busy=true]')")

    def id_of(self, key):
        return next(e["id"] for e in C.ledger() if e["state"] in C.OPEN_FITS and P.stage_of(e)[0] == key)

    def text(self, where="#main"):
        return self.page.locator(where).inner_text()

    def test_why_documents_were_not_written_is_said_until_they_are(self):
        for key, tailored, said in (("documents", 0, True), ("questions", 2, False), ("go", 0, True)):          # the last: older documents, and a refusal since
            jid = self.id_of(key)
            rows, e = C.find(jid)
            e.update({"write_failed": {"at": 1, "why": "a title that is not theirs"}, "tailored": tailored})
            C.save_ledger(rows)
            self.go(f"jobs/{jid}")
            self.page.wait_for_selector("#main h3:has-text('Documents')")
            self.assertEqual("a title that is not theirs" in self.text(), said, (key, tailored))

    # ------------------------------------------------------------ every page

    def test_every_page_opens_and_can_be_read_and_reached(self):
        ready = self.id_of("questions")
        for theme in ("light", "dark"):
            self.page.emulate_media(color_scheme=theme)
            for where in [*PAGES, f"jobs/{ready}", f"pipeline/{next(e['id'] for e in C.ledger() if e['state'] == 'applied')}"]:
                with self.subTest(theme=theme, page=where):
                    self.go(where)
                    self.assertGreater(len(self.text()), 60)
                    self.assertNotIn("undefined", self.text())
                    self.assertEqual(self.page.evaluate(WEAK), [])
                    if theme == "light":
                        self.assertEqual(self.page.evaluate(NAMELESS), [])
                        self.assertEqual(self.page.evaluate(OUT_OF_REACH), [])

    def test_no_page_is_wider_than_a_narrow_window(self):
        for width in (375, 768, 1024):
            self.page.set_viewport_size({"width": width, "height": 800})
            for where in [*PAGES, "jobs/" + self.id_of("go")]:
                with self.subTest(width=width, page=where):
                    self.go(where)
                    self.assertLessEqual(self.page.evaluate("() => document.documentElement.scrollWidth"), width)

    # ------------------------------------------------------------ late answers

    def test_a_late_page_does_not_take_the_place_of_the_next(self):
        self.go("today")
        self.slow["/api/autopilot"] = 0.6
        self.page.get_by_role("button", name="Autopilot").click()
        self.page.get_by_role("button", name="Sources").click()
        self.page.wait_for_selector("h1:text('Where it looks')")
        time.sleep(0.8)
        self.assertIn("Where it looks", self.text())

    def test_a_late_posting_does_not_take_the_place_of_the_next(self):
        sent = [e for e in C.ledger() if e["state"] == "applied"]
        self.go("pipeline")
        self.slow["/api/postings/" + sent[0]["id"]] = 0.6
        for e in sent[:2]:
            self.page.evaluate("w => { location.hash = w }", "pipeline/" + e["id"])
        self.page.wait_for_selector(f"#panel h2:text-is('{sent[1]['title']}')")
        time.sleep(0.8)
        self.assertIn(sent[1]["title"], self.text("#panel h2"))
        self.page.keyboard.press("Escape")
        self.page.evaluate("w => { location.hash = w }", "pipeline/" + sent[0]["id"])
        self.page.evaluate("() => { location.hash = 'pipeline' }")                      # closed again before it came
        time.sleep(0.8)
        self.assertFalse(self.page.locator("#panel").is_visible())

    # ------------------------------------------------------------ nothing typed is lost

    def test_a_save_sends_only_what_was_changed(self):
        self.go("profile/want")
        C.wj(C.prof("criteria.json"), {**C.criteria(), "exclude": ["night shifts only", "said to the agent meanwhile"]})
        self.page.get_by_label("Your level").fill("four years")
        self.page.get_by_role("button", name="Save", exact=True).click()
        self.page.wait_for_selector("#toast.on")
        self.assertEqual((C.criteria()["experience"], C.criteria()["exclude"][-1]), ("four years", "said to the agent meanwhile"))
        self.go("sources")
        C.wj(C.prof("criteria.json"), {**C.criteria(), "min_fit": 61})
        self.page.get_by_label("eFinancialCareers").check()
        self.page.wait_for_function("() => document.getElementById('toast').textContent.includes('is read on every search')")
        self.assertEqual((C.criteria()["min_fit"], C.criteria()["sources"]), (61, {"efinancialcareers": True}))

    def test_what_is_typed_on_the_profile_stays_until_it_is_saved_or_given_up(self):
        said = []
        self.page.on("dialog", lambda d: said.append(d.message) or (d.accept() if len(said) > 1 else d.dismiss()))
        self.go("profile/about")
        self.page.get_by_label("Where you live").fill("Thun")
        self.page.evaluate("() => render()")                                            # work in the background ended, a file was added
        self.settled()
        self.assertEqual(self.page.get_by_label("Where you live").input_value(), "Thun")
        with self.page.expect_event("dialog"):
            self.page.get_by_role("button", name="Today").click()
        self.page.wait_for_url("**#profile/about")
        self.assertEqual((len(said), self.page.get_by_label("Where you live").input_value()), (1, "Thun"))
        self.page.get_by_role("button", name="Today").click()
        self.page.wait_for_selector("h1:text('Robin')")
        self.go("profile/about")
        self.assertEqual((len(said), self.page.get_by_label("Where you live").input_value()), (2, "Bern, Switzerland"))

    def draft(self, place, made):
        C.wj(os.path.join(A.PROPOSALS, "criteria.json"), {**CRITERIA, "goal": f"Planning, near {place}.", "places": [place], "made": made, "questions": []})

    def test_a_newer_draft_takes_the_place_of_the_one_being_corrected(self):
        card = self.page.locator(".proposal")
        self.page.route("**/api/interview", lambda r: r.abort())                                 # the conversation looks for drafts as well: here only the page does
        self.draft("Thun", 1)
        self.go("profile/want")
        card.get_by_label("Places a posting may name").fill("Bern, Thun")
        self.page.evaluate("() => { document.activeElement.blur(); return render(); }")
        self.assertEqual(card.get_by_label("Places a posting may name").input_value(), "Bern, Thun")     # the same draft: what they corrected stays
        self.draft("Lausanne", 2)
        card.get_by_role("button", name="Accept").click()                                        # before the page knew of it
        self.page.wait_for_function("() => /newer draft/i.test(document.getElementById('toast').textContent)")
        self.assertNotIn("Lausanne", json.dumps(C.criteria()))
        self.settled()
        self.assertEqual(card.get_by_label("Places a posting may name").input_value(), "Lausanne")
        card.get_by_label("Places a posting may name").fill("Lausanne, Bern")
        self.draft("Geneva", 3)
        self.page.evaluate("() => { document.activeElement.blur(); return render(); }")           # work in the background ended
        self.assertIn("newer draft", self.text("#toast.on"))
        self.assertEqual(card.get_by_label("Places a posting may name").input_value(), "Geneva")
        card.get_by_role("button", name="Accept").click()
        self.page.wait_for_function("() => document.getElementById('toast').textContent.includes('Your search is set')")
        self.assertEqual((C.criteria()["goal"], C.criteria()["places"]), ("Planning, near Geneva.", ["Geneva"]))

    def test_a_half_typed_job_and_a_half_typed_answer_survive_escape(self):
        self.go("today")
        self.page.get_by_role("button", name="Add a job I found").click()
        self.page.get_by_label("Role").fill("Planner at a dairy")
        self.page.keyboard.press("Escape")
        self.assertFalse(self.page.locator("#panel").is_visible())
        self.page.get_by_role("button", name="Add a job I found").click()
        self.assertEqual(self.page.get_by_label("Role").input_value(), "Planner at a dairy")
        self.page.keyboard.press("Escape")
        self.go("jobs/" + self.id_of("questions"))
        self.page.get_by_label("Why do you want to work here?").fill("I plan things")
        self.go("jobs/" + self.id_of("go"))
        self.go("jobs/" + self.id_of("questions"))
        self.assertEqual(self.page.get_by_label("Why do you want to work here?").input_value(), "I plan things")

    # ------------------------------------------------------------ what went wrong is said

    def test_a_failure_stays_until_it_is_read(self):
        self.go("today")
        self.page.get_by_role("button", name="Add a job I found").click()
        self.page.clock.install()
        self.page.get_by_role("button", name="Add", exact=True).click()
        self.page.wait_for_selector("#toast.on")
        self.page.clock.run_for(20000)
        self.assertIn("needs at least a title and a company", self.text("#toast.on"))
        self.page.locator("#toast").get_by_role("button", name="Close").click()
        self.assertEqual(self.page.locator("#toast.on").count(), 0)

    def test_a_preview_that_cannot_be_drawn_says_why(self):
        with mock.patch.object(C, "preview", side_effect=C.Refused("the preview could not be drawn: no pen")):
            self.go("profile/look")
            self.page.wait_for_selector("text=no pen")
            self.assertEqual(self.page.locator("iframe").count(), 0)

    def test_an_app_that_is_down_says_how_to_start_it_and_comes_back(self):
        self.go("today")
        self.page.route("**/api/**", lambda r: r.abort())
        self.page.evaluate("() => render()")
        self.page.wait_for_selector("text=start.bat")
        self.page.unroute("**/api/**")
        self.page.wait_for_selector("h1:text('Robin')")

    # ------------------------------------------------------------ the jobs

    def test_the_list_and_the_posting_stand_side_by_side(self):
        self.go("jobs")
        rows = self.page.locator("#jobs .job")
        self.assertEqual(rows.count(), 32)
        self.page.wait_for_selector("#pane h2")                                         # the best fit is open already
        self.assertIn(rows.nth(0).locator(".t1").inner_text(), self.text("#pane h2"))
        rows.nth(0).focus()
        self.page.keyboard.press("ArrowDown")
        self.page.wait_for_function("t => document.querySelector('#pane h2').textContent === t", arg=rows.nth(1).locator(".t1").inner_text())
        self.page.keyboard.press("k")
        self.page.wait_for_function("t => document.querySelector('#pane h2').textContent === t", arg=rows.nth(0).locator(".t1").inner_text())
        self.page.go_back()                                                              # stepping through the list is one place to go back from
        self.page.wait_for_selector("h1:text('Robin')")

    def test_every_stage_has_its_one_next_step(self):
        for key, name, step in (("documents", "To decide", "Write CV and letter"), ("questions", "Questions", "Save"), ("needs_you", "Needs you", "Fill in, I press send"),
                                ("to_check", "Form not read yet", "Fill in, I press send"), ("go", "Ready to send", "Send it for me"), ("by_hand", "Apply yourself", "Apply on their site")):
            with self.subTest(stage=key):
                self.go("today")
                self.go("jobs")
                self.page.locator("#stages").get_by_role("button", name=re.compile("^" + name)).click()
                self.assertEqual(self.page.locator("#jobs .job").count(), sum(1 for e in C.ledger() if e["state"] in C.OPEN_FITS and P.stage_of(e)[0] == key))
                self.page.wait_for_selector(f"#pane .primary:text-is('{step}')")
                self.assertEqual(self.page.locator("#pane .next .primary").count(), 0 if key == "questions" else 1)
                self.assertEqual(self.page.locator("#pane").get_by_text("Send it for me").count(), 1 if key == "go" else 0)       # never offered for a form nobody has read
                self.page.locator("#stages").get_by_role("button", name=re.compile("^All")).click()

    def test_place_words_and_stage_narrow_the_same_list(self):
        self.go("jobs")
        self.page.locator("#places").get_by_role("button", name=re.compile("^Basel")).click()
        n = self.page.locator("#jobs .job").count()
        self.assertEqual(n, sum(1 for e in C.ledger() if e["state"] in C.OPEN_FITS and e["location"].startswith("Basel")))
        for b in self.page.locator("#stages button").all():
            if m := re.search(r"\d+", b.inner_text()):
                self.assertGreater(int(m[0]), 0)                                        # a filter that would show nothing is not offered
        self.page.get_by_role("button", name="Map").click()
        self.assertEqual(self.page.locator(".map .pin").count(), 5)
        self.page.get_by_label("Filter").fill("buyer")
        self.page.keyboard.press("Enter")
        self.page.wait_for_function("n => document.querySelectorAll('#jobs .job').length < n", arg=n)

    def test_all_that_were_asked_for_are_written(self):
        go, wrote = threading.Event(), []
        self.addCleanup(go.set)
        mock.patch.object(W, "write", lambda pid, lock=None, note=None: go.wait(10) and wrote.append(pid) or {"ok": True}).start()
        todo = [e["id"] for e in sorted(C.ledger(), key=lambda e: -(e.get("fit") or 0)) if e["state"] == "fit"]
        self.go("jobs")
        self.page.locator("#stages").get_by_role("button", name=re.compile("^To decide")).click()
        W.start(todo[1], None)                                                          # the assistant was asked for one of them meanwhile
        self.page.get_by_role("button", name="Write for the top three").click()
        self.page.wait_for_function("() => [...document.querySelectorAll('#jobs .job')].filter((row) => row.querySelector('.spin')).length === 3")
        self.page.once("dialog", lambda d: d.accept())
        self.page.get_by_role("button", name="Write for all 21").click()
        self.page.wait_for_function("() => [...document.querySelectorAll('#jobs .job')].filter((row) => row.querySelector('.spin')).length === 24")
        go.set()
        self.page.wait_for_function("() => !document.querySelector('#jobs .spin')")
        self.assertEqual(sorted(wrote), sorted(todo))

    def test_passing_one_over_opens_the_next(self):
        self.go("jobs")
        titles = self.page.locator("#jobs .job .t1").all_inner_texts()
        self.page.once("dialog", lambda d: d.accept("too far"))
        self.page.locator("#pane").get_by_role("button", name="Not for me").click()
        self.page.wait_for_function("t => document.querySelector('#pane h2').textContent === t", arg=titles[1])
        self.page.wait_for_function("n => document.querySelectorAll('#jobs .job').length === n", arg=len(titles) - 1)
        self.assertEqual(sum(1 for e in C.ledger() if e.get("why") == "declined by him: too far"), 1)

    def test_i_applied_can_be_undone_at_once_and_later(self):
        pid = self.id_of("go")
        for undo in (lambda: self.page.locator("#toast").get_by_role("button", name="Undo").click(),
                     lambda: (self.go("pipeline/" + pid), self.page.locator("#panel").get_by_role("button", name="Not applied after all").click())):
            self.go("jobs/" + pid)
            self.page.locator("#pane").get_by_role("button", name="I applied").click()
            self.page.wait_for_function("() => document.getElementById('toast').textContent.includes('Marked as applied')")
            self.assertEqual(C.find(pid)[1]["state"], "applied")
            undo()
            self.page.wait_for_function("() => /open again/i.test(document.getElementById('toast').textContent)")
            self.assertEqual((C.find(pid)[1]["state"], "applied_on" in C.find(pid)[1]), ("ready", False))
        for e in C.ledger():
            if e["state"] == "applied":                                                 # and never where there is a record to lose
                self.go("pipeline/" + e["id"])
                self.page.wait_for_selector(f"#panel h2:text-is('{e['title']}')")
                self.assertEqual(self.page.locator("#panel").get_by_role("button", name="Not applied after all").count(), 0)

    def test_a_question_is_answered_in_the_posting(self):
        pid = self.id_of("questions")
        self.go("jobs/" + pid)
        self.page.get_by_label("What is your level of German?").select_option("B2")
        self.page.locator("#pane").get_by_role("button", name="Save", exact=True).click()
        self.page.wait_for_function("() => !document.querySelector('#pane .asks').textContent.includes('level of German')")
        self.page.get_by_label("Why do you want to work here?").fill("I like planning.")
        self.page.get_by_role("button", name="Save my answer").click()
        self.page.wait_for_selector("#pane .primary:text-is('Send it for me')")
        self.assertEqual(P.stage_of(C.find(pid)[1])[0], "go")

    def test_nothing_is_sent_before_the_letter_is_beside_the_button(self):
        ran, pid = [], self.id_of("go")
        rows, e = C.find(pid)
        e["form_answers"] = {"Why us?": "Because I plan things."}
        C.save_ledger(rows)
        mock.patch.object(P, "one", lambda jid, **how: ran.append((jid, how.get("review"))) or {"say": "Applied."}).start()
        self.go("jobs/" + pid)
        self.page.locator("#pane").get_by_role("button", name="Send it for me").click()
        sheet = self.page.locator("#sheet")
        self.assertIn(f"/api/file/{pid}/Robin_Example_Letter.pdf", sheet.locator("iframe").get_attribute("src"))
        for part in ("boards.greenhouse.io", "Because I plan things.", "privacy notice", "from your profile"):
            self.assertIn(part, sheet.inner_text())
        self.assertEqual((ran, C.find(pid)[1].get("yes_at")), ([], None))
        sheet.get_by_role("button", name="Send it for me").click()
        self.page.wait_for_function("() => document.getElementById('toast').textContent.includes('Applied.')")
        self.assertEqual(ran, [(pid, False)])

    def test_only_the_ticked_ones_are_sent(self):
        ran, go = [], [e["id"] for e in sorted(C.ledger(), key=lambda e: -(e.get("fit") or 0)) if e["state"] == "ready" and P.stage_of(e)[0] == "go"]
        mock.patch.object(P, "one", lambda jid, **how: ran.append(jid) or {"id": jid, "result": "sent"}).start()
        self.go("today")
        self.page.get_by_role("button", name="Send these for me").click()
        sheet = self.page.locator("#sheet")
        self.assertEqual((sheet.locator("input[type=checkbox]").count(), sheet.get_by_role("link", name="Letter").count()), (3, 3))
        sheet.locator("input[type=checkbox]").nth(1).uncheck()
        sheet.get_by_role("button", name="Send 2 for me").click()
        self.page.wait_for_function("() => document.getElementById('toast').textContent.includes('2 of 2 sent')")
        self.assertEqual(ran, [go[0], go[2]])

    # ------------------------------------------------------------ somebody new

    def test_who_reads_what_is_written_here_is_said(self):
        self.go("profile/about")
        self.assertIn("sent to Stand-in", self.text("#main .drop"))
        self.page.locator("#dockfab").click()
        self.assertIn("sent to Stand-in", self.text(".dockfoot"))
        with mock.patch.object(ai, "here", lambda which: True):
            self.page.evaluate("() => render()")
            self.settled()
            self.assertNotIn("sent to", self.text("#main .drop") + self.text(".dockfoot"))
        with mock.patch.object(ai, "name", lambda: ""):
            self.page.evaluate("() => render()")
            self.settled()
            self.assertNotIn("sent to", self.text("#main .drop"))

    def test_setting_up_by_hand_comes_to_its_end(self):
        mock.patch.object(ai, "name", lambda: "").start()
        seed(profile=False)
        self.go("profile/want")
        self.assertEqual([x for x in self.page.locator("#main textarea, #main input[type=text]").evaluate_all("els => els.map((x) => x.value)") if x not in ("", "en")], [])       # instructions are no answers
        self.go("today")
        self.page.get_by_role("button", name="Find new jobs").click()
        self.assertIn("nothing to search for yet", self.text("#toast.on"))
        self.go("profile/applying")
        self.page.get_by_role("button", name="Done").click()
        self.page.wait_for_function("() => !location.hash.includes('applying')")

    def test_an_address_from_before_still_leads_there(self):
        self.go("shortlist/" + self.id_of("go"))
        self.page.wait_for_selector("#pane h2")


def tearDownModule():
    shutil.rmtree(C.HOME, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
