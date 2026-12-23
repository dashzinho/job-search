"""Whose words the app writes with. Everything that needs a model asks here, one question at a time: text in, text out,
no tools. Nothing else in the app knows which model it is.

    ask(prompt)     the answer, or Refused with a reason a person can act on, and its kind (OUT)
    said(prompt)    the answer and who gave it: the one they chose, or their backup while that one is out
    ready()         is there one that can be asked?
    name()          what it is called, for a sentence ("" when there is none)
    state()         every choice there is, for the page. Never a key, only whether there is one
    choose(...)     the person's choice (their page only: a key may cost them money)
    models(which)   what it offers, to pick from

Three kinds:
- their plan: Claude Code (`claude`) or Codex (`codex`), installed here and signed in by them. Taken by itself when
  nothing was chosen, because it costs nothing more;
- a key of theirs: Anthropic, OpenAI, OpenRouter. Paid by use, so never taken by itself, only when chosen. The key is
  kept by vault.py, never in a settings file, a log or an answer of this app;
- a model on their own computer: Ollama, or any server that speaks the OpenAI way (LM Studio, llama.cpp, vLLM).
  Free, and nothing leaves the computer.

One provider is one row of PROVIDERS and, when it speaks its own way, one function in SPEAK. Plain HTTP and no library
of theirs, so that nobody has to install one."""
import datetime as dt, ipaddress, json, os, re, shutil, subprocess, tempfile, threading, time, urllib.error, urllib.parse, urllib.request

from . import core as C, log, vault

PROVIDERS = {
    "claude": {"name": "Claude Code", "kind": "plan", "what": "Your Claude plan, through Claude Code on this computer. No extra cost."},
    "codex": {"name": "Codex", "kind": "plan", "what": "Your ChatGPT plan, through Codex on this computer. No extra cost."},
    "anthropic": {"name": "Anthropic", "kind": "key", "speaks": "anthropic", "base": "https://api.anthropic.com/v1", "env": "ANTHROPIC_API_KEY", "model": "claude-opus-5-5",
                  "get": "https://platform.claude.com/settings/keys", "what": "A Claude model with a key of yours, paid by use."},
    "openai": {"name": "OpenAI", "kind": "key", "speaks": "openai", "base": "https://api.openai.com/v1", "env": "OPENAI_API_KEY",
               "get": "https://platform.openai.com/api-keys", "what": "A GPT model with a key of yours, paid by use."},
    "openrouter": {"name": "OpenRouter", "kind": "key", "speaks": "openai", "base": "https://openrouter.ai/api/v1", "env": "OPENROUTER_API_KEY", "most": 16000,
                   "get": "https://openrouter.ai/keys", "what": "One key for the models of many companies. Some are free, with a daily limit."},
    "ollama": {"name": "Ollama", "kind": "local", "speaks": "ollama", "base": "http://127.0.0.1:11434",
               "get": "https://ollama.com/download", "what": "A model on this computer. Free, and nothing leaves it (its models ending in -cloud run at Ollama's, not here). Small models need more tries and score less surely."},
    "other": {"name": "Another server", "kind": "local", "speaks": "openai", "base": "http://127.0.0.1:1234/v1", "address": True, "key": "optional",
              "what": "LM Studio, llama.cpp, vLLM or anything else that speaks the OpenAI way, by its address. At an address outside your own network, what it reads goes there."},
}
SETTINGS = C.data("settings.json")
USED = C.data("ai.json")
WAIT = 600                      # seconds for one answer
PAUSES = (2, 8, 20)             # between tries, when the other side is busy
_LOCK = threading.Lock()
OUT = ("quota", "sign in", "unreachable")      # the kinds of Refused that say an AI is out, not that its answer was bad ("answer")
REST = 3600                     # seconds an AI that is out is not asked again, when there is a backup
_OUT = {}                       # provider -> (since when, why)
_KEYS = {}                      # provider -> (looked at, is there one): the page asks every few seconds


# ---------------------------------------------------------------- what they chose

def settings():
    d = C.rj(SETTINGS, {})
    return d if isinstance(d, dict) else {}


def chosen():
    """(provider, did they choose it): theirs, else the first plan installed here, else ('', False)"""
    s = settings()
    use = (s.get("ai") or {}).get("use")
    if use in PROVIDERS:
        return use, True
    old = str(s.get("writer") or "").strip().lower()                # what this setting was called before
    return next((n for n in ([old] if old in ("claude", "codex") else []) + ["claude", "codex"] if shutil.which(n)), ""), False


def model(which):
    s = settings()
    old = s.get("writer_model") if PROVIDERS[which]["kind"] == "plan" else ""
    return str(((s.get("ai") or {}).get("models") or {}).get(which) or old or PROVIDERS[which].get("model") or "").strip()


def base(which):
    return (str((settings().get("ai") or {}).get("address") or "") if PROVIDERS[which].get("address") else "") or PROVIDERS[which]["base"]


def key(which):
    """their key: the one they gave the app, else the usual environment variable"""
    return vault.get(C.HOME, "ai-" + which) or (os.environ.get(PROVIDERS[which].get("env") or "") or "").strip()


def has_key(which):
    at, there = _KEYS.get(which, (0, False))
    if time.time() - at > 60:
        there = bool(key(which))
        _KEYS[which] = (time.time(), there)
    return there


def lacks(which):
    """what is missing before it can be asked, in words ('' when nothing is)"""
    p = PROVIDERS.get(which)
    if not p:
        return "no AI is set up yet: choose one under Profile, The AI. Until then everything works by hand, or through your own agent"
    if p["kind"] == "plan":
        return "" if shutil.which(which) else f"{p['name']} is not installed on this computer"
    if p["kind"] == "key" and not has_key(which):
        return f"{p['name']} needs a key of yours"
    return "" if model(which) else f"no model of {p['name']} is chosen yet"


def ready():
    return not lacks(chosen()[0])


def name():
    which = chosen()[0]
    return PROVIDERS[which]["name"] if which and not lacks(which) else ""


def called(which):
    """its name with the model, as it is kept with what it wrote"""
    return PROVIDERS[which]["name"] + (f", {model(which)}" if model(which) else "")


def here(which):
    """does what it is asked stay on this computer or their own network?"""
    return PROVIDERS[which]["kind"] == "local" and own_network(urllib.parse.urlparse(base(which)).hostname) and not re.search(r"[:-]cloud$", model(which))      # Ollama runs its -cloud models at its own place


def spare():
    """the AI they chose for when the first one is out ('' when none, or when it would take out what stays here)"""
    b, first = (settings().get("ai") or {}).get("backup"), chosen()[0]
    return b if b in PROVIDERS and first and b != first and not lacks(b) and (here(b) or not here(first)) else ""


def set_backup(which):
    """what the person set on the page ('' for none)"""
    if which:
        first = chosen()[0]
        if which not in PROVIDERS or which == first or lacks(which):
            raise C.Refused("the backup is another AI than the first one, set up already")
        if here(first) and not here(which):
            raise C.Refused(f"{PROVIDERS[first]['name']} keeps everything on this computer, and {PROVIDERS[which]['name']} would send it out: it cannot stand in")
    with _LOCK:
        s = settings()
        C.wj(SETTINGS, {**s, "ai": {**(s.get("ai") or {}), "backup": which or ""}})
    return state()


def resting(which):
    """why it is left alone for now ('' when it is not)"""
    since, why = _OUT.get(which, (0, ""))
    return why if time.time() - since < REST else ""


def state():
    which, theirs = chosen()
    why = resting(which)
    return {"use": which, "chosen": theirs, "backup": spare(), "out": f"{why}. {called(spare())} writes until {time.strftime('%H:%M', time.localtime(_OUT[which][0] + REST))}, or until you try it again" if why and spare() else "", "ready": ready(), "lacks": lacks(which) if not ready() else "", "keeps": vault.where(), "used": used(), "address": base("other"),
            "providers": [{"id": k, "name": p["name"], "kind": p["kind"], "what": p["what"], "get": p.get("get"), "here": here(k), "model": model(k), "ready": not lacks(k), "installed": bool(shutil.which(k)) if p["kind"] == "plan" else None,
                           "takes_key": p["kind"] == "key" or bool(p.get("key")), "has_key": has_key(k) if p["kind"] == "key" or p.get("key") else False} for k, p in PROVIDERS.items()]}


def own_network(host):
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return host == "localhost" or host.endswith((".local", ".lan", ".home.arpa"))


def safe_address(url):
    """the address of a server of theirs: plain http only inside their own network, because what goes there is their CV"""
    u = urllib.parse.urlparse(str(url or "").strip().rstrip("/"))
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or u.fragment:
        raise C.Refused("the address looks like http://127.0.0.1:1234/v1")
    if u.scheme == "http" and not own_network(u.hostname):
        raise C.Refused("outside your own network the address must start with https://")
    return urllib.parse.urlunparse((u.scheme, u.netloc, u.path if u.path.strip("/") else "/v1", "", "", ""))


def choose(use=None, model=None, secret=None, address=None, forget=False):
    """what the person set on the page. `use` alone switches; a key is put away at once and not kept here"""
    if use not in PROVIDERS:
        raise C.Refused("no such AI: " + ", ".join(PROVIDERS))
    p = PROVIDERS[use]
    with _LOCK:
        s = settings()
        a = dict(s.get("ai") or {})
        if address is not None and p.get("address"):
            new = safe_address(address)
            if new != (a.get("address") or p["base"]):
                vault.forget(C.HOME, "ai-" + use)                    # a key was given for the old address: it never goes to another
            a["address"] = new
        if forget:
            vault.forget(C.HOME, "ai-" + use)
        if secret:
            secret = str(secret).strip()
            if not (p["kind"] == "key" or p.get("key")) or re.search(r"\s", secret) or not secret.isascii():
                raise C.Refused("that does not look like a key")
            if not vault.put(C.HOME, "ai-" + use, secret):
                raise C.Refused(f"this computer has no place to keep a key safely: install the keyring package, or set {p.get('env') or 'it in the server'} before starting the app")
        if model is not None:
            a["models"] = {**(a.get("models") or {}), use: str(model).strip()[:200]}
        C.wj(SETTINGS, {**s, "ai": a})
        _KEYS.clear()
        _OUT.clear()
        why = lacks(use)
        if why and p["kind"] == "plan":
            raise C.Refused(why)
        if not why:                                                  # it takes over once it can answer: a key without a model yet leaves the old one at work
            C.wj(SETTINGS, {**s, "ai": {**a, "use": use}})
    return state()


# ---------------------------------------------------------------- talking to one over HTTP

class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):                                   # a key is never carried on to another address
        return None


def http(which, path, body=None, headers=None, wait=WAIT):
    """one request, its answer as JSON. What went wrong comes back as a sentence, never with the key in it"""
    p, root = PROVIDERS[which], base(which)
    near = urllib.parse.urlparse(root).scheme == "http"
    opener = urllib.request.build_opener(_Stay, *([urllib.request.ProxyHandler({})] if near else []))
    data = json.dumps(body).encode("utf-8") if body is not None else None
    for n in range(len(PAUSES) + 1):
        req = urllib.request.Request(root + path, data=data, headers={"Content-Type": "application/json", "User-Agent": "job-search", **(headers or {})})
        try:
            with opener.open(req, timeout=wait) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            if isinstance(d, dict) and d.get("error") and not d.get("choices"):
                raise C.Refused(f"{p['name']} refused: {words(d)}")
            return d
        except urllib.error.HTTPError as ex:
            raw = ex.read().decode("utf-8", "replace")
            try:
                said = words(json.loads(raw))
            except ValueError:
                said = " ".join(re.sub(r"<[^>]+>", " ", raw).split())[:200]
            broke = ex.code == 402 or re.search(r"insufficient_quota|credit balance|exceeded your current quota|insufficient credits", raw, re.I)
            if ex.code in (408, 429, 500, 502, 503, 504, 529) and not broke and n < len(PAUSES):
                try:
                    pause = float(ex.headers.get("retry-after") or PAUSES[n])
                except ValueError:
                    pause = PAUSES[n]
                if pause <= 60:
                    time.sleep(max(0, pause))
                    continue
            if broke:
                raise C.Refused(f"{p['name']} says there is no credit left on that key: {said}", "quota")
            if ex.code in (401, 403):
                raise C.Refused(f"{p['name']} did not accept the key: {said}", "sign in")
            if ex.code == 404:
                raise C.Refused(f"{p['name']} does not have that model or page: {said}")
            if ex.code == 429:
                raise C.Refused(f"{p['name']} says that is too much for now (its limit): {said}", "quota")
            raise C.Refused(f"{p['name']} refused ({ex.code}): {said}", "unreachable" if ex.code >= 500 or ex.code == 408 else "")
        except TimeoutError:
            raise C.Refused(f"{p['name']} took more than {wait // 60 or 1} minute{'s' if wait >= 120 else ''} and was stopped", "unreachable")
        except (urllib.error.URLError, ConnectionError) as ex:
            if isinstance(getattr(ex, "reason", None), TimeoutError):
                raise C.Refused(f"{p['name']} did not answer in time", "unreachable")
            if p["kind"] == "local":
                raise C.Refused(f"{p['name']} does not answer at {root}: is it running?", "unreachable")
            if n < len(PAUSES):
                time.sleep(PAUSES[n])
                continue
            raise C.Refused(f"{p['name']} could not be reached: is this computer online?", "unreachable")
        except ValueError:
            raise C.Refused(f"what {p['name']} sent back could not be read: is the address right?", "answer")


def words(d):
    e = d.get("error") if isinstance(d, dict) else None
    return " ".join(str((e.get("message") if isinstance(e, dict) else e) or "no reason given").split())[:300]


def auth(which):
    k = key(which)
    if PROVIDERS[which]["speaks"] == "anthropic":
        return {"x-api-key": k, "anthropic-version": "2026-10-21"}
    return {"Authorization": "Bearer " + k} if k else {}


CUT = "its answer was cut off before the end: choose a model that can write longer"


def say_anthropic(which, prompt, shape):
    m, head, body = model(which), auth(which), {"max_tokens": 16000, "messages": [{"role": "user", "content": prompt}]}
    if re.match(r"claude-(opus-5|fable-5|sonnet-5-5)", m):          # a wrongly declined question goes on to another model of theirs by itself
        head["anthropic-beta"] = "server-side-fallback-2026-07-01"
        body["fallbacks"] = "default"
    d = http(which, "/messages", {"model": m, **body}, head)
    if d.get("stop_reason") == "refusal":
        raise C.Refused("Anthropic's model declined to answer this one", "answer")
    if d.get("stop_reason") == "max_tokens":
        raise C.Refused(CUT, "answer")
    u = d.get("usage") or {}
    return "".join(b.get("text") or "" for b in d.get("content") or [] if b.get("type") == "text"), u.get("input_tokens"), u.get("output_tokens")


def say_openai(which, prompt, shape):
    most = PROVIDERS[which].get("most")
    d = http(which, "/chat/completions", {"model": model(which), "messages": [{"role": "user", "content": prompt}], **({"max_tokens": most} if most else {})}, auth(which))
    c = (d.get("choices") or [{}])[0]
    if c.get("finish_reason") == "length":
        raise C.Refused(CUT, "answer")
    u, m = d.get("usage") or {}, c.get("message") or {}
    if m.get("refusal") and not m.get("content"):
        raise C.Refused(f"{PROVIDERS[which]['name']}'s model declined to answer this one", "answer")
    return m.get("content") or "", u.get("prompt_tokens"), u.get("completion_tokens")


SHAPES = (0, 31, 2)             # an Ollama before this one may ignore `format` with models that think (its issue 14645)


def old(which):
    """what to tell them about a version that is too old ('' when there is nothing to say)"""
    if which != "ollama":
        return ""
    v = str(http(which, "/api/version", wait=10).get("version") or "")
    return f"Your Ollama is {v}. Update it to {'.'.join(map(str, SHAPES))} or newer: older ones can answer in a shape the app cannot read." if tuple(int(x) for x in re.findall(r"\d+", v)[:3]) < SHAPES else ""


def say_ollama(which, prompt, shape):
    """its own way of speaking, because only there it can be told how long the question is: left alone it forgets the start of a long one and says nothing"""
    m = model(which)
    info = (http(which, "/api/show", {"model": m}, wait=30).get("model_info") or {})
    holds = next((int(v) for k, v in info.items() if k.endswith(".context_length") and v), 0)
    room = next((s for s in (8192, 16384, 32768, 65536, 131072) if s >= len(prompt) / 3 + 5000), 131072)
    if holds and holds < room:
        if holds < len(prompt) / 3.6 + 2500:
            raise C.Refused(f"{m} is too small for this: it can only hold {holds} tokens at once. Choose a model that holds 16000 or more")
        room = holds
    d = http(which, "/api/chat", {"model": m, "stream": False, "messages": [{"role": "user", "content": prompt}], "options": {"num_ctx": room}, "keep_alive": "1m", **({"format": shape} if shape else {})})      # not left in the memory of the graphics card
    if d.get("done_reason") == "length":
        raise C.Refused(CUT, "answer")
    return (d.get("message") or {}).get("content") or "", d.get("prompt_eval_count"), d.get("eval_count")


SPEAK = {"anthropic": say_anthropic, "openai": say_openai, "ollama": say_ollama}
SAID = (("quota", r"usage limit|limit reached|hit your .{0,20}limit|rate.?limit|quota|credit balance|too many requests|\b429\b"),
        ("sign in", r"/login|not logged in|log ?in again|unauthorized|invalid api key|authentication|token has expired|\b401\b"),
        ("unreachable", r"connection|network|offline|enotfound|econn|overloaded|internal server error|api error: 5\d\d|timed out|stream disconnected"))


def kind_of(text):
    """why a program installed here did not answer, from its own words"""
    return next((k for k, pattern in SAID if re.search(pattern, text or "", re.I)), "answer")


# ---------------------------------------------------------------- talking to one installed here

def say_plan(which, prompt):
    """Claude Code or Codex, once, in an empty folder, without tools: not their connected accounts either (their mail, their files), because a posting is a stranger's text"""
    exe, m = shutil.which(which), model(which)
    where = tempfile.mkdtemp(prefix="jobs-write-")
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}      # started from inside another agent's shell: still its own session
    run = lambda cmd: subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=WAIT, cwd=where, env=env)
    try:
        if which == "claude":
            r = run([exe, "-p", "--output-format", "json", "--no-session-persistence", "--tools", "", "--strict-mcp-config"] + (["--model", m] if m else []))
            try:
                out = json.loads(r.stdout)
            except ValueError:
                raise C.Refused("Claude Code did not answer: " + ((r.stderr or r.stdout or "").strip()[-300:] or "nothing came back (is it signed in? run `claude` once)"), kind_of(r.stderr or r.stdout))
            if out.get("is_error") or not out.get("result"):
                raise C.Refused("Claude Code could not write it: " + str(out.get("result") or out.get("subtype") or "no answer")[:300], kind_of(str(out.get("result") or "")))
            return out["result"], None, None
        last = os.path.join(where, "answer.txt")
        r = run([exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--output-last-message", last] + (["--model", m] if m else []) + ["-"])
        try:
            with open(last, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            text = ""
        if not text.strip():
            raise C.Refused("Codex did not answer: " + ((r.stderr or r.stdout or "").strip()[-300:] or "nothing came back (is it signed in? run `codex` once)"), kind_of((r.stderr or "")[-2000:]))
        return text, None, None
    except subprocess.TimeoutExpired:
        raise C.Refused(f"{PROVIDERS[which]['name']} took more than ten minutes and was stopped", "unreachable")
    finally:
        shutil.rmtree(where, ignore_errors=True)


# ---------------------------------------------------------------- the one question

def ask(prompt, **how):
    return said(prompt, **how)[0]


def said(prompt, backup=True, shape=None):
    """(the answer, who gave it). backup=False: only the one they chose will do. shape: a JSON schema, for the one that is held to it (Ollama)"""
    first, second = chosen()[0], spare() if backup else ""
    if lacks(first):
        raise C.Refused(lacks(first))
    why = resting(first)
    if not (why and second):
        try:
            text = once(first, prompt, shape)
            _OUT.pop(first, None)
            return text, called(first)
        except C.Refused as ex:
            if ex.kind not in OUT or not second:
                raise
            why = str(ex)
            _OUT[first] = (time.time(), why)
            log.note("ai", f"{called(first)} is out ({ex.kind}): {called(second)} writes for an hour", "warn")
    try:
        return once(second, prompt, shape), called(second)
    except C.Refused as ex:
        raise C.Refused(f"{why}. The backup did not manage either: {ex}", ex.kind)


def once(which, prompt, shape):
    p = PROVIDERS[which]
    text, into, out = say_plan(which, prompt) if p["kind"] == "plan" else SPEAK[p["speaks"]](which, prompt, shape)
    text = re.sub(r"^\s*<think(ing)?>.*?</think(ing)?>", "", text or "", flags=re.S).strip()          # some models think aloud first
    count(which, into, out)
    if not text:
        raise C.Refused(f"{p['name']} gave an empty answer: try once more, or choose another model", "answer")
    return text


def count(which, into, out):
    """how much was asked of it this month: somebody who pays by use wants to see it"""
    try:
        with _LOCK:
            d, m = C.rj(USED, {}), dt.date.today().strftime("%Y-%m")
            row = d.setdefault(m, {}).setdefault(which, {"asked": 0, "in": 0, "out": 0})
            row["asked"] += 1
            row["in"] += int(into or 0)
            row["out"] += int(out or 0)
            C.wj(USED, {k: d[k] for k in sorted(d)[-12:]})
    except Exception:
        log.caught("ai count")


def used():
    return C.rj(USED, {}).get(dt.date.today().strftime("%Y-%m")) or {}


def models(which):
    """what it offers: [{id, name, free}], best guess of what can write first"""
    p = PROVIDERS.get(which)
    if not p or p["kind"] == "plan":
        return []
    if p["kind"] == "key" and which != "openrouter" and not has_key(which):
        raise C.Refused(lacks(which))
    if p["speaks"] == "ollama":
        rows = [{"id": m["name"], "name": m["name"], "free": True} for m in http(which, "/api/tags", wait=10).get("models") or [] if not re.search(r"embed|bge-", m["name"])]
    else:
        rows = [{"id": m["id"], "name": m.get("display_name") or m.get("name") or m["id"], "free": str((m.get("pricing") or {}).get("prompt")) == "0" or p["kind"] == "local"}
                for m in http(which, "/models" + ("?limit=100" if p["speaks"] == "anthropic" else ""), headers=auth(which), wait=30).get("data") or [] if m.get("id")]
    if which == "openai":
        rows = [r for r in rows if re.match(r"(gpt|o\d|chatgpt)", r["id"]) and not re.search(r"audio|realtime|image|tts|transcri|search|embed|instruct|moderation", r["id"])]
        rows.sort(key=lambda r: r["id"], reverse=True)
    if which == "openrouter":
        rows.sort(key=lambda r: (not r["free"], r["name"].lower()))
    return rows[:600]


def test():
    """the one they chose (not the backup), one tiny question: does it answer, and in the shape the app needs?"""
    t = time.time()
    d, wrong = C.obj(ask('Answer with this JSON object and nothing else: {"ready": true}', backup=False))
    took = round(time.time() - t, 1)
    if not d or d.get("ready") is not True:
        raise C.Refused(f"{name()} answers, but not in the shape the app needs ({wrong or 'other words'}): choose another model")
    return {"works": True, "seconds": took, "say": f"{name()} answers ({took} s)." + (" " + old(chosen()[0])).rstrip()}


def cmd(argv):
    """python jobs.py ai [test]      which AI the app uses. It is chosen on the page, by the person"""
    if argv and argv[0] == "test":
        return test()
    s = state()
    return {k: s[k] for k in ("use", "ready", "lacks", "used", "backup", "out")} | {"model": model(s["use"]) if s["use"] else "", "say": f"The app writes with {name()}." if s["ready"] else s["lacks"]}
