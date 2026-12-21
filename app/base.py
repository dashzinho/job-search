"""What everything else stands on: where the person's data is, reading and writing it, and the profile."""
import json, os, re, shutil, subprocess, sys, unicodedata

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


def rj(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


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


def wj(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# Who this works for is not in this folder: facts, criteria, answers, projects and style live in the profile folder
# (one person's; `jobs.py setup` says what is still missing). Everything else here is the same for anyone.
PROFILE = data("profile")
prof = lambda name: os.path.join(PROFILE, name)
facts = lambda: rj(prof("facts.json"), {})
criteria = lambda: rj(prof("criteria.json"), {})
ANSWERS = prof("answers.json")
PROJECTS = prof("projects.json")
LAYOUT = prof("layout.json")              # how their CV and letter look and are built (render.py says what it may hold)
layout = lambda: rj(LAYOUT, {})
ledger = lambda: store.every(LEDGER)
save_ledger = lambda rows: store.save(LEDGER, rows)


class Refused(Exception):
    pass


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).casefold()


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
