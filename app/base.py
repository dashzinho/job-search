"""What everything else stands on: where the person's data is, reading and writing it, and the profile."""
import datetime as dt, json, os, re, shutil, subprocess, sys, threading, time, unicodedata

from . import log, store
from .posting import STATES


DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DIR)
HOME = os.path.abspath(os.environ.get("JOBS_HOME") or os.path.join(os.path.expanduser("~"), ".job-search"))     # everything a person's: postings, profile, accounts. Never inside this folder.
if os.environ.get("JOBS_STRICT") and os.path.normcase(HOME) == os.path.normcase(os.path.abspath(os.path.join(os.path.expanduser("~"), ".job-search"))):
    raise SystemExit("the tests (JOBS_STRICT) never run on the person's own data: set JOBS_HOME to an empty folder of their own")
data = lambda *parts: os.path.join(HOME, *parts)
LEDGER = data("jobs.db")

# A program that runs this app for someone (a voice assistant, say) can plug itself in: JOBS_HOST names a Python file of
# its own with gate() -> an object that checks the person's own yes, and page(name, body) -> shows a page on their screen.
HOST = None
if os.environ.get("JOBS_HOST"):
    try:
        import importlib.util
        _spec = importlib.util.spec_from_file_location("jobs_host", os.environ["JOBS_HOST"])
        HOST = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(HOST)
    except Exception:
        log.caught("base")
        HOST = None


class Refused(Exception):
    """something a person can act on, said in words. `kind` is only for who must tell one reason from another (ai.py)"""

    def __init__(self, say="", kind=""):
        super().__init__(say)
        self.kind = kind


def _free(do, *args):
    """Windows refuses a file for the moment another program puts a new one in its place: asked again for up to half a second"""
    for _ in range(25):
        try:
            return do(*args)
        except PermissionError:
            time.sleep(0.02)
    return do(*args)


def rj(path, default):
    """a JSON file, or the default when there is none. One of THEIRS that is there and cannot be read is never taken for
    an empty one: the next save would put the empty one in its place."""
    try:
        with _free(lambda: open(path, encoding="utf-8-sig")) as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as ex:
        if path not in THEIRS:
            return default
        where = f"line {ex.lineno}: {ex.msg}" if isinstance(ex, json.JSONDecodeError) else str(ex)[:160]
        raise Refused(f"{path} cannot be read ({where}). Nothing was changed. Mend it, or put back a copy from {prof('before')}") from ex


def _mend(s):
    """what models get wrong inside a JSON string: a raw line break, a quotation mark left unescaped"""
    out, inside, i, n = [], False, 0, len(s)
    while i < n:
        ch = s[i]
        if not inside:
            inside = ch == '"'
            out.append(ch)
        elif ch == "\\" and i + 1 < n:
            out.append(s[i:i + 2]); i += 1
        elif ch == '"':
            j = i + 1
            while j < n and s[j] in " \t\r\n":
                j += 1
            if j >= n or s[j] in ",:}]":
                inside = False
                out.append(ch)
            else:
                out.append('\\"')
        elif ch in "\r\n\t":
            out.append({"\r": "", "\n": "\\n", "\t": " "}[ch])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def obj(text):
    """the JSON object in a model's answer -> (the object or None, what was wrong with it). Forgives a code fence, words
    around it, a trailing comma, a raw line break or an unescaped quotation mark inside a string."""
    text = str(text or "").replace("\ufeff", "")
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None, "there was no JSON object in the answer"
    raw, wrong = text[a:b + 1], ""
    commas = lambda s: re.sub(r",(\s*[}\]])", r"\1", s)
    for make in (lambda: raw, lambda: commas(raw), lambda: commas(_mend(raw)),
                 lambda: commas(_mend(re.sub(r'(?<=[{\[,:])(\s*)[\u201c\u201d\u00ab\u00bb]|[\u201c\u201d\u00ab\u00bb](?=\s*[,:}\]])', lambda m: (m.group(1) or "") + '"', raw)))):
        try:
            d = json.JSONDecoder(strict=False).decode(make())
        except ValueError as ex:
            wrong = wrong or str(ex)
            continue
        if isinstance(d, dict):
            return d, ""
        wrong = wrong or "the answer was a list, not one object"
    return None, "the JSON was broken (" + wrong[:120] + ")"


JSON_AGAIN = ("\n\nYOUR LAST ANSWER COULD NOT BE READ: {why}. Answer again with the same content as ONE valid JSON object and nothing "
              "else. Inside a string write a quotation mark as \\\" and a line break as \\n; no comma before a closing bracket.")


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}-{threading.get_ident()}.tmp"            # its own: two who write at once do not write into each other's
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        _free(os.replace, tmp, path)
    except OSError:
        if os.path.isfile(tmp):
            os.remove(tmp)
        raise


def wj(path, value):
    _write(path, json.dumps(value, ensure_ascii=False, indent=1))


def save_profile(path, value):
    """something they said or chose, into a file of theirs (JSON, or text as it is): what it replaces is kept first, in
    profile/before, the last thirty of each file. The app's own marks in those files (when a site was read, a question a
    form asked) are written with wj: thirty of them would push out the copy that matters."""
    there = None
    if os.path.isfile(path):
        if isinstance(value, str):
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                there = f.read()
        else:
            there = rj(path, None)
        if there == value:
            return
        kept, name = prof("before"), os.path.basename(path)
        os.makedirs(kept, exist_ok=True)
        copy = lambda: os.path.join(kept, f"{dt.datetime.now():%Y%m%d-%H%M%S-%f} {name}")
        to = copy()
        while os.path.exists(to):                     # a clock may tick every 16 ms only
            to = copy()
        shutil.copy(path, to)
        for old in sorted(x for x in os.listdir(kept) if x.partition(" ")[2] == name)[:-30]:
            os.remove(os.path.join(kept, old))
    _write(path, value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1))


# Who this works for is not in this folder: facts, criteria, answers, projects and style live in the profile folder
# (one person's; `jobs.py setup` says what is still missing). Everything else here is the same for anyone.
PROFILE = data("profile")
prof = lambda name: os.path.join(PROFILE, name)
facts = lambda: rj(prof("facts.json"), {})


# What the example profile held in place of values until its fields became empty. A profile made then may still hold these sentences: they are no answers.
EXAMPLES = {"kinds of role or employer they do not want at all, one per line, in plain words", "how many years they have and which seniority they want", "where the job must be",
            "cities or regions a posting may be in", "cities the boards are asked for, one search each; empty = the whole country", "City, Country", "five to eight searches, the best first",
            "what to type into a job board: role names, in the languages of the country",
            "words one of which a title must contain to be looked at (from the start of a word; three letters or fewer only as a whole word)", "words that rule a title out at once",
            "their current employer", "employers they do not want"}
EXAMPLE_RUBRIC = [("work", 40, "EXAMPLE, rewrite for this person. 10: exactly the work they want day to day. 5: half of it. 0: none of it."),
                  ("sector", 20, "EXAMPLE. 10: a sector they named. 5: a neighbouring one. 0: anything else."),
                  ("reach", 40, "EXAMPLE. 10: asks what they have. 5: one real gap. 0: far too senior or a must-have they lack.")]


def criteria():
    """what they look for (criteria.json)"""
    real = lambda v: "" if isinstance(v, str) and v in EXAMPLES else [x for x in v if not (isinstance(x, str) and x in EXAMPLES)] if isinstance(v, list) else v
    c = {k: real(v) for k, v in rj(prof("criteria.json"), {}).items()}
    if [(d.get("key"), d.get("weight"), d.get("guide")) for d in c.get("rubric") or [] if isinstance(d, dict)] == EXAMPLE_RUBRIC:
        c["rubric"] = []
    return c


ANSWERS = prof("answers.json")
PROJECTS = prof("projects.json")
LAYOUT = prof("layout.json")              # how their CV and letter look and are built (render.py says what it may hold)
layout = lambda: rj(LAYOUT, {})
ledger = lambda: store.every(LEDGER)
save_ledger = lambda rows: store.save(LEDGER, rows)


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).casefold()


def short(text, n):
    """a reason for the page: whole when it is not longer than n, else cut at a word, and seen to be cut"""
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else re.sub(r"[^\w)\"']+$", "", text[:n + 1].rsplit(" ", 1)[0]) + "…"


def find(jid):
    """(what to save, the posting): change the posting, then save_ledger the first"""
    hit = store.like(LEDGER, str(jid or ""))
    if len(hit) != 1:
        raise Refused(f"no posting {jid!r}" if not hit else f"{jid!r} fits several postings: give more of the id")
    return hit, hit[0]


def python_with(module):
    own = os.path.join(ROOT, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(ROOT, ".venv", "bin", "python")     # the app's own (start.py)
    for exe in [sys.executable, own if os.path.isfile(own) else None, shutil.which("python"), shutil.which("py"), shutil.which("python3")]:
        if not exe:
            continue
        try:
            if subprocess.run([exe, "-c", "import " + module], capture_output=True, timeout=30).returncode == 0:
                return exe
        except (OSError, subprocess.SubprocessError):
            pass
    raise Refused(f"no Python here has {module}: pip install {module}")


PLAIN = str.maketrans({"ß": "ss", "ẞ": "SS", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "þ": "th", "ð": "d"})


def slug(s, n=40):
    return re.sub(r"[^A-Za-z0-9]+", "-", unicodedata.normalize("NFD", str(s or "").translate(PLAIN)).encode("ascii", "ignore").decode()).strip("-")[:n] or "x"


# Any site: an employer's careers page, a niche board, a recruiter. What is kept is the address of THEIR search, with its
# filters in it (a bookmark). A page that carries its postings as data is read by plain fetch; any other is read in their
# browser by you, from notes written the first time (`board learn`), and what you found comes in through `board take`.

BOARDS = prof("boards.json")
BOARD_NOTES = prof("boards")
THEIRS = {prof("facts.json"), prof("criteria.json"), ANSWERS, PROJECTS, LAYOUT, BOARDS, data("accounts.json"), data("rule.json")}      # what only they can give again
