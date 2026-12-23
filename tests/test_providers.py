"""python -m unittest tests.test_providers      every AI the app can write with, against stand-ins on this computer:
nothing is sent to a real one, no key is real, nothing is paid."""
import json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import ai, core as C, flow, server, vault      # noqa: E402

KEY = "sk-test-not-a-real-key"
SEEN, PLAN = [], []                                   # what came in; what to answer: (code, body, headers)


class Side(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self):
        n = int(self.headers.get("Content-Length") or 0)
        SEEN.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": json.loads(self.rfile.read(n) or b"null")})
        code, body, more = PLAN.pop(0) if PLAN else (200, {}, {})
        data = json.dumps(body).encode()
        self.send_response(code)
        for k, v in more.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    do_GET = do_POST = answer


GPT = lambda text, **m: {"choices": [{"message": {"content": text}, "finish_reason": "stop", **m}], "usage": {"prompt_tokens": 100, "completion_tokens": 20}}


class Providers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Side)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.at = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        self.kept = {k: (vault.get, vault.put, vault.forget, vault.where) for k in ("v",)}["v"]
        box = self.box = {}
        vault.get, vault.put = (lambda home, n: box.get(n, "")), (lambda home, n, s: box.update({n: s}) or True)
        vault.forget, vault.where = (lambda home, n: box.pop(n, None)), (lambda: "a test box")
        self.rows = {k: dict(v) for k, v in ai.PROVIDERS.items()}
        for k, v in ai.PROVIDERS.items():
            if v.get("base"):
                v["base"] = self.at + ("" if k == "ollama" else "/v1")
        self.pauses, ai.PAUSES = ai.PAUSES, (0, 0)
        self.which, ai.shutil = ai.shutil, type("S", (), {"which": staticmethod(lambda n: None), "rmtree": staticmethod(ai.shutil.rmtree)})
        self.env = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY")}
        for f in (ai.SETTINGS, ai.USED):
            if os.path.exists(f):
                os.remove(f)
        ai._KEYS.clear(); ai._OUT.clear(); SEEN.clear(); PLAN.clear()

    def tearDown(self):
        vault.get, vault.put, vault.forget, vault.where = self.kept
        ai.PROVIDERS.update(self.rows)
        ai.PAUSES, ai.shutil = self.pauses, self.which
        os.environ.update({k: v for k, v in self.env.items() if v is not None})
        if os.path.exists(ai.SETTINGS):
            os.remove(ai.SETTINGS)
        ai._KEYS.clear()

    def test_nothing_that_costs_is_taken_by_itself(self):
        os.environ["OPENAI_API_KEY"] = KEY
        try:
            self.assertFalse(ai.ready())
            self.assertRaises(C.Refused, ai.ask, "hello")
            self.assertEqual(SEEN, [])
        finally:
            del os.environ["OPENAI_API_KEY"]

    def test_the_plan_on_this_computer_is_taken_by_itself(self):
        ai.shutil.which = staticmethod(lambda n: "x" if n == "codex" else None)
        self.assertEqual((ai.chosen(), ai.name()), (("codex", False), "Codex"))
        ai.shutil.which = staticmethod(lambda n: "x")
        self.assertEqual(ai.chosen()[0], "claude")
        C.wj(ai.SETTINGS, {"writer": "codex", "writer_model": "m1", "daily": {"on": True}})       # the settings of an earlier version
        self.assertEqual((ai.chosen()[0], ai.model("codex")), ("codex", "m1"))
        ai.choose("claude")
        self.assertEqual((ai.chosen(), C.rj(ai.SETTINGS, {})["daily"]), (("claude", True), {"on": True}))

    def test_anthropic(self):
        ai.choose("anthropic", secret=KEY)
        PLAN.append((200, {"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Hello"}], "stop_reason": "end_turn", "usage": {"input_tokens": 9, "output_tokens": 3}}, {}))
        self.assertEqual(ai.ask("Say hello"), "Hello")
        s = SEEN[0]
        self.assertEqual((s["path"], s["headers"]["x-api-key"], s["headers"]["anthropic-version"], s["body"]["model"]), ("/v1/messages", KEY, "2026-10-21", "claude-opus-5-5"))
        self.assertEqual((s["body"]["fallbacks"], s["headers"]["anthropic-beta"]), ("default", "server-side-fallback-2026-07-01"))
        self.assertEqual(ai.used()["anthropic"], {"asked": 1, "in": 9, "out": 3})
        ai.choose("anthropic", model="claude-haiku-5-5")
        PLAN.append((200, {"content": [{"type": "text", "text": "half"}], "stop_reason": "max_tokens"}, {}))
        with self.assertRaisesRegex(C.Refused, "cut off"):
            ai.ask("x")
        self.assertNotIn("fallbacks", SEEN[-1]["body"])
        PLAN.append((200, {"content": [], "stop_reason": "refusal"}, {}))
        with self.assertRaisesRegex(C.Refused, "declined"):
            ai.ask("x")

    def test_openai_openrouter_and_another_server(self):
        for which in ("openai", "openrouter", "other"):
            ai.choose(which, model="m", secret=KEY, address=self.at if which == "other" else None)
            PLAN.append((200, GPT("<think>let me see</think>\nHello"), {}))
            self.assertEqual(ai.ask("Say hello"), "Hello", which)
            self.assertEqual((SEEN[-1]["path"], SEEN[-1]["headers"]["authorization"], SEEN[-1]["body"]["messages"]), ("/v1/chat/completions", "Bearer " + KEY, [{"role": "user", "content": "Say hello"}]))
        PLAN.append((200, GPT("half", finish_reason="length"), {}))
        with self.assertRaisesRegex(C.Refused, "cut off"):
            ai.ask("x")

    def test_ollama_is_told_how_long_the_question_is(self):
        ai.choose("ollama", model="small")
        PLAN.extend([(200, {"model_info": {"x.context_length": 40960}}, {}), (200, {"message": {"content": "Hello"}, "prompt_eval_count": 5, "eval_count": 1}, {})])
        self.assertEqual(ai.ask("a" * 60000), "Hello")
        self.assertEqual((SEEN[-1]["path"], SEEN[-1]["body"]["options"], SEEN[-1]["body"]["stream"]), ("/api/chat", {"num_ctx": 32768}, False))
        PLAN.append((200, {"model_info": {"x.context_length": 8192}}, {}))
        with self.assertRaisesRegex(C.Refused, "too small"):
            ai.ask("a" * 60000)                       # it would have dropped the start of the question without a word

    def test_what_goes_wrong_is_said_in_words(self):
        ai.choose("openai", model="m", secret=KEY)
        busy, ok = (429, {"error": {"message": "slow down"}}, {"retry-after": "0"}), (200, GPT("Hello"), {})
        PLAN.extend([busy, busy, ok])
        self.assertEqual(ai.ask("x"), "Hello")                                    # waited for, and asked again
        for plan, says in (([(401, {"error": {"message": "bad key"}}, {})], "did not accept the key"), ([(404, {"error": {"message": "no model"}}, {})], "does not have"),
                           ([(429, {"error": {"code": "insufficient_quota", "message": "You exceeded your current quota"}}, {})], "no credit"), ([busy] * 3, "too much for now"),
                           ([(200, GPT("  "), {})], "empty answer"), ([(200, {"error": {"message": "provider down"}}, {})], "provider down")):
            SEEN.clear(); PLAN.clear(); PLAN.extend(plan)
            with self.assertRaisesRegex(C.Refused, says) as got:
                ai.ask("x")
            self.assertNotIn(KEY, str(got.exception))
            self.assertEqual(len(SEEN), len(plan))                                 # what cannot get better is not asked again
        ai.choose("other", model="m", address="http://127.0.0.1:9/v1")
        with self.assertRaisesRegex(C.Refused, "is it running"):
            ai.ask("x")

    def test_a_key_goes_nowhere_else(self):
        ai.choose("openai", model="m", secret=KEY)
        PLAN.append((307, {}, {"Location": self.at + "/elsewhere"}))
        self.assertRaises(C.Refused, ai.ask, "x")
        self.assertEqual(len(SEEN), 1)                                            # a redirect is not followed with the key
        ai.choose("other", secret=KEY, address=self.at + "/v1")
        self.assertIn("ai-other", self.box)
        ai.choose("other", address="http://192.168.1.5:1234/v1")
        self.assertNotIn("ai-other", self.box)                                    # another address: the key given for the old one is dropped
        for bad in ("http://example.org/v1", "ftp://127.0.0.1", "http://a:b@127.0.0.1/v1", "nonsense"):
            self.assertRaises(C.Refused, ai.choose, "other", address=bad)

    def test_the_key_is_never_given_back(self):
        r = server.api("POST", "/api/ai", {}, {"use": "openrouter", "key": KEY, "model": "m"})
        self.assertTrue(r["ready"])
        everything = json.dumps([r, server.api("GET", "/api/ai", {}, {}), ai.cmd([])])
        self.assertNotIn(KEY, everything)
        with open(ai.SETTINGS, encoding="utf-8") as f:
            self.assertNotIn(KEY, f.read())
        self.assertFalse(server.api("POST", "/api/ai", {}, {"use": "openrouter", "forget": True})["ready"])

    def test_a_key_without_a_model_leaves_the_old_one_at_work(self):
        ai.shutil.which = staticmethod(lambda n: "x" if n == "claude" else None)
        s = ai.choose("openai", secret=KEY)
        self.assertEqual((s["use"], s["ready"], ai.has_key("openai")), ("claude", True, True))
        self.assertEqual(ai.choose("openai", model="m")["use"], "openai")
        self.assertRaises(C.Refused, ai.choose, "codex")                         # not installed
        self.assertEqual(ai.chosen()[0], "openai")

    def test_what_they_offer(self):
        PLAN.append((200, {"data": [{"id": "b/paid", "name": "B", "pricing": {"prompt": "0.001"}}, {"id": "a/x:free", "name": "Z", "pricing": {"prompt": "0"}}]}, {}))
        self.assertEqual([(m["id"], m["free"]) for m in ai.models("openrouter")], [("a/x:free", True), ("b/paid", False)])
        ai.choose("openai", secret=KEY)
        PLAN.append((200, {"data": [{"id": "gpt-x"}, {"id": "gpt-x-audio"}, {"id": "text-embedding-3"}, {"id": "whisper-1"}]}, {}))
        self.assertEqual([m["id"] for m in ai.models("openai")], ["gpt-x"])
        PLAN.append((200, {"models": [{"name": "qwen:14b"}, {"name": "nomic-embed-text"}]}, {}))
        self.assertEqual([m["id"] for m in ai.models("ollama")], ["qwen:14b"])

    def two(self, backup="ollama"):
        ai.choose("openai", model="m", secret=KEY)
        ai.choose("ollama", model="qwen:14b")
        ai.choose("openai", model="m")
        ai.set_backup(backup)

    def test_why_it_failed(self):
        ai.choose("openai", model="m", secret=KEY)
        for plan, kind in ([(429, {"error": {"message": "slow down"}}, {"retry-after": "0"})] * 3, "quota"), ([(402, {"error": {"message": "pay"}}, {})], "quota"), ([(401, {"error": {"message": "no"}}, {})], "sign in"), \
                ([(503, {}, {"retry-after": "0"})] * 3, "unreachable"), ([(200, GPT(""), {})], "answer"), ([(200, GPT("half", finish_reason="length"), {})], "answer"):
            PLAN[:] = plan
            with self.assertRaises(C.Refused) as ex:
                ai.ask("x")
            self.assertEqual(ex.exception.kind, kind, plan)
        for said, kind in ("Claude AI usage limit reached|1790000000", "quota"), ("Invalid API key · Please run /login", "sign in"), ("API Error: Connection error.", "unreachable"), ("the model stopped", "answer"):
            self.assertEqual(ai.kind_of(said), kind, said)

    def test_the_backup_writes_while_the_main_one_is_out(self):
        self.two()
        out = (402, {"error": {"message": "no credit"}}, {})
        PLAN.extend([out, (200, {}, {}), (200, {"message": {"content": "Hello"}}, {})])
        self.assertEqual(ai.said("Say hello"), ("Hello", "Ollama, qwen:14b"))
        self.assertIn("OpenAI", ai.state()["out"])
        SEEN.clear()
        PLAN.extend([(200, {}, {}), (200, {"message": {"content": "Again"}}, {})])
        self.assertEqual(ai.ask("x"), "Again")
        self.assertNotIn("/v1/chat/completions", [s["path"] for s in SEEN])                 # for an hour the main one is not asked first
        when, why = ai._OUT["openai"]
        ai._OUT["openai"] = (when - 3601, why)
        PLAN.append((200, GPT("Back"), {}))
        self.assertEqual(ai.said("x"), ("Back", "OpenAI, m"))
        self.assertEqual(ai.state()["out"], "")

    def test_what_the_backup_is_not_for(self):
        self.two()
        PLAN.append((200, GPT(""), {}))
        self.assertRaises(C.Refused, ai.ask, "x")                                          # a bad answer is not an AI that is out
        PLAN.append((401, {"error": {"message": "no"}}, {}))
        with self.assertRaises(C.Refused) as ex:
            ai.ask("x", backup=False)                                                      # scoring waits for the main one
        self.assertIn("OpenAI", str(ex.exception))
        self.assertNotIn("/api/chat", [s["path"] for s in SEEN])
        PLAN.extend([(401, {"error": {"message": "no"}}, {}), (200, {}, {}), (500, {"error": "broke"}, {}), (500, {"error": "broke"}, {}), (500, {"error": "broke"}, {})])
        with self.assertRaises(C.Refused) as ex:
            ai.ask("x")
        self.assertIn("OpenAI", str(ex.exception))
        self.assertIn("Ollama", str(ex.exception))                                         # both said

    def test_what_stays_on_this_computer_never_goes_out_as_a_backup(self):
        ai.choose("openai", model="m", secret=KEY)
        ai.choose("ollama", model="qwen:14b")
        self.assertRaises(C.Refused, ai.set_backup, "openai")
        self.assertRaises(C.Refused, ai.set_backup, "ollama")                              # itself
        ai.choose("openai", model="m")
        ai.set_backup("ollama")
        ai.choose("ollama", model="gpt-oss:120b-cloud")                                    # runs at Ollama's, not here
        self.assertFalse(ai.here("ollama"))
        ai.choose("other", model="m", address="https://models.example.org/v1")
        self.assertFalse(ai.here("other"))
        ai.choose("other", address=self.at + "/v1")
        self.assertTrue(ai.here("other"))
        ai.choose("openrouter", model="m", secret=KEY)
        ai.choose("openai", model="m")
        ai.set_backup("openrouter")
        ai.choose("other", model="m")                                                      # the main one is local now: the old backup is not asked
        PLAN.extend([(401, {"error": {"message": "no"}}, {})])
        SEEN.clear()
        self.assertRaises(C.Refused, ai.ask, "x")
        self.assertEqual(len(SEEN), 1)

    def test_ollama_scores_one_posting_a_question_in_a_given_shape(self):
        ai.choose("ollama", model="qwen:14b")
        os.makedirs(C.PROFILE, exist_ok=True)
        C.wj(C.prof("criteria.json"), {"goal": "planning", "min_fit": 70, "rubric": [{"key": "work", "name": "Work", "weight": 1, "guide": "g"}]})
        rows = []
        for n in range(2):
            C.put(rows, f"https://example.org/{n}", f"Planner {n}", f"Works {n}", "Bern", "test", "We plan.")
        C.save_ledger(rows)
        for e in rows:
            PLAN.extend([(200, {}, {}), (200, {"message": {"content": json.dumps({"judgements": [{"id": e["id"], "scores": {"work": 9}, "out": "", "why": "planning"}]})}}, {})])
        self.assertEqual(flow.judge_new()["judged"], 2)
        asked = [s["body"] for s in SEEN if s["path"] == "/api/chat"]
        self.assertEqual(len(asked), 2)
        self.assertEqual(asked[0]["format"]["properties"]["judgements"]["items"]["properties"]["scores"]["required"], ["work"])
        self.assertEqual(asked[0]["keep_alive"], "1m")
        self.assertEqual({e["judged_by"] for e in C.ledger()}, {"Ollama, qwen:14b"})
        self.assertEqual(server.posting(rows[0]["id"])["judged_by"], "Ollama, qwen:14b")

    def test_an_ollama_that_ignores_the_shape_is_to_be_updated(self):
        for v, old in ("0.30.10", True), ("0.31.2", False), ("0.40.0", False), ("1.0.0-rc1", False):
            PLAN.append((200, {"version": v}, {}))
            self.assertEqual("0.31.2" in ai.old("ollama"), old, v)
        self.assertEqual(ai.old("openai"), "")

    def test_trying_it(self):
        ai.choose("openai", model="m", secret=KEY)
        PLAN.append((200, GPT('```json\n{"ready": true}\n```'), {}))
        self.assertTrue(ai.test()["works"])
        PLAN.append((200, GPT("Sure! I am ready."), {}))
        self.assertRaises(C.Refused, ai.test)


if __name__ == "__main__":
    unittest.main()
