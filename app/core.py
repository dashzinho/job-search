"""Job search: python jobs.py <command> [args]. Every command prints one line of JSON. (`python jobs.py serve` opens the app.)

The path of one posting:  new -> fit | skipped -> ready (CV and letter written, checked, drawn) -> applied | needs_him

  facts                          what is true about him (profile facts.json): the only source for a CV or a letter
  criteria                       what he is looking for (profile criteria.json)
  answers [set KEY "value"]      what forms ask again and again; only he gives these; `answers` lists the missing ones
  add --url U --title T --company C --location L [--source S] [--text-file F]
                                 a posting found somewhere; refused at once when it is plainly not for him
  search [--region rest] [--source efc|jobs.ch] [--query Q] [--days N]
                                 eFinancialCareers read whole for his country, jobs.ch / jobup.ch search by search; adds what is new
  next                           the next posting to judge, with its text
  judge ID --scores k=N,k=N --why ".." [--out "reason"]   a score 0-10 on each dimension of the criteria's rubric; the fit is computed; below min_fit it is skipped
  rejudge                        the criteria changed: judged postings go back to be judged again
  board list | add NAME --url U | read NAME | sift NAME --file F | take NAME --file F | learn NAME --file F | remove NAME
                                 job sites of their own: a saved search address each, read by fetch or in their browser by learnt notes
  setup                          the profile of the person this works for (facts, criteria, answers, projects, style): what is still to ask
  style                          his own rules for a CV and a letter
  tailor ID --cv cv.json --letter letter.json
                                 checks both against his facts (nothing invented), draws the PDFs into his folder
  show ID | list [--state S] | status | page
  apply [ID] [--ask | --confirm X]   everything needed to apply to one posting, the notes on its site, and whether the last
                                 button may be pressed (his standing rule, or his yes to this one)
  applied ID --proof ".." | needs-him ID --why ".." [--at URL] | decline ID [--why ".."] (he said no: -> skipped) | failed ID --why ".." | question ID "the form's question"
  allow rule [--a-day N] [--until YYYY-MM-DD] | allow status | allow stop     the standing rule, by his spoken yes only
  site HOST | learn HOST --file notes.md      what was learnt about a careers site (or an ATS family: workday, greenhouse...)
  account HOST --login L [--company C]        an account made for him there (never its password)
  book                           exports "Job applications.xlsx" to his folder (the app shows the same, live: python jobs.py app)

This file sends nothing itself: the form is filled in his Chrome by you, under the rules `apply` gives.

What a tailored CV may do: choose, order and reword what facts.json says. What it may not: a new employer, title,
date, degree, number, tool or name. `tailor` refuses a text with any of those and says which words."""
import argparse, datetime as dt, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata

from . import store

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DIR)
HOME = os.path.abspath(os.environ.get("JOBS_HOME") or os.path.join(os.path.expanduser("~"), ".job-search"))     # everything a person's: postings, profile, accounts. Never inside this folder.
data = lambda *parts: os.path.join(HOME, *parts)
LEDGER = data("jobs.db")
STATES = ("new", "fit", "skipped", "ready", "applied", "needs_him", "failed")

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
    rows = ledger()
    hit = [e for e in rows if e["id"] == jid] or [e for e in rows if e["id"].startswith(jid)]
    if len(hit) != 1:
        raise Refused(f"no posting {jid!r}" if not hit else f"{jid!r} fits several postings: give more of the id")
    return rows, hit[0]


# ---------------------------------------------------------------- is it for him at all (before any model looks)

def plainly_not(title, location, text="", searched=False, company=""):
    """a reason when the posting is plainly outside criteria.json (a role he excluded, a place outside the area), else None"""
    c = criteria()
    t = " " + fold(title) + " "

    def has(n):  # from the start of a word (ERP is not in "enterprise"); a short word or one written with a space after it only whole (AI is not in "airline")
        f = fold(n)
        return re.search(r"(?<![a-z])" + re.escape(f.strip()) + (r"(?![a-z])" if f.endswith(" ") or len(f.strip()) <= 3 else ""), t)
    for n in c.get("not_companies", []):
        if fold(n) in fold(company):
            return f"an employer you ruled out ({n})"
    for n in c.get("not", []):
        if has(n):
            return f"a kind of role you ruled out ({n.strip()})"
    if searched:  # found by a search in one of his places: the place is right, the title has to say something
        any_of = c.get("title_any", [])
        if any_of and not any(has(w) for w in any_of):
            return "the title has none of the words you look for"
        return None
    where = fold(location) + " " + fold(text)[:1500]
    places = [fold(p) for p in c.get("places", []) + c.get("also_ok", [])]
    if location and places and not any(p in where for p in places):
        return f"outside the area ({location})"
    return None


def sweep():
    """the title words or the ruled-out employers changed: open postings they now rule out are passed over (no model needed). How many."""
    rows, n = ledger(), 0
    for e in rows:
        if e["state"] in ("new", "fit"):
            why = plainly_not(e.get("title") or "", "", company=e.get("company") or "")
            if why:
                e.update({"state": "skipped", "why": why, "fit_before": e.get("fit"), "why_before": e.get("why")})
                n += 1
    if n:
        save_ledger(rows)
    return n


# ---------------------------------------------------------------- nothing invented

STOP = set("""the and for with that this from have has had was were are not but you your his her their they them there what which when where who how its into over than then also just very
about more most some any all each other such only own same can could would should will may might must been being does did done one two per out off our ours him she he we us me my mine use used using
get got like make made via across within while during new now both well able role team teams work working worked""".split())
COMMON_CAPS = set("""i i'm i've i'd january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday dear sir madam
madame monsieur mesdames messieurs sincerely regards yours faithfully cordialement salutations switzerland suisse swiss english french german italian spanish francais anglais
allemand italien espagnol europe european msc bsc cv ai it""".split())


def corpus_of(*things):
    out = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k != "_":
                    walk(k); walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif x is not None:
            out.append(str(x))
    for t in things:
        walk(t)
    return " " + re.sub(r"[^a-z0-9+#%]+", " ", fold(" ".join(out))) + " "


TELL = {"fr": "le la les des et est une dans pour avec que qui sur au aux du je mes ses nous vous été chez",
        "pt": "o os as um uma e é de do da dos das em no na para com que não por mais ao às eu meu minha",
        "es": "el la los las un una y es de del en para con que no por más al yo mi su se lo como",
        "it": "il lo la gli le un una e è di del della in per con che non più al io mio sono nel alla"}
MONTHS = {"fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
          "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
          "pt": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro",
          "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
          "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"}
LETTER_WORD = {"fr": "Lettre", "de": "Anschreiben", "pt": "Carta", "es": "Carta", "it": "Lettera"}


def language_of(text):
    """en, fr, de, pt, es or it: the language a text is mostly written in (for labels and dates, never for the facts)"""
    if german(text):
        return "de"
    w = re.findall(r"[a-zà-ÿ]+", str(text or "").lower())
    if len(w) < 12:
        return "en"
    share = {k: sum(1 for x in w if x in set(v.split())) / len(w) for k, v in TELL.items()}
    best = max(share, key=share.get)
    en = sum(1 for x in w if x in ("the", "and", "of", "to", "in", "for", "with", "a", "is", "on", "i", "my")) / len(w)
    return best if share[best] >= 0.12 and share[best] > en else "en"


def date_in(lang, day=None):
    day = day or dt.date.today()
    m = MONTHS.get(lang)
    if not m:
        return f"{day.day} {day:%B %Y}"
    month = m.split()[day.month - 1]
    return {"de": f"{day.day}. {month} {day.year}", "pt": f"{day.day} de {month} de {day.year}", "es": f"{day.day} de {month} de {day.year}"}.get(lang, f"{day.day} {month} {day.year}")


GERMAN = set("der die das und ist nicht mit für ein eine einer eines ich wir sie auf von zu im den dem des bei als auch sich wird werden wurde habe hat sind oder über durch nach sowie".split())


def german(text):
    """is this text German? (every noun is capitalised there, so a capital letter does not mark a name)"""
    w = re.findall(r"[a-zà-ÿ]+", str(text or "").lower())
    return len(w) >= 12 and sum(1 for x in w if x in GERMAN) / len(w) >= 0.12


def special_tokens(text, de=False):
    """the words of a text that state a fact: numbers, names, tools, abbreviations (not the first word of a sentence,
    unless it is plainly a name or an abbreviation). In German only numbers and abbreviations: a capital says nothing."""
    out = []
    for sent in re.split(r"(?<=[.!?:;])\s+|\n+", str(text or "")):
        toks = re.findall(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9+#%'’/-]*", sent)
        for i, w in enumerate(toks):
            core = w.strip("'’-/")
            if not core:
                continue
            ups = sum(1 for ch in core if ch.isupper())
            if any(ch.isdigit() for ch in core) or ups >= 2 or (ups == 1 and core[0].isupper() and i > 0 and not de):
                out += [p for p in re.split(r"[/]", core) if p]
    return out


def supported(tok, corpus):
    t = re.sub(r"[^a-z0-9+#%]+", " ", fold(tok)).strip()
    if not t or t in COMMON_CAPS or fold(tok).replace("’", "'") in COMMON_CAPS:
        return True
    forms = {t, t.rstrip("s"), t + "s", re.sub(r"(?:'s|’s)$", "", t)}
    return any(f and f" {f} " in corpus for f in forms)


def unsupported(text, corpus, de=False):
    seen, bad = set(), []
    for tok in special_tokens(text, de):
        if fold(tok) not in seen and not supported(tok, corpus):
            bad.append(tok)
        seen.add(fold(tok))
    return bad


def words(text):
    return {w[:6] for w in re.findall(r"[a-z]{4,}", fold(text)) if w not in STOP}


def title_words(title):
    """the words of a posting's title that the headline must echo (case, accents, hyphens and plurals ignored)"""
    t = re.sub(r"\(.*?\)|\b[mfhw]\s*/\s*[mfhwd](\s*/\s*[mfhwd])?\b|\d+\s*-?\s*\d*\s*%", " ", fold(title))
    return [w for w in re.findall(r"[a-z0-9+#]+", t) if (len(w) >= 3 or w in ("ai", "ml", "it", "ui", "ux")) and w not in STOP]


def names_target(headline, title):
    """the headline names the role he applies for: at least two thirds of the title's words (all of them if
    the title has one or two), each matched on its first 5 letters so engineer/engineering, deployed/deployment pass"""
    tw = title_words(title)
    if not tw:
        return True
    hw = {w[:5] for w in re.findall(r"[a-z0-9+#]+", fold(headline))}
    hit = sum(1 for w in tw if w[:5] in hw)
    return hit >= (len(tw) if len(tw) <= 2 else -(-2 * len(tw) // 3))


def check_cv(cv, f, e=None):
    """(the full CV data to draw, problems). The tailored CV names roles by their exact titles and gives its own
    bullets; everything else comes from the facts. With the job entry e, a headline is required."""
    problems = []
    target = str((e or {}).get("title") or "")
    company = str((e or {}).get("company") or "")  # the target company may and should be named; only his own employers are refused
    all_corpus = corpus_of(f) + " " + " ".join(title_words(target)) + " " + corpus_of(company) + " "
    de = german(" ".join([str(cv.get("headline") or "")] + [str(b) for x in f.get("experience", []) for r in x["roles"] for b in r["bullets"]]))
    out = {k: f.get(k) for k in ("name", "location", "phone", "email", "linkedin")}
    out["language"] = "de" if de else language_of(" ".join([str(cv.get("headline") or "")] + [str(b) for x in f.get("experience", []) for r in x["roles"] for b in r["bullets"]]))
    if target and not str(cv.get("headline") or "").strip():
        problems.append(f"headline: missing; say what kind of role this is ({target}) in plain words and what he brings to it")
    if cv.get("headline"):
        h = str(cv["headline"]).strip()
        bad = unsupported(h, all_corpus, de)
        if bad or len(h) > 650:
            problems.append(f"headline: {'not in his facts: ' + ', '.join(bad) if bad else 'longer than 650 characters'}")
        hf = fold(h)
        named = [n for x in f.get("experience", []) for n in [x.get("employer") or ""] + [r["title"] for r in x["roles"]]
                 if n and (fold(n) in hf or fold(n.split(" - ")[-1]) in hf
                           or (n == x.get("employer") and len(fold(n).split()[0]) >= 5 and fold(n).split()[0] in hf.split()))]
        if named:
            problems.append(f"headline: names his job title or employer ({', '.join(named)}); say what he seeks and brings to THIS role instead")
        out["headline"] = h
    given = cv.get("roles") or {}
    known = {r["title"] for x in f.get("experience", []) for r in x["roles"]}
    for t in given:
        if t not in known:
            problems.append(f"role {t!r}: not one of his roles (titles are copied exactly: {sorted(known)})")
    out["experience"] = []
    for x in f.get("experience", []):
        roles = []
        for r in x["roles"]:
            bullets = given.get(r["title"])
            if bullets is None:
                bullets = r["bullets"]
            if not bullets and r["bullets"]:
                problems.append(f"role {r['title']!r}: no bullets left (a role is never emptied)")
            src_words, src_corpus = words(" ".join(r["bullets"])), corpus_of(r["bullets"], r["title"], x["employer"])
            for b in bullets:
                bad = unsupported(b, src_corpus, de)
                w = words(b)
                share = len(w & src_words) / len(w) if w else 1
                if bad:
                    problems.append(f"role {r['title']!r}: \"{b[:70]}...\" says what this role's facts do not: {', '.join(bad)}")
                elif share < 0.5:
                    problems.append(f"role {r['title']!r}: \"{b[:70]}...\" is too far from anything he did in this role (reword his own bullets; do not write new ones)")
            roles.append({"title": r["title"], "period": r["period"], "bullets": [str(b).strip() for b in bullets]})
        out["experience"].append({"employer": x["employer"], "place": x["place"], "period": x["period"], "roles": roles})
    edu_given = cv.get("education") or {}
    out["education"] = []
    for e in f.get("education", []):
        bullets = edu_given.get(e["title"], e["bullets"])
        for b in bullets:
            bad = unsupported(b, corpus_of(e), de)
            if bad:
                problems.append(f"education {e['title'][:30]!r}: not in his facts: {', '.join(bad)}")
        out["education"].append({"title": e["title"], "period": e["period"], "bullets": list(bullets)})
    for t in edu_given:
        if t not in {e["title"] for e in f.get("education", [])}:
            problems.append(f"education {t!r}: not one of his degrees")
    out["skills"] = {}
    for k, have in (f.get("skills") or {}).items():
        want = (cv.get("skills") or {}).get(k, have)
        extra = [s for s in want if s not in have]
        if extra:
            problems.append(f"skills {k}: not his: {', '.join(map(str, extra))}")
        if k == "Languages" and set(want) != set(have):
            problems.append("skills Languages: all of his languages stay, as he states them")
        if [s for s in want if s in have]:              # a group with nothing in it is not printed as a bare "Tools:"
            out["skills"][k] = [s for s in want if s in have]
    keep = cv.get("interests")
    its = f.get("interests") or {}
    # an interest asked for that his CV facts do not hold (one he only told for letters) is left out, not refused: nothing untrue can be printed
    out["interests"] = {k: its[k] for k in (keep if keep is not None else its) if k in its}
    return out, problems


def check_letter(letter, f, posting):
    problems = []
    corpus = corpus_of(f) + corpus_of(posting.get("title"), posting.get("company"), posting.get("location"), posting.get("text")) + corpus_of(rj(ANSWERS, {}).get("sign_off_name")) + corpus_of(rj(PROJECTS, {}))
    paras = [str(p).strip() for p in letter.get("paragraphs") or [] if str(p).strip()]
    body = " ".join(paras)
    lang = str(letter.get("language") or "en").strip().lower()[:2]
    de = lang == "de" or german(body)
    cv_corpus = corpus_of(f.get("experience"), f.get("education"))
    sums = re.findall(r"(?:CHF|EUR|USD|USDT|GBP|[€$£])\s?(\d[\d',.]*)|(\d[\d',.]*)\s?(?:CHF|EUR|USD|USDT|GBP|[€$£]|k\b)", body, re.I)
    if any(not re.search(r"(?<!\d)" + re.escape(re.sub(r"\D", "", a or b)) + r"(?!\d)", re.sub(r"(?<=\d)[ ',.](?=\d)", "", cv_corpus)) for a, b in sums) \
            or re.search(r"\bIBAN\b|\bCH\d{2}\s?\d{4}|\baccount (?:number|balance)|\bliquidation\b|\bleverag", body, re.I):
        problems.append("letter: a private figure (an amount of money that is not in the CV, a balance, an account, a position): leave it out")
    if f.get("experience"):
        cv_bullets = [b for x in f["experience"] for r in x["roles"] for b in r["bullets"]]
        cv_words = words(" ".join(cv_bullets))
        para_share = [len(words(p) & cv_words) / max(1, len(words(p))) for p in paras]
        if paras and sum(s >= 0.6 for s in para_share) > 1:
            problems.append("letter: more than one paragraph retells his CV bullets; keep the work to one paragraph and write about his own projects and interests tied to the role (projects.json)")
    n = len(body.split())
    if not 3 <= len(paras) <= 5:
        problems.append(f"letter: {len(paras)} paragraphs (three to five)")
    if not 170 <= n <= 400:
        problems.append(f"letter: {n} words (170 to 400: one page, read in a minute)")
    for k in ("subject", "greeting", "closing"):
        if not str(letter.get(k) or "").strip():
            problems.append(f"letter: no {k}")
    bad = unsupported(" ".join([str(letter.get("subject") or ""), body]), corpus, de)
    if bad:
        problems.append("letter: says what is neither in his facts nor in the posting: " + ", ".join(bad))
    if posting.get("company") and fold(posting["company"]).split()[0] not in fold(body + " " + str(letter.get("subject"))):
        problems.append(f"letter: never names {posting['company']} (a letter that fits any company fits none)")
    if re.search(r"\b(?:passionate|passionné|passionnée|dynamic|synergy|hard[- ]working|team player|think outside|leidenschaftlich\w*|teamplayer|apaixonad\w+|apasionad\w+|appassionat\w+)\b", body, re.I):
        problems.append("letter: filler words (passionate, dynamic, team player ...): say what he did instead")
    date = date_in(lang)
    out = {k: f.get(k) for k in ("name", "location", "phone", "email", "linkedin")}
    out["language"] = lang
    out.update({"to": [str(x) for x in letter.get("to") or [posting.get("company") or ""] if str(x).strip()], "date": f"{(f.get('location') or '').split(',')[0]}, {date}".strip(", "),
                "subject": str(letter.get("subject") or "").strip(), "greeting": str(letter.get("greeting") or "").strip(), "paragraphs": paras, "closing": str(letter.get("closing") or "").strip()})
    return out, problems


def python_with(module):
    for exe in [sys.executable, shutil.which("python"), shutil.which("py"), shutil.which("python3")]:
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


# ---------------------------------------------------------------- commands

def key_of(url, title, company):
    key = fold(url.split("?")[0].rstrip("/")) if url else fold(f"{company}|{title}")
    return hashlib.sha256(key.encode()).hexdigest()[:8]


FIRM_WORDS = set("sa ag sarl gmbh ltd llc plc inc co cie group groupe gruppe bank banque banca the and et und suisse schweiz switzerland swiss international "
                 "holding holdings partners management services".split())


def firm(name):
    return {w for w in re.findall(r"[a-z0-9]+", fold(name)) if w not in FIRM_WORDS and len(w) > 2}


def bare(title):
    """a title without what boards add to it: (80-100%), (m/f/d), a percentage, punctuation"""
    t = re.sub(r"\(.*?\)|\b[mfhw]\s*/\s*[mfhwdx](\s*/\s*[mfhwdx])*\b|\d+\s*-?\s*\d*\s*%", " ", fold(title))
    return " ".join(re.findall(r"[a-z0-9+#&]+", t))


def same_title(a, b):
    a, b = bare(a), bare(b)
    short, long = sorted((a, b), key=len)
    return bool(short) and (a == b or (len(short) >= 18 and long.startswith(short)))


def twin_of(rows, jid, title, company):
    """the entry that is this posting already: the same address, or the same title at the same employer (also named a little differently on another board)"""
    f = firm(company)
    return next((e for e in rows if e["id"] == jid or (same_title(e.get("title"), title) and (fold(e.get("company")) == fold(company) or (f and f & firm(e.get("company")))))), None)


def put(rows, url, title, company, location, source, text, searched=False, **more):
    """one posting into the ledger (rows is changed, not saved): the entry and whether it was new"""
    jid = key_of(url, title, company)
    twin = twin_of(rows, jid, title, company)
    if twin:
        return twin, False
    why = plainly_not(title, location, text, searched, company)
    e = {"id": jid, "source": source or "", "url": url or "", "title": title.strip(), "company": company.strip(), "location": (location or "").strip(), "text": (text or "").strip()[:20000],
         "found": int(time.time()), "state": "skipped" if why else "new", **({"why": why} if why else {}), **more}
    rows.append(e)
    return e, True


def cmd_add(a):
    text = ""
    if a.text_file:
        text = open(a.text_file, encoding="utf-8", errors="replace").read()
    rows = ledger()
    e, new = put(rows, a.url, a.title, a.company, a.location, a.source, text)
    if not new:
        return {"id": e["id"], "already": e["state"], "title": e["title"], "company": e["company"]}
    save_ledger(rows)
    return {"id": e["id"], "state": e["state"], **({"why": e["why"]} if e.get("why") else {"next": "judge it: jobs.py next"})}


# ---------------------------------------------------------------- looking: jobs.ch and jobup.ch (one public feed behind both)

FEED = "https://www.jobs.ch/api/v1/public/search"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def feed(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def feed_text(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en,fr;q=0.8,de;q=0.6"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def plain(markup):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", str(markup or ""))
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/tr)\s*/?>", "\n", t)
    t = re.sub(r"(?i)<\s*li[^>]*>", "- ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


EFC = "https://job-search-api.efinancialcareers.com/v1/efc/jobs/search"   # the finance job board: public, the whole country in one call


def keep_new(fresh):
    """the postings just found, into the ledger as it is NOW (a judgement made meanwhile is not written over)"""
    store.add(LEDGER, fresh)


PROGRESS = {"running": False, "step": "", "found": 0, "started": 0, "done": 0}     # a search under way, for whoever watches (the page)


def progress(step, found=None):
    PROGRESS["step"] = step
    if found is not None:
        PROGRESS["found"] = found


def cmd_search(a):
    """what is new on the boards, newest first; a posting seen before costs nothing; saved as it goes.
    The finance board (eFinancialCareers) is read whole for the country: every posting, then the title decides.
    jobs.ch / jobup.ch (Switzerland) are asked search by search."""
    import urllib.parse
    c = criteria()
    src = {"efinancialcareers": True, "jobs_ch": (c.get("country") or {}).get("code", "CH") == "CH", **(c.get("sources") or {})}
    country = c.get("country") or {"name": "Switzerland", "code": "CH"}
    rest = getattr(a, "region", "") == "rest"
    only = getattr(a, "source", "") or ""
    searches = [a.query] if a.query else c.get("searches", [])
    places = (c.get("search_places_rest") or [""]) if rest else (c.get("search_places") or [""])
    days = a.days or int(c.get("max_age_days", 30))
    rows, seen, added, skipped, errors, fresh = ledger(), set(), [], 0, [], []
    known = {e.get("feed_id") for e in rows if e.get("feed_id")} | {e.get("efc_id") for e in rows if e.get("efc_id")}
    now = dt.datetime.now(dt.timezone.utc)

    def age_of(stamp):
        try:
            return (now - dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))).days
        except Exception:
            return 0

    def took(e, new):
        nonlocal skipped
        if not new:
            return
        fresh.append(e)
        if e["state"] == "new":
            added.append({"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "source": e["source"]})
        else:
            skipped += 1

    def efc(q, pages):
        for page in range(1, pages + 1):
            progress(f"eFinancialCareers, page {page}", len(added))
            try:
                d = feed(EFC + "?" + urllib.parse.urlencode({"q": q, "location": country["name"], "countryCode2": country["code"], "page": page, "pageSize": 50, "language": "en", "sortBy": "postedDate"}))
            except Exception as ex:
                errors.append(f"efinancialcareers {q or '(all)'} p{page}: {str(ex)[:80]}")
                break
            time.sleep(0.7)
            for doc in d.get("data") or []:
                fid = "efc" + str(doc.get("jobId") or doc.get("id") or "")
                where = (doc.get("jobLocation") or {})
                if fid == "efc" or fid in seen or fid in known or (where.get("country") or country["name"]) != country["name"] or age_of(doc.get("postedDate")) > days:
                    continue
                seen.add(fid)
                url = "https://www.efinancialcareers.com" + (doc.get("detailsPageUrl") or "")
                took(*put(rows, url, doc.get("title") or "", doc.get("companyName") or "(company not named)", where.get("displayName") or country["name"], "efinancialcareers",
                          plain(doc.get("description") or doc.get("summary")), searched=True, efc_id=fid, published=(doc.get("postedDate") or "")[:10],
                          apply={"method": "external" if doc.get("isExternalApplication") else "efinancialcareers", "url": url, "questions": []}))
            if page >= int((d.get("meta") or {}).get("pageCount") or 1):
                break
            if fresh:
                keep_new(fresh)

    if src["efinancialcareers"] and only in ("", "efc"):
        if a.query:
            efc(a.query, 2)
        else:
            efc("", 40)   # the whole board for the country (about 1,500 postings for Switzerland): nothing is missed for want of a keyword
        if fresh:
            keep_new(fresh)
    for q in (searches if src["jobs_ch"] and only in ("", "jobs.ch") else []):
        for place in places:
            progress(f"jobs.ch: {q}" + (f" in {place}" if place else ""), len(added))
            docs = []
            for page in range(1, (5 if not place else 3) + 1):  # the feed gives 20 a page at most; the whole country gets more pages
                try:
                    d = feed(FEED + "?" + urllib.parse.urlencode({"query": q, "location": place, "rows": 20, "sort": "date", "page": page}))
                except Exception as ex:
                    errors.append(f"{q} / {place}: {str(ex)[:80]}")
                    break
                time.sleep(0.7)
                docs += d.get("documents") or []
                if page >= int(d.get("num_pages") or 1) or (docs and age_of(docs[-1].get("publication_date")) > days):
                    break
            for doc in docs:
                fid = doc.get("job_id")
                if not fid or fid in seen or fid in known or not doc.get("is_active", True):
                    continue
                seen.add(fid)
                if age_of(doc.get("publication_date")) > days:
                    continue
                title, company, where = doc.get("title") or "", doc.get("company_name") or "(company not named)", doc.get("place") or ""
                links = doc.get("_links") or {}
                url = (next((links[k] for k in [f"detail_{x}" for x in (c.get("languages") or []) + ["en", "fr", "de"]] if links.get(k)), {}).get("href") or "").replace("jobup.ch", "jobs.ch")
                more = {"feed_id": fid, "published": (doc.get("publication_date") or "")[:10]}
                if plainly_not(title, where, searched=True, company=company):
                    took(*put(rows, url, title, company, where, "jobs.ch", "", searched=True, **more))
                    continue
                if twin_of(rows, key_of(url, title, company), title, company):
                    continue
                try:
                    det = feed(f"{FEED}/job/{fid}")
                    time.sleep(0.7)
                except Exception as ex:
                    errors.append(f"{title}: {str(ex)[:80]}")
                    continue
                more["apply"] = {"method": det.get("application_method") or "", "url": det.get("application_url") or det.get("external_url") or "",
                                 "questions": det.get("application_questions") or [], "contact": det.get("contact_person") or det.get("contacts") or []}
                took(*put(rows, url, title, company, where, "jobs.ch", plain(det.get("template_text") or det.get("template") or doc.get("preview")), searched=True, **more))
        if fresh:
            keep_new(fresh)   # search by search: a run that is cut short keeps what it found
    waiting = sum(1 for e in ledger() if e["state"] == "new")
    by = {}
    for x in added:
        by[x["source"]] = by.get(x["source"], 0) + 1
    return {"new": added[:60], "found": len(added), "by_source": by, "passed_over": skipped, "waiting": waiting, **({"errors": errors[:5]} if errors else {}),
            "say": f"{len(added)} new postings ({', '.join(f'{n} on {k}' for k, n in by.items())}), {waiting} waiting for a judgement." if added else ("Nothing new on the job boards." if any(src.values()) else "The two built-in job boards (finance jobs; Switzerland) do not cover your search, so nothing is read there: your own sites are what counts."),
            **({"own_sites": [b["key"] for b in rj(BOARDS, [])], "own_sites_next": "their own job sites are read one by one: jobs.py board read NAME"} if rj(BOARDS, []) and not a.query else {}),
            **({"next": "judge them one by one: jobs.py next"} if waiting else {})}


JUDGE_KEYS = ("goal", "rubric", "exclude", "experience", "location_rule", "target_companies", "notes", "min_fit")


def rubric():
    """the dimensions a posting is scored on (criteria.json `rubric`): [{key, name, weight, guide}], or [] when the profile has none"""
    return [d for d in (criteria().get("rubric") or []) if isinstance(d, dict) and d.get("key")]


def fit_of(scores):
    rub = rubric()
    total = sum(float(d.get("weight", 1)) for d in rub) or 1
    return round(10 * sum(float(d.get("weight", 1)) * scores[d["key"]] for d in rub) / total)


# ---------------------------------------------------------------- the person's own job sites (a saved search address each)
# Any site: an employer's careers page, a niche board, a recruiter. What is kept is the address of THEIR search, with its
# filters in it (a bookmark). A page that carries its postings as data is read by plain fetch; any other is read in their
# browser by you, from notes written the first time (`board learn`), and what you found comes in through `board take`.

BOARDS = prof("boards.json")
BOARD_NOTES = prof("boards")
slug_of = lambda name: re.sub(r"[^a-z0-9.-]+", "-", fold(name)).strip("-")[:40]


def board_of(name):
    rows = rj(BOARDS, [])
    hit = [b for b in rows if b["key"] == slug_of(name)] or [b for b in rows if slug_of(name) in b["key"]]
    if len(hit) != 1:
        raise Refused(f"no job site {name!r} is saved" if not hit else f"{name!r} fits several saved sites" + ": " + ", ".join(b["key"] for b in rows))
    return rows, hit[0]


def board_notes(key):
    try:
        return open(os.path.join(BOARD_NOTES, key + ".md"), encoding="utf-8").read()
    except OSError:
        return ""


def postings_in(page, base):
    """the job postings a page carries as data (schema.org JobPosting, the way search engines are told about them)"""
    import urllib.parse
    found = []

    def walk(x):
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            kind = x.get("@type")
            if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
                org = x.get("hiringOrganization")
                loc = x.get("jobLocation")
                loc = loc[0] if isinstance(loc, list) and loc else loc
                adr = (loc or {}).get("address") if isinstance(loc, dict) else None
                where = ", ".join(str(adr.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry") if isinstance(adr, dict) and isinstance(adr.get(k), str)) if adr else ""
                found.append({"title": plain(x.get("title") or x.get("name")), "company": plain(org.get("name") if isinstance(org, dict) else org) or "",
                              "location": where, "url": urllib.parse.urljoin(base, str(x.get("url") or "")) if x.get("url") else "", "text": plain(x.get("description")),
                              "published": str(x.get("datePosted") or "")[:10]})
            for v in x.values():
                walk(v)
    for block in re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page):
        try:
            walk(json.loads(html.unescape(block.strip())))
        except ValueError:
            pass
    return [p for p in found if p["title"]]


def links_in(page, base):
    """[(address, words of the link)] of a page, each address once, the longest words kept"""
    import urllib.parse
    out = {}
    for m in re.finditer(r"""(?is)<a\b[^>]*?href\s*=\s*["']([^"'#]+)["'][^>]*>(.*?)</a>""", page):
        href = urllib.parse.urljoin(base, html.unescape(m.group(1).strip()))
        if not href.startswith("http"):
            continue
        words = " ".join(plain(m.group(2)).split())[:140]
        if len(words) > len(out.get(href, "")) or href not in out:
            out[href] = words
    return list(out.items())


def posting_of(page, url, words=""):
    """the one posting a page is about: as data when the page carries it, else its heading and its text"""
    found = postings_in(page, url)
    if found:
        p = max(found, key=lambda x: len(x["text"]))
        return {**p, "url": p["url"] or url}
    h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    title = " ".join(plain(h1.group(1)).split()) if h1 else ""
    body = re.search(r"(?is)<(main|article)\b.*?</\1>", page)
    text = plain(body.group(0) if body else re.sub(r"(?is)<(header|footer|nav)\b.*?</\1>", " ", page))
    return {"title": title or words, "company": "", "location": "", "url": url, "text": text[:12000], "published": ""}


LINKS_A_READ = 25       # postings opened one by one in a read of a site learnt by its links


def in_reach(title, location, company=""):
    """an opening on an employer's own board (every country, every kind of job): worth a look for this person?"""
    if plainly_not(title, location, searched=True, company=company):
        return False
    c = criteria()
    places = [fold(p) for p in c.get("places", []) + c.get("also_ok", [])]
    return not (location and places and not any(p in fold(location) for p in places))


def site_postings(b):
    """(postings, how many the site lists) of one saved site, read as data; (None, why) when it cannot be read that way.
    An employer's own board (see ats.py) lists every opening it has: only those in reach are kept."""
    from . import ats
    try:
        if b.get("links"):               # a list page learnt by the shape of its posting links (sources.py): each new one is opened
            known = {e.get("url") for e in ledger()}
            hits = [(u, w) for u, w in links_in(feed_text(b["url"]), b["url"]) if re.search(b["links"], u)]
            out = []
            for u, w in hits:
                if u in known or len(out) >= LINKS_A_READ or (len(w) >= 8 and plainly_not(w, "", searched=True)):
                    continue
                try:
                    p = posting_of(feed_text(u), u, w)
                    time.sleep(0.5)
                except Exception:
                    continue
                if p["title"] and len(p["text"]) >= 200:
                    out.append({**p, "url": u, "company": p["company"] or (b["name"] if b.get("employer") else "")})
            return out, len(hits)
        fam, _ = ats.detect(b.get("ats") or b["url"])
        if fam and not b.get("ats"):
            b["ats"] = b["url"]
        if not fam:
            page = feed_text(b["url"])
            found = postings_in(page, b["url"])
            if found:
                return found, len(found)
            fam, m = ats.detect(page)            # a careers page that shows the board of a hiring system
            if fam:
                b["ats"] = "https://" + m.group(0)
        if not fam:
            return [], 0
        every = ats.read(b.get("ats") or b["url"], want=lambda t, where: in_reach(t, where, b["name"]), company=b["name"]) or []
        return [p for p in every if in_reach(p["title"], p["location"], p["company"] or b["name"])], len(every)
    except Exception as ex:
        return None, f"the site could not be read plainly ({str(ex)[:80]})"


def take_in(found, source):
    """postings found on a site, into the ledger: the same filters and the same check for one seen before as any search"""
    rows, fresh, added, skipped, thin = ledger(), [], [], 0, []
    for p in found if isinstance(found, list) else []:
        title, company = str(p.get("title") or "").strip(), str(p.get("company") or "").strip() or "(company not named)"
        if not title:
            continue
        text = str(p.get("text") or "").strip()
        e, new = put(rows, str(p.get("url") or ""), title, company, str(p.get("location") or ""), source, text, searched=True,
                     **({"published": p["published"]} if p.get("published") else {}), apply={"method": "external", "url": str(p.get("url") or ""), "questions": []})
        if not new:
            continue
        if e["state"] == "new" and len(text) < 200:      # a title alone cannot be judged: it is not kept until its text comes with it
            rows.remove(e)
            thin.append({"title": title, "company": company, "url": p.get("url")})
            continue
        fresh.append(e)
        if e["state"] == "new":
            added.append({"id": e["id"], "title": title, "company": company, "location": e["location"]})
        else:
            skipped += 1
    if fresh:
        keep_new(fresh)
    return added, skipped, thin


def cmd_board(a):
    rows = rj(BOARDS, [])
    if a.what == "list":
        return {"sites": [{**b, "notes": board_notes(b["key"]) or None} for b in rows],
                "say": f"{len(rows)} job sites of their own are saved." if rows else "No job site of their own is saved.",
                "next": "each one: jobs.py board read NAME" if rows else "jobs.py board add NAME --url \"the address of their search there, filters included\""}
    if a.what == "add":
        if not a.name or not re.match(r"https?://", a.url or ""):
            raise Refused("board add NAME --url https://... : the address of their search on that site, with its filters in it (a bookmark is exactly that)")
        key = slug_of(a.name)
        rows = [b for b in rows if b["key"] != key] + [{"key": key, "name": a.name.strip(), "url": a.url.strip(), "how": "", "added": dt.date.today().isoformat()}]
        wj(BOARDS, rows)
        return {"site": key, "saved": True, "next": f"jobs.py board read {key}: it tries the page by plain fetch first and says what to do when that is not enough"}
    if a.what == "remove":
        rows, b = board_of(a.name)
        wj(BOARDS, [x for x in rows if x is not b])
        return {"removed": b["key"]}
    rows, b = board_of(a.name)
    if a.what == "learn":
        text = open(a.file, encoding="utf-8", errors="replace").read().strip()
        if len(text) < 40:
            raise Refused("notes that short teach nothing: how the list is laid out, how to get the next page, where a posting's full text is, what tripped you")
        if re.search(r"(?i)\b(password|passwort|mot de passe)\s*[:=]\s*\S+", text):
            raise Refused("no password belongs in notes")
        os.makedirs(BOARD_NOTES, exist_ok=True)
        with open(os.path.join(BOARD_NOTES, b["key"] + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(f"<!-- {b['name']}: learnt {dt.date.today()} -->\n" + text[:6000] + "\n")
        return {"site": b["key"], "notes_saved": True}
    if a.what == "sift":
        # the titles of a list, before any posting is opened: which are worth opening (not seen before, not ruled out by the title)
        rows_l = ledger()
        listed = rj(a.file, None)
        if not isinstance(listed, list):
            raise Refused("--file is a JSON list of {title, company, location, url} as the list shows them")
        open_these, known, out = [], 0, 0
        for p in listed:
            title, company = str(p.get("title") or ""), str(p.get("company") or "")
            if not title:
                continue
            if twin_of(rows_l, key_of(str(p.get("url") or ""), title, company), title, company):
                known += 1
            elif plainly_not(title, str(p.get("location") or ""), searched=True, company=company):
                out += 1
            else:
                open_these.append(p)
        return {"open": open_these, "seen_before": known, "ruled_out_by_title": out,
                "next": f"open each of `open`, take its full text, then: jobs.py board take {b['key']} --file found.json (a JSON list of {{title, company, location, url, text}})"}
    if a.what == "take":
        found = rj(a.file, None)
        if not isinstance(found, list):
            raise Refused("--file is a JSON list of {title, company, location, url, text}")
        added, skipped, thin = take_in(found, b["name"])
        b.update({"how": b.get("how") or "browser", "read": dt.date.today().isoformat()})
        wj(BOARDS, rows)
        return {"new": added, "found": len(added), "passed_over": skipped, **({"without_text": thin, "hint": "these came without their text and were not kept: open each and send it again with its text"} if thin else {}),
                "next": "judge them: jobs.py next" if added else None}
    if a.what == "read":
        by_hand = {"how": "browser", "site": b["key"], "url": b["url"], "notes": board_notes(b["key"]) or None, "steps": [
            "1. Open the address in the person's own browser (one new tab). A sign-in wall, a CAPTCHA or a cookie wall you cannot decline: stop and say so; never sign in for them.",
            "2. Notes exist: follow them. None: read the page as text and work out how the list is laid out, how to reach the next page (two or three pages at most), where a posting's full text is.",
            f"3. Collect what the list shows as a JSON list of {{title, company, location, url}}, then: jobs.py board sift {b['key']} --file list.json. It answers which ones to open.",
            f"4. Open only those, take each one's full text, and: jobs.py board take {b['key']} --file found.json.",
            f"5. The first time, or when something changed: write what you learnt and jobs.py board learn {b['key']} --file notes.md. Close the tab.",
            "Read only: never apply, save, follow or message from here."]}
        if b.get("how") == "browser":
            return by_hand
        found, listed = site_postings(b)
        if found is None:
            return {**by_hand, "fetch": listed}
        if b.get("ats"):
            wj(BOARDS, rows)
        if not found and not b.get("ats") and not b.get("links"):
            b["how"] = "browser"
            wj(BOARDS, rows)
            return {**by_hand, "fetch": "the page does not carry its postings as data: it is read in the browser from now on"}
        added, skipped, thin = take_in(found, b["name"])
        b.update({"how": "fetch", "read": dt.date.today().isoformat()})
        wj(BOARDS, rows)
        return {"how": "fetch", "site": b["key"], "listed": listed if isinstance(listed, int) else len(found), "new": added, "found": len(added), "passed_over": skipped,
                **({"without_text": thin[:20], "hint": "the list gives these without their text: open each address and send it with its text through `board take`"} if thin else {}),
                "next": "judge them: jobs.py next" if added else None}
    raise Refused("board list | add NAME --url U | read NAME | sift NAME --file F | take NAME --file F | learn NAME --file F | remove NAME")


def cmd_next(a):
    new = [e for e in ledger() if e["state"] == "new"]
    if not new:
        return {"none": True, "say": "No new postings wait for a judgement."}
    e = new[0]
    c = criteria()
    rub = rubric()
    if rub:
        how = ("Judge the WORK the posting describes, not its keywords, against criteria.goal. Score each dimension of criteria.rubric from 0 to 10 as its guide says: "
               f"jobs.py judge ID --scores {','.join(d['key'] + '=N' for d in rub)} --why \"one sentence: what the work is, and what speaks against it\". "
               "If one of criteria.exclude applies, add --out \"which one\": the posting is passed over whatever its scores. "
               "The tool computes the fit from the weights and ranks; never bend a score to reach a fit you have in mind.")
    else:
        how = "jobs.py judge ID --fit 0-100 --why \"one sentence\": how well the WORK fits criteria.goal (not the keywords), and what speaks against it."
    return {"id": e["id"], "title": e["title"], "company": e["company"], "location": e["location"], "url": e["url"], "text": e["text"][:7000], "waiting": len(new),
            "criteria": {k: c[k] for k in JUDGE_KEYS if k in c}, "next": how}


def cmd_judge(a):
    rows, e = find(a.id)
    rub = rubric()
    more = {}
    if rub and a.scores:
        try:
            scores = {k.strip(): float(v) for k, v in (p.split("=") for p in a.scores.split(",") if p.strip())}
        except ValueError:
            raise Refused("--scores is key=number pairs, like " + ",".join(d["key"] + "=7" for d in rub))
        lack = [d["key"] for d in rub if d["key"] not in scores]
        if lack or any(not 0 <= v <= 10 for v in scores.values()):
            raise Refused("every dimension gets a score from 0 to 10; missing or out of range: " + ", ".join(lack or [k for k, v in scores.items() if not 0 <= v <= 10]))
        fit = fit_of(scores)
        more["scores"] = {d["key"]: scores[d["key"]] for d in rub}
    elif rub:
        raise Refused("this profile scores by dimension: --scores " + ",".join(d["key"] + "=N" for d in rub) + " (jobs.py next shows the guides)")
    elif a.fit is None or not 0 <= a.fit <= 100:
        raise Refused("--fit is 0 to 100")
    else:
        fit = a.fit
    out = (a.out or "").strip()
    if out:
        fit = min(fit, 40)
    floor = int(criteria().get("min_fit", 70))
    e.pop("scores", None)
    e.update({"fit": fit, "why": (("out: " + out + ". ") if out else "") + a.why.strip()[:400], "state": "fit" if fit >= floor and not out else "skipped", "judged": int(time.time()), **more})
    save_ledger(rows)
    return {"id": e["id"], "state": e["state"], "fit": fit, **({"next": f"write his CV and letter for it, then: jobs.py tailor {e['id']} --cv cv.json --letter letter.json"} if e["state"] == "fit" else {})}


def cmd_rejudge(a):
    """the criteria changed: postings judged before go back to `new` to be judged again (never one he declined, one applied to, or one already written for)"""
    rows = ledger()
    n = 0
    live = [e for e in rows if e["state"] in ("fit", "new")]
    for i, e in enumerate(live):          # the same posting kept twice from two boards: one stays
        for o in live[:i]:
            if o["state"] != "skipped" and same_title(o["title"], e["title"]) and firm(o["company"]) & firm(e["company"]):
                e.update({"state": "skipped", "twin": o["id"], "why": f"the same posting as {o['id']} ({o['source']})"})
                break
    for e in rows:
        again = e["state"] == "fit" or (e["state"] == "skipped" and e.get("judged") and not e.get("declined") and not e.get("twin") and (e.get("fit") or 0) >= a.above)
        if again:
            e.update({"state": "new", "fit_before": e.get("fit"), "why_before": e.get("why")})
            n += 1
    save_ledger(rows)
    return {"again": n, "say": f"{n} postings go back to be judged under the criteria as they are now.", "next": "jobs.py next"}


def cmd_tailor(a):
    rows, e = find(a.id)
    if e["state"] not in ("fit", "ready", "needs_him"):
        raise Refused(f"that posting is {e['state']}: only one judged a fit gets a CV and a letter")
    f = facts()
    cv_in, letter_in = rj(a.cv, None), rj(a.letter, None)
    if not isinstance(cv_in, dict) or not isinstance(letter_in, dict):
        raise Refused("--cv and --letter are JSON files (see SKILL.md for their shape)")
    cv_data, p1 = check_cv(cv_in, f, e)
    letter_data, p2 = check_letter(letter_in, f, e)
    if p1 + p2:
        return {"ok": False, "id": e["id"], "refused": p1 + p2, "next": "fix exactly these and run tailor again; the facts are in facts.json and nothing else may be said"}
    folder = os.path.join(jobs_folder(), f"{dt.date.today():%Y-%m-%d} {slug(e['company'], 30)} {slug(e['title'], 40)}")
    os.makedirs(folder, exist_ok=True)
    who = slug(f.get("name"), 30).replace("-", "_")
    cv_out, letter_out = os.path.join(folder, f"{who}_CV.pdf"), os.path.join(folder, f"{who}_{LETTER_WORD.get(letter_data.get('language'), 'Letter')}_{slug(e['company'], 24)}.pdf")
    job = os.path.join(tempfile.mkdtemp(prefix="jobs-"), "job.json")
    wj(job, {"cv": cv_data, "cv_out": cv_out, "letter": letter_data, "letter_out": letter_out, "layout": layout()})
    r = subprocess.run([python_with("reportlab"), os.path.join(DIR, "render.py"), job], capture_output=True, text=True, encoding="utf-8", timeout=120)
    try:
        pages = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        raise Refused("the PDFs could not be drawn: " + (r.stderr or r.stdout)[-300:])
    missing = pages.pop("missing", "")
    if missing:                                         # better no PDF than one with black squares in a name
        for p in (cv_out, letter_out):
            try:
                os.remove(p)
            except OSError:
                pass
        raise Refused(f"these letters cannot be printed with the fonts on this computer: {' '.join(missing)}. Install a font that has them (Arial, Liberation Sans or DejaVu Sans), or write them differently in the facts.")
    over = [k for k, v in pages.items() if v > 1]
    if over:
        return {"ok": False, "id": e["id"], "refused": [f"{k.split('_')[0]}: {pages[k]} pages (one page each: cut bullets or sentences)" for k in over], "next": "shorten and run tailor again"}
    wj(os.path.join(folder, "posting.json"), {k: e.get(k) for k in ("title", "company", "location", "url", "source", "text")})
    wj(os.path.join(folder, "cv.json"), cv_in); wj(os.path.join(folder, "letter.json"), letter_in)
    e.update({"state": "ready", "folder": folder, "cv": cv_out, "letter": letter_out, "tailored": int(time.time())})
    save_ledger(rows)
    return {"id": e["id"], "state": "ready", "cv": cv_out, "letter": letter_out, "folder": folder,
            "next": f"applying: jobs.py apply {e['id']} (the jobs skill, 'Applying'); `jobs.py page` shows them all"}


def preview(kind="cv", look=None):
    """a PDF of how their documents look, from their facts as they are: the bytes"""
    f = facts()
    if not (f.get("name") and f.get("experience")):
        raise Refused("a preview needs your facts first (your name and your experience)")
    cv_data, _ = check_cv({"headline": "Here go two sentences written for each posting: what you have done that proves you can do that role, and why you want it."}, f)
    sample = {**{k: f.get(k) for k in ("name", "location", "phone", "email", "linkedin")}, "to": ["The company", "Its city"], "date": f"{(f.get('location') or '').split(',')[0]}, {dt.date.today():%d %B %Y}".strip(", "),
              "subject": "Application: the role", "greeting": "Dear hiring team,", "closing": "Kind regards,",
              "paragraphs": ["This is how a letter of yours is laid out. Its words are written for each posting, from your facts and your own projects only, and checked against them before anything is drawn."] * 3}
    out = os.path.join(tempfile.mkdtemp(prefix="jobs-"), "preview.pdf")
    job = out + ".json"
    wj(job, {"layout": {**layout(), **(look or {})}, **({"cv": cv_data, "cv_out": out} if kind == "cv" else {"letter": sample, "letter_out": out})})
    r = subprocess.run([python_with("reportlab"), os.path.join(DIR, "render.py"), job], capture_output=True, text=True, encoding="utf-8", timeout=120)
    if not os.path.isfile(out):
        raise Refused("the preview could not be drawn: " + (r.stderr or r.stdout)[-300:])
    with open(out, "rb") as fh:
        data = fh.read()
    shutil.rmtree(os.path.dirname(out), ignore_errors=True)
    return data


# ---------------------------------------------------------------- applying
# Who may send an application: he, by a standing rule he said yes to (so many a day, until a day), or by a yes to one
# posting. The yes is checked by the host program, when there is one (see HOST), never read from a file a model could write.

RULE = data("rule.json")
ACCOUNTS = data("accounts.json")
SITES = data("sites")                        # learnt here; the notes that ship with the skill (its sites/ folder) are read when there is none
FAMILIES = [("workday", r"myworkdayjobs\.com|\.workday\.com"), ("greenhouse", r"greenhouse\.io"), ("lever", r"lever\.co"), ("ashby", r"ashbyhq\.com"),
            ("smartrecruiters", r"smartrecruiters\.com"), ("successfactors", r"successfactors\.|sapsf\."), ("taleo", r"taleo\.net"), ("workable", r"workable\.com"),
            ("teamtailor", r"teamtailor\.com"), ("personio", r"personio\.(de|com)"), ("recruitee", r"recruitee\.com"), ("bamboohr", r"bamboohr\.com"),
            ("icims", r"icims\.com"), ("oracle", r"oraclecloud\.com"), ("avature", r"avature\.net"), ("jobvite", r"jobvite\.com"), ("softgarden", r"softgarden\."),
            ("linkedin", r"linkedin\.com"), ("jobs.ch", r"jobs\.ch|jobup\.ch")]


def gate():
    """what checks his yes. With a host program: the host's own check. Alone: nothing can check it, so nothing is ever sent by a rule and each send is asked in the chat."""
    return HOST.gate() if HOST is not None and hasattr(HOST, "gate") else None


def host_of(url):
    """the site an application is made on. Systems that serve every employer from one address (SuccessFactors, Taleo,
    SmartRecruiters...) are told apart by the employer in the address: an account or a note there is that employer's."""
    import urllib.parse
    u = urllib.parse.urlparse(url if "://" in str(url) else "https://" + str(url))
    h = re.sub(r"^www\.", "", u.netloc.lower())
    if "~" in str(url) and "/" not in str(url):
        return str(url).lower()
    q = urllib.parse.parse_qs(u.query)
    who = ""
    if re.search(r"successfactors\.|sapsf\.", h):
        who = (q.get("company") or [""])[0]
    elif re.search(r"smartrecruiters\.com|lever\.co|ashbyhq\.com|greenhouse\.io|workable\.com|recruitee\.com", h):
        who = (u.path.strip("/").split("/") or [""])[0]
    who = re.sub(r"[^a-z0-9-]", "", who.lower())
    return h + ("~" + who if who else "")


def family_of(host):
    return next((n for n, rx in FAMILIES if re.search(rx, host)), "")


def notes_of(name):
    for top in (SITES, os.path.join(DIR, "sites")):
        try:
            return open(os.path.join(top, re.sub(r"[^a-z0-9.~-]", "_", name.lower()) + ".md"), encoding="utf-8").read()
        except OSError:
            pass
    return ""


def rule_now():
    """the standing rule if it holds today: {a_day, until, left_today}, else None"""
    r = rj(RULE, {})
    if not r.get("on"):
        return None
    if r.get("until") and dt.date.today().isoformat() > r["until"]:
        return None
    today = dt.date.today().isoformat()
    sent = sum(1 for e in ledger() if e.get("applied_on") == today and e.get("by") == "rule")
    return {**r, "left_today": max(0, int(r.get("a_day", 3)) - sent)}


def rule_here(a_day, days):
    """the standing rule switched on by the person themselves, in the app's own page (server.py): their click there is
    their yes. Never called for an agent: an agent asks through cmd_allow, where a host program checks the yes."""
    n, days = max(1, min(10, int(a_day or 3))), max(1, min(45, int(days or 14)))
    until = dt.date.today() + dt.timedelta(days=days)
    wj(RULE, {"on": True, "a_day": n, "until": until.isoformat(), "min_fit": int(criteria().get("min_fit", 70)), "since": time.strftime("%Y-%m-%d %H:%M"), "approved_by": "the person, in the app"})
    return {"rule": rule_now(), "say": f"Done: up to {n} a day until {until:%A %d %B}, for postings judged a fit of {int(criteria().get('min_fit', 70))} or more."}


def cmd_allow(a):
    """the standing rule: prepare the one question, then record his yes"""
    if a.what == "status":
        return {"rule": rule_now(), "say": "No standing rule: each application needs your yes." if not rule_now() else None}
    if a.what == "stop":
        wj(RULE, {**rj(RULE, {}), "on": False, "stopped": time.strftime("%Y-%m-%d %H:%M")})
        return {"rule": None, "say": "Stopped. Nothing more is sent without your yes."}
    g = gate()
    if a.what in ("accounts", "answers"):                          # the two other things only they allow. Taking one back needs no yes.
        from . import autopilot
        if getattr(a, "off", False):
            return {"alone": autopilot.set_alone(a.what, False), "say": "Off."}
        if g is None:
            raise Refused("that switch is theirs, in the app's own page (Autopilot, \"How much it does alone\"): say where it is, never set it for them")
        if not a.confirm:
            ask = {"accounts": "Shall I make the accounts that employers' career sites want, with your e-mail and a password I keep in this computer's keychain, accepting each site's terms in your name?",
                   "answers": "Shall I send the answers I draft for application forms without you reading each one, whenever they pass the check against your facts?"}[a.what]
            return g.prepare({"do": "jobs-" + a.what}, ask=ask, command=f"jobs.py allow {a.what}")
        if g.take(a.confirm).get("do") != "jobs-" + a.what:
            raise Refused("that id is not this question: prepare it again")
        r = autopilot.set_alone(a.what, True)
        g.done({"jobs": a.what, "scheduled": "rule"})
        return {"alone": r, "say": "Done."}
    if g is None:
        raise Refused("no standing rule here, where nothing can check that the person said so: each application is shown to the person and sent only on their yes in the chat")
    if not a.confirm:
        n = max(1, min(10, a.a_day))
        try:
            until = dt.date.fromisoformat(a.until) if a.until else dt.date.today() + dt.timedelta(days=14)
        except ValueError:
            raise Refused("--until is a day, YYYY-MM-DD")
        if not dt.date.today() < until <= dt.date.today() + dt.timedelta(days=45):
            raise Refused("the rule ends within 45 days at most (he renews it): give an --until inside that")
        floor = int(criteria().get("min_fit", 70))
        ask = (f"Shall I send job applications for you myself, without asking each time: at most {n} a day until {until:%A %d %B}, only to postings I judged a fit of {floor} or more, "
               f"with the CV and letter I wrote from your facts, accepting each site's applicant privacy notice where it is required to apply?")
        return g.prepare({"do": "jobs-rule", "a_day": n, "until": until.isoformat(), "min_fit": floor}, ask=ask, command="jobs.py allow rule")
    what = g.take(a.confirm)
    if what.get("do") != "jobs-rule":
        raise Refused("that id is not a prepared rule: prepare it again")
    wj(RULE, {"on": True, "a_day": what["a_day"], "until": what["until"], "min_fit": what["min_fit"], "since": time.strftime("%Y-%m-%d %H:%M"), "approved_by": getattr(g, "approved_by", "")[:200]})
    g.done({"rule": "jobs", "a_day": what["a_day"], "until": what["until"], "scheduled": "rule"})
    return {"rule": rule_now(), "say": f"Done: up to {what['a_day']} a day until {what['until']}."}


RULES_OF_THE_FORM = [
    "Fill only what is asked, from `him`, `answers` and the two files. A question with no answer here is never guessed: `jobs.py question ID \"the question as the form puts it\"` and stop this application.",
    "Never type or read a password, a verification code, an ID, passport or social security number, a bank detail. A page that wants one: `jobs.py needs-him`.",
    "A CAPTCHA or an 'are you human' check is his: `jobs.py needs-him`, never a try at it.",
    "Gender, ethnicity, disability, veteran and the like: 'prefer not to say' or left empty; if the form will not go on without a real answer, `jobs.py question`.",
    "Tick only the applicant privacy notice / data processing consent the form requires to apply. Never a newsletter, talent pool, marketing or background-check box.",
    "Before the last button: read the whole form back (every field, the two file names shown). Anything wrong or empty that is required: fix it or stop.",
    "An answer that reads 'ask me when a form needs it' is not an answer to type in: when the form needs it, `jobs.py question`.",
    "After the last button: wait for the page that confirms it and pass its words to `jobs.py applied ID --proof \"...\"`. No confirming page is not an application: `jobs.py failed`.",
    "What you learnt about this site (the path to the form, the fields, what tripped you, what worked): `jobs.py learn HOST --file notes.md` before you finish, sent or not."]


def cmd_apply(a):
    """everything needed to apply to one posting, and whether the last button may be pressed"""
    rows = ledger()
    if a.id:
        rows, e = find(a.id)
    else:
        ready = sorted([e for e in rows if e["state"] == "ready"], key=lambda e: -int(e.get("fit") or 0))
        if not ready:
            return {"none": True, "say": "No posting has its CV and letter ready."}
        e = ready[0]
    if e["state"] not in ("ready", "needs_him"):
        raise Refused(f"that posting is {e['state']}: only one with its CV and letter ready is applied to")
    for k in ("cv", "letter"):
        if not os.path.isfile(e.get(k) or ""):
            raise Refused(f"its {k} file is gone: run tailor again")
    g, may, by = gate(), False, ""
    if g is None:
        a.confirm, a.ask = "", False
    if a.confirm:
        what = g.take(a.confirm)
        if what.get("do") != "jobs-apply" or what.get("id") != e["id"]:
            raise Refused("that id is not the yes for this posting: prepare it again")
        e["yes_at"], e["yes_words"] = int(time.time()), getattr(g, "approved_by", "")[:200]
        save_ledger(rows)
        g.done({"apply": e["id"], "company": e["company"], "title": e["title"]})
    if e.get("yes_at") and time.time() - e["yes_at"] < 6 * 3600:
        may, by = True, "his yes"
    else:
        r = rule_now()
        if r and r["left_today"] > 0 and int(e.get("fit") or 0) >= int(r.get("min_fit", 70)):
            may, by = True, "rule"
    if not may and a.ask:
        return g.prepare({"do": "jobs-apply", "id": e["id"]}, ask=f"Shall I send your application for {e['title']} at {e['company']}?", command=f"jobs.py apply {e['id']}")
    f = facts()
    ap = e.get("apply") or {}
    url = ap.get("url") or e.get("url") or ""
    host = host_of(url)
    fam = family_of(host)
    name = str(f.get("name") or "").split()
    acct = next((x for x in rj(ACCOUNTS, []) if x.get("host") == host), None)
    return {"id": e["id"], "title": e["title"], "company": e["company"], "start_at": url, "posting": e.get("url"), "how": ap.get("method") or "unknown",
            "host": host, "family": fam, "files": {"cv": e["cv"], "letter": e["letter"]},
            "letter_text": "\n\n".join((rj(os.path.join(e.get("folder") or "", "letter.json"), {}) or {}).get("paragraphs") or []),
            "him": {"first_name": " ".join(name[:-1]) or (name[0] if name else ""), "last_name": name[-1] if name else "", "email": f.get("email"), "phone": f.get("phone"),
                    "city": f.get("location"), "linkedin": f.get("linkedin"), "github": f.get("github")},
            "answers": {k: v for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and str(v).strip()},
            "form_answers": {**{q: v for q, v in (rj(ANSWERS, {}).get("_questions") or {}).items() if str(v).strip()}, **{q: v for q, v in (e.get("form_answers") or {}).items() if str(v).strip()}},
            "form_drafts": {q: d.get("text") for q, d in (e.get("form_drafts") or {}).items() if isinstance(d, dict) and d.get("text") and not d.get("problems")} or None,
            "documents": documents() or None,
            "documents_rule": "his own documents (permit, ID, diplomas) for upload fields; read the file NAMES only, never open them to copy an ID number anywhere",
            "account_here": acct or None,
            "site_notes": notes_of(host) or None, "family_notes": notes_of(fam) if fam else None,
            "may_send": may, "by": by,
            "send": ("you may press the last button for THIS posting" if may else
                     "fill everything, stop BEFORE the last button, show the person what will be sent and ask; press it only after their own yes in this chat, for this posting" if g is None else
                     f"fill everything, stop BEFORE the last button, leave the tab open, then: jobs.py apply {e['id']} --ask (it gives the one question for him)"),
            "rules": RULES_OF_THE_FORM}


def close(a, state, **more):
    rows, e = find(a.id)
    e.update({"state": state, **more})
    save_ledger(rows)
    return e


def cmd_applied(a):
    rows, e = find(a.id)
    if e["state"] == "applied":
        raise Refused("that one is marked as applied already: its stage and its history stay as they are")
    if len(a.proof.strip()) < 12:
        raise Refused("--proof is what the confirming page said, in its words")
    by = "his yes" if e.get("yes_at") and time.time() - e["yes_at"] < 6 * 3600 else ("rule" if (rule_now() or {}).get("left_today", 0) > 0 else ("his yes in the chat" if gate() is None else ""))
    if not by:
        e.update({"state": "needs_him", "why": "an application was reported sent without his yes or a rule that holds: he must know", "proof": a.proof.strip()[:400], "applied_on": dt.date.today().isoformat(), "by": "NOT ALLOWED"})
        save_ledger(rows)
        return {"ok": False, "error": "nothing allowed this application to be sent. Tell him now, plainly, what was sent and where."}
    e = close(a, "applied", applied_on=dt.date.today().isoformat(), by=by, proof=a.proof.strip()[:400], why=e.get("why"))
    return {"id": e["id"], "state": "applied", "say": f"Applied: {e['title']} at {e['company']}.", "left_today": (rule_now() or {}).get("left_today")}


def mark_applied(e, by, note=""):
    """they applied themselves and say so: the application starts its life here, once"""
    if e["state"] == "applied":
        raise Refused("that one is marked as applied already: its stage and its history stay as they are")
    note = " ".join(str(note or "").split())[:400]
    today = dt.date.today().isoformat()
    e.update({"state": "applied", "applied_on": today, "by": by, "proof": note or "marked as applied by hand", "stage": "applied", "outcome": "", "when": "",
              "history": [{"at": today, "what": "applied", "note": note}]})
    return e


def cmd_needs_him(a):
    e = close(a, "needs_him", needs=a.why.strip()[:400], needs_at=(a.at or "").strip(), needs_since=time.strftime("%Y-%m-%d %H:%M"))
    return {"id": e["id"], "state": "needs_him", "say": f"{e['title']} at {e['company']} needs you: {e['needs']}"}


def cmd_decline(a):
    """they said no to a posting (fit, ready or needs_him): it goes to Passed over"""
    _, e = find(a.id)
    if e["state"] == "applied":
        raise Refused("that application was sent: it cannot be passed over. Close it under Applications instead (withdrawn, rejected, no answer)")
    e = close(a, "skipped", why="declined by him" + (": " + a.why.strip()[:300] if a.why.strip() else ""), declined=int(time.time()))
    return {"id": e["id"], "state": "skipped", "say": f"Passed over: {e['title']} at {e['company']}."}


def cmd_failed(a):
    e = close(a, "failed", failed_why=a.why.strip()[:400])
    return {"id": e["id"], "state": "failed"}


def cmd_question(a):
    d = rj(ANSWERS, {})
    q = " ".join(a.text.split())[:300]
    d.setdefault("_questions", {})
    d["_questions"].setdefault(q, "")
    wj(ANSWERS, d)
    e = close(a, "needs_him", needs=f"a form question only you can answer: {q}", needs_since=time.strftime("%Y-%m-%d %H:%M"))
    return {"id": e["id"], "state": "needs_him", "ask_him": q, "then": f"jobs.py answers set-question \"{q}\" \"his answer in his words\"; the application can then be taken up again"}


def cmd_learn(a):
    name = re.sub(r"[^a-z0-9.~-]", "_", (host_of(a.site) if "." in a.site and a.site not in dict(FAMILIES) else a.site).lower())
    text = open(a.file, encoding="utf-8", errors="replace").read().strip()
    if len(text) < 40:
        raise Refused("notes that short teach nothing: the path to the form, its fields, what tripped you, what worked")
    if re.search(r"(?i)\b(password|passwort|mot de passe)\s*[:=]\s*\S+", text):
        raise Refused("no password belongs in notes")
    os.makedirs(SITES, exist_ok=True)
    wj_text = os.path.join(SITES, name + ".md")
    with open(wj_text, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"<!-- {name}: learnt {dt.date.today()} -->\n" + text[:6000] + "\n")
    return {"site": name, "saved": wj_text}


def cmd_site(a):
    h = host_of(a.site) if "." in a.site else a.site.lower()
    fam = family_of(h)
    return {"site": h, "family": fam, "notes": notes_of(h) or None, "family_notes": notes_of(fam) if fam else None,
            "account": next((x for x in rj(ACCOUNTS, []) if x.get("host") == h), None)}


def cmd_account(a):
    """an account that now exists for him on a site: where, which login, where the password is kept. Never the password."""
    h = host_of(a.site)
    rows = [x for x in rj(ACCOUNTS, []) if x.get("host") != h]
    rows.append({"host": h, "company": a.company, "login": a.login, "password": a.password_kept or "in Chrome's password manager (he set it)", "made": dt.date.today().isoformat(),
                 "made_by": a.made_by, "verified": bool(a.verified), "sign_in": a.sign_in or ""})
    wj(ACCOUNTS, rows)
    return {"account": rows[-1]}


def jobs_folder():
    """where the CVs and letters are kept: JOBS_FOLDER, else what they chose, else Documents (or, when the data lives
    somewhere of its own through JOBS_HOME, a folder inside it: a second set of data never writes into the first one's)"""
    own = os.path.join(HOME, "applications") if os.environ.get("JOBS_HOME") else "~/Documents/Job applications"
    return os.path.normpath(os.environ.get("JOBS_FOLDER") or os.path.expanduser(criteria().get("folder") or own))


def documents_folder():
    """his own documents (permit, ID, diplomas) to upload on forms: criteria.json documents_folder, relative to the jobs folder"""
    rel = criteria().get("documents_folder")
    return os.path.join(jobs_folder(), rel) if rel else None


def documents():
    """the NAMES of his documents (never their content)"""
    top = documents_folder()
    if not top or not os.path.isdir(top):
        return []
    return sorted(os.path.join(r, n) for r, _, fs in os.walk(top) for n in fs if not n.startswith(("~$", ".")))


OPEN_FITS = ("needs_him", "ready", "fit")    # judged a fit and not applied yet


def regions():
    """how the shortlist is split (criteria.json `regions`): [(key, name, note, words)]; the one without words takes the rest. None given: one list."""
    rs = [(r["key"], r.get("name") or r["key"], r.get("note") or "", [fold(w) for w in r.get("words") or []]) for r in criteria().get("regions") or [] if r.get("key")]
    return rs or [("all", "All", "", [])]


def region_of(location):
    loc = fold(location or "")
    rs = regions()
    for k, _, _, ws in rs:
        if ws and any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", loc) for w in ws):
            return k
    return next((k for k, _, _, ws in rs if not ws), rs[-1][0])


NO_ACCOUNT = ("greenhouse", "lever", "ashby", "workable", "recruitee", "teamtailor", "personio", "smartrecruiters", "bamboohr")
ACCOUNT = ("workday", "successfactors", "taleo", "oracle", "icims", "avature", "jobvite", "softgarden")


def how_of(e, accounts=None):
    """how one applies to a posting, easiest first: (0 a form right there, 1 the employer's site without an account or with his, 2 not known yet, 3 an account to make), in words"""
    ap = e.get("apply") or {}
    m, url = ap.get("method") or "", ap.get("url") or ""
    if m == "form":
        return 0, "form on jobs.ch"
    if m == "linkedin_easy_apply":
        return 0, "LinkedIn Easy Apply"
    if m == "efinancialcareers":
        return 1, "on eFinancialCareers (one account there serves all)"
    if not url or re.search(r"linkedin\.com|efinancialcareers\.", url):
        url = e.get("url") if e.get("source") not in ("linkedin", "efinancialcareers", "jobs.ch") else ""
    if not url:
        return 2, "employer's site (not opened yet)"
    host = host_of(url)
    fam = family_of(host)
    if any(x.get("host") == host for x in (rj(ACCOUNTS, []) if accounts is None else accounts)):
        return 1, "employer's site, your account exists"
    if fam in NO_ACCOUNT:
        return 1, f"employer's site, no account needed ({fam})"
    if fam in ACCOUNT:
        return 3, f"employer's site, account to make ({fam})"
    return 2, "employer's site"


def open_fits(rows=None):
    """every posting judged a fit and not applied yet, split by region; in each: the ones easiest to apply to first, then the best fit"""
    rows = ledger() if rows is None else rows
    accounts = rj(ACCOUNTS, [])
    fits = [e for e in rows if e["state"] in OPEN_FITS]
    for e in fits:
        e["_how"] = how_of(e, accounts)
    fits.sort(key=lambda e: (e["_how"][0], -(e.get("fit") or 0), -(e.get("found") or 0)))
    return {k: [e for e in fits if region_of(e.get("location")) == k] for k, _, _, _ in regions()}


def book(quiet=False):
    """the workbook he checks, written again from the ledger (skipped without a word when he has it open)"""
    rows = sorted(ledger(), key=lambda e: -(e.get("found") or 0))
    day = lambda t: time.strftime("%Y-%m-%d", time.localtime(t)) if t else ""
    lab = {"applied": "Applied", "ready": "Ready", "needs_him": "Needs you", "fit": "A fit", "new": "Not judged", "failed": "Failed"}
    apps = [[e.get("applied_on") or "", lab.get(e["state"], e["state"]), e["company"], e["title"], e.get("location"), e.get("fit"), e.get("source"), (e.get("apply") or {}).get("method"),
             e.get("by"), e.get("proof") or e.get("needs") or e.get("failed_why") or e.get("why"), e.get("url"), e.get("folder"), day(e.get("found"))]
            for e in rows if e["state"] == "applied"]
    apps.sort(key=lambda r: r[0] or "")
    accts = [[x.get("made"), x.get("company"), x.get("host"), x.get("login"), x.get("password"), "yes" if x.get("verified") else "no", x.get("made_by"), x.get("sign_in")] for x in rj(ACCOUNTS, [])]
    todo = {"needs_him": lambda e: e.get("needs") or "create the account", "ready": lambda e: "validate and send (CV and letter are written)"}
    needs = [[e.get("needs_since") or day(e.get("judged") or e.get("found")), e["company"], e["title"], todo[e["state"]](e), e.get("fit"),
              e.get("needs_at") or (e.get("apply") or {}).get("url") or e.get("url"), e["id"]]
             for s in ("needs_him", "ready") for e in rows if e["state"] == s]
    by_region = open_fits(rows)
    rub = rubric()
    marks = lambda e: " · ".join(f"{d.get('name') or d['key']} {e['scores'][d['key']]:g}" for d in rub if d["key"] in (e.get("scores") or {}))
    fits = {k: [[e.get("fit"), e["company"], e["title"], e.get("location"), e["_how"][1], marks(e), e.get("why"), e.get("url"), e["id"]] for e in by_region[k]] for k, _, _, _ in regions()}
    folder = jobs_folder()
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "Job applications.xlsx")
    open_details = sum(1 for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and not str(v).strip())
    passed = [[day(e.get("found")), e["company"], e["title"], e.get("location"), e.get("fit"), e.get("why"), e.get("url")] for e in rows if e["state"] == "skipped"][:400]
    data = {"sheets": [["Applications", ["Applied on", "State", "Company", "Role", "Where", "Fit", "Found on", "Applied through", "Sent by", "Proof / what it waits for / why", "Posting", "Folder", "Found"], apps],
                       ["Accounts", ["Made", "Company", "Site", "Login", "Password", "Verified", "Made by", "Sign-in page"], accts],
                       ["Needs you", ["Since", "Company", "Role", "What you must do", "Fit", "Posting", "Id"], needs],
                       *[[f"Fits - {name}"[:31], ["Fit", "Company", "Role", "Where", "Apply via", "Scores (0-10)", "Why", "Posting link", "Id"], fits[k]] for k, name, _, _ in regions()],
                       ["Passed over", ["Found", "Company", "Role", "Where", "Fit", "Why", "Posting"], passed]]}
    job = os.path.join(tempfile.mkdtemp(prefix="jobs-"), "book.json")
    wj(job, data)
    try:
        r = subprocess.run([python_with("openpyxl"), os.path.join(DIR, "book.py"), job, out], capture_output=True, text=True, encoding="utf-8", timeout=120)
        ok = r.returncode == 0
        err = (r.stderr or "")[-200:]
    except Refused as ex:
        ok, err = False, str(ex)
    if not ok and not quiet:
        raise Refused("the workbook could not be written (is it open in Excel?): " + err)
    return {"book": out, "written": ok, "applications": len(apps), "accounts": len(accts), "needs_him": len(needs), **{"fits_" + k: len(fits[k]) for k, _, _, _ in regions()}, "answers_missing": open_details}


def cmd_book(a):
    return book()


def cmd_show(a):
    _, e = find(a.id)
    return {k: (v[:1500] if k == "text" else v) for k, v in e.items()}


def cmd_style(a):
    """his own rules for a CV and a letter (profile style.md): they win over the general ones in the skill"""
    try:
        return {"style": open(prof("style.md"), encoding="utf-8").read()}
    except OSError:
        return {"style": None, "say": "No style of his own: the general rules of the skill apply."}


def cmd_setup(a):
    """the profile of the person this works for: makes the folder from the examples when it is not there, and says what is still to ask"""
    made = []
    os.makedirs(PROFILE, exist_ok=True)
    ex = os.path.join(DIR, "profile.example")
    for n in sorted(os.listdir(ex)) if os.path.isdir(ex) else []:
        if not os.path.exists(prof(n)):
            shutil.copy(os.path.join(ex, n), prof(n))
            made.append(n)
    f, c, ans, pr = facts(), criteria(), rj(ANSWERS, {}), rj(PROJECTS, {})
    blank_c = rj(os.path.join(ex, "criteria.json"), {})
    own = lambda *keys: all(c.get(k) and c.get(k) != blank_c.get(k) for k in keys)   # still the example's placeholder is not an answer
    blank = [k for k, v in ans.items() if not k.startswith("_") and not str(v).strip()]
    steps = [
        ("who you are", "about", bool(f.get("name") and f.get("experience")),
         "His CV: a file of his, or his LinkedIn profile read in his own browser (linkedin.com/in/me/details/experience/, /education/, /skills/). Write facts.json from it in his words and read it back to him; only what he confirms stays.",
         "facts.json"),
        ("where applications are sent from", "about", bool(f.get("email")), "Which e-mail address and phone number go on applications?", "facts.json: email, phone"),
        ("what you want", "want", bool(c.get("goal")), "In his own words: what kind of work, in which sectors, and what he wants it to lead to. Keep his words as criteria.goal.", "criteria.json: goal"),
        ("what is out", "want", own("exclude"), "What he does not want at all (kinds of role, kinds of company, his current employer, levels too junior or too senior).", "criteria.json: exclude, not, not_companies, experience"),
        ("where", "want", bool(c.get("country")) and own("places"), "Which country, which cities or regions, and whether the shortlist is split by region.", "criteria.json: country, places, search_places, regions, linkedin_places"),
        ("how a posting is scored", "want", own("rubric"), "From his goal, write three to five dimensions (what makes a role good for HIM), each with a weight and a 0-10 guide; read them back to him.", "criteria.json: rubric, min_fit"),
        ("what to look for", "want", own("searches", "title_any"), "Derive the searches and the title words from his goal and sectors; he need not be asked.", "criteria.json: searches, title_any, linkedin_searches"),
        ("what forms ask", "applying", not blank, "Ask each missing answer once (work permit, notice period, salary expectation, address...): " + (", ".join(blank) or "none missing"), "jobs.py answers set KEY \"value\""),
        ("what a letter can draw on", "about", bool(pr.get("projects") or pr.get("interests") or pr.get("none")), "His own projects and interests, each in a sentence or two of his.", "projects.json"),
        ("job sites of your own", "sources", bool(rj(BOARDS, [])) or bool(c.get("no_own_sites")),
         "Do they already search on sites of their own (bookmarked searches with filters, employers' careers pages)? Each one: jobs.py board add NAME --url ADDRESS, then jobs.py board read NAME to learn it. None: set no_own_sites to true in criteria.json.",
         "jobs.py board add"),
        ("who sends", "applying", True, "Each application waits for his yes unless he gives a standing rule himself: jobs.py allow rule. Never set for him.", "his spoken yes"),
    ]
    todo = [{"step": n, "area": area, "ask": q, "goes_into": w} for n, area, done, q, w in steps if not done]
    return {"profile": PROFILE, "made": made, "done": [n for n, _, done, _, _ in steps if done], "to_do": todo,
            "say": "The job search is set up." if not todo else f"{len(todo)} things to settle before the job search can run: " + ", ".join(t["step"] for t in todo) + ".",
            "how": "One question at a time, in order; write each answer into the profile file named, in his words. About ten minutes for someone new."}


# ---------------------------------------------------------------- after it is sent
# An application that was sent goes on: an answer, an interview, an offer, an end. `stage` says where it stands,
# `history` what happened and when. Only the person (or their agent, on their word) moves it.

STAGES = [("applied", "Applied"), ("replied", "Heard back"), ("interview", "Interview"), ("offer", "Offer"), ("closed", "Closed")]
OUTCOMES = ("rejected", "withdrawn", "no answer", "accepted")


def stage_of(e):
    return e.get("stage") or "applied"


def history_of(e):
    return e.get("history") or ([{"at": e.get("applied_on") or "", "what": "applied", "note": ""}] if e.get("state") == "applied" else [])


def waiting_days(e):
    """days since anything last happened on an application that still waits for the other side"""
    h = history_of(e)
    try:
        last = dt.date.fromisoformat(str(h[-1]["at"])[:10])
    except (ValueError, IndexError, KeyError, TypeError):
        return 0
    return max(0, (dt.date.today() - last).days)


def follow_up_due(e):
    days = int(criteria().get("follow_up_days") or 10)
    return e.get("state") == "applied" and stage_of(e) in ("applied", "replied") and waiting_days(e) >= days


def day_of(text):
    """a day as people type it (2027-01-15, 15.01.2027, 15/01/2027, with or without a time) -> 2027-01-15 or 2027-01-15 14:30"""
    t = " ".join(str(text or "").replace("T", " ").split())
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?: (\d{1,2})[:h.](\d{2}))?", t) or None
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.match(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?: (\d{1,2})[:h.](\d{2}))?", t)
        if not m:
            raise Refused(f"{text!r} is not a day I can read: give it as 2027-01-15 or 15.01.2027")
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
    try:
        day = dt.date(y, mo, d)
    except ValueError:
        raise Refused(f"{text!r} is not a day in the calendar")
    return day.isoformat() + (f" {int(m[4]):02d}:{m[5]}" if m[4] else "")


def cmd_stage(a):
    """moves an application on, or notes something that happened: --stage, or --event "followed up" """
    rows, e = find(a.id)
    if e["state"] != "applied":
        raise Refused(f"that posting is {e['state']}: only an application that was sent has stages (mark it applied first)")
    stage, event = str(getattr(a, "stage", "") or "").strip(), " ".join(str(getattr(a, "event", "") or "").split())[:80]
    note, when, outcome = " ".join(str(getattr(a, "note", "") or "").split())[:400], str(getattr(a, "when", "") or "").strip()[:40], str(getattr(a, "outcome", "") or "").strip()
    if stage and stage not in dict(STAGES):
        raise Refused("a stage is one of: " + ", ".join(k for k, _ in STAGES))
    if when:
        when = day_of(when)
    if not stage and not event:
        raise Refused("say what happened: --stage, or --event")
    if stage == "closed" and outcome not in OUTCOMES:
        raise Refused("closing needs how it ended: " + ", ".join(OUTCOMES))
    h = history_of(e)
    h.append({"at": dt.date.today().isoformat(), "what": stage or event, "note": note, **({"when": when} if when else {}), **({"outcome": outcome} if stage == "closed" else {})})
    e["history"] = h[-60:]
    if stage:
        e["stage"] = stage
        e["outcome"] = outcome if stage == "closed" else ""
        e["when"] = when if stage == "interview" else ""
    save_ledger(rows)
    name = dict(STAGES).get(stage, event)
    return {"id": e["id"], "stage": stage_of(e), "say": f"{e['title']} at {e['company']}: {name.lower()}" + (f" ({outcome})" if stage == "closed" else "") + "."}


def cmd_list(a):
    rows = [e for e in ledger() if not a.state or e["state"] == a.state]
    return {"postings": [{k: e.get(k) for k in ("id", "state", "fit", "title", "company", "location", "source", "why")} for e in sorted(rows, key=lambda e: -e.get("found", 0))[:a.limit]], "total": len(rows)}


def counts():
    c = {s: 0 for s in STATES}
    for e in ledger():
        c[e["state"]] = c.get(e["state"], 0) + 1
    return c


def cmd_status(a):
    c = counts()
    missing = [k for k, v in rj(ANSWERS, {}).items() if not k.startswith("_") and not str(v).strip()]
    say = (f"{c['applied']} applied, {c['ready']} ready with CV and letter, {c['fit']} judged a fit and waiting for their documents, {c['new']} not judged yet, "
           f"{c['needs_him']} need you, {c['skipped']} passed over.")
    r = rule_now()
    return {"counts": c, "answers_missing": missing, "say": say, "rule": r or "none: each application needs your yes"}


def answers_now():
    """their answers, with every standard key this version knows (one added since their file was made is there, empty; it is written only once they answer it)"""
    d = rj(ANSWERS, {})
    return {**{k: "" for k in rj(os.path.join(DIR, "profile.example", "answers.json"), {}) if not k.startswith("_")}, **d}


def cmd_answers(a):
    d = answers_now()
    if a.what == "set-question" and getattr(a, "posting", ""):          # an answer written for ONE posting's form (why this company, ...): theirs, kept on that posting
        rows, e = find(a.posting)
        q, v = " ".join(str(a.key or "").split())[:300], " ".join(a.value).strip()
        e.setdefault("form_answers", {})[q] = v[:4000]
        (e.get("form_drafts") or {}).pop(q, None)
        save_ledger(rows)
        return {"id": e["id"], "form_answers": e["form_answers"]}
    if a.what == "set-question":
        own = rj(ANSWERS, {})
        own.setdefault("_questions", {})[" ".join(str(a.key or "").split())[:300]] = " ".join(a.value).strip()
        wj(ANSWERS, own)
        d = {**d, **own}
    elif a.what == "set":
        if (a.key not in d and not re.fullmatch(r"[a-z]+_level", a.key)) or a.key.startswith("_"):      # german_level, english_level...: only for those a form will ask
            raise Refused(f"no such answer: {a.key} (they are: {', '.join(k for k in d if k != '_')})")
        d[a.key] = " ".join(a.value).strip()
        wj(ANSWERS, {**rj(ANSWERS, {}), a.key: d[a.key]})
    return {"answers": {k: v for k, v in d.items() if not k.startswith("_")}, "missing": [k for k, v in d.items() if not k.startswith("_") and not str(v).strip()],
            "form_questions": d.get("_questions") or {}}


PAGE = "job-shortlist.html"
PAGE_ROWS = 12      # rows per topic, so each fits one screen


def cmd_page(a):
    """the shortlist on his screen: an overview with one topic per region of the profile, each a table of its open fits"""
    E = lambda s: html.escape(str(s if s is not None else ""), quote=True)
    c = counts()
    fits = open_fits()
    REGIONS = [r[:3] for r in regions()]
    top = {k: (max(fits[k], key=lambda e: e.get('fit') or 0) if fits[k] else None) for k, _, _ in REGIONS}

    def clip(t, n=90):
        return t if len(t) <= n else t[:n].rsplit(' ', 1)[0].rstrip(',;:') + '…'

    def short(n):
        return re.split(r"\s*(?:&|,|\(| - | AG\b| SA\b| Ltd\b| Inc\b)", str(n))[0].strip() or str(n)

    def lead(k, name):
        n, e = len(fits[k]), top[k]
        return f"{n} in {name}" + (f", best {short(e['company'])} at {e.get('fit')}" if e else "")
    say = (f"{sum(len(v) for v in fits.values())} roles fit and wait for your yes: " + "; ".join(lead(k, name) for k, name, _ in REGIONS) + ". "
           + (f"{c['applied']} applied so far. " if c["applied"] else "Nothing applied yet. ") + "Tap a row and I write its CV and letter.")
    h = [f"<h1>Job shortlist</h1><p class='muted'>{dt.datetime.now():%a %d %b, %H:%M} · fits not applied yet, best first · tap a row for its CV and letter</p>",
         f"<section data-overview data-say='{E(say)}'><div class='stats'>"]
    for k, name, note in REGIONS:
        e = top[k]
        h.append(f"<div class='stat' data-open='{k}' data-label='{E(name)}' data-value='{len(fits[k])}' data-note='{E(('best: ' + e['company'] + ', ' + str(e.get('fit'))) if e else note)}'></div>")
    h.append("</div></section>")
    for k, name, note in REGIONS:
        part = fits[k][:PAGE_ROWS]
        e = top[k]
        more = len(fits[k]) - len(part)
        dsay = (f"{len(fits[k])} fits in {name}. Best is {e['title']} at {short(e['company'])}, fit {e.get('fit')}." if e else f"No open fits in {name} right now.")
        h.append(f"<section data-detail='{k}' data-title='{E(name)}' data-say='{E(dsay)}'><p class='muted'>{E(note)}"
                 + (f" · top {len(part)} of {len(fits[k])}" if more > 0 else "") + "</p>")
        if part:
            h.append("<table><tr><th class='num'>Fit</th><th>Company</th><th>Role</th><th>Apply via</th><th>Why</th></tr>")
            for x in part:
                ask = f"Write the CV and letter for {x['company']}, {x['title']}"
                h.append(f"<tr data-ask='{E(ask)}'><td class='num'>{E(x.get('fit'))}</td><td>{E(x['company'])}</td><td>{E(x['title'])}</td><td class='muted'>{E(x['_how'][1])}</td>"
                         f"<td class='muted'>{E(x.get('location') or '')}{' · ' if x.get('why') else ''}{E(clip(x.get('why') or ''))}</td></tr>")
            h.append("</table>")
        else:
            h.append("<div class='callout'>Nothing here yet.</div>")
        h.append("</section>")
    for v in fits.values():
        for x in v:
            x.pop("_how", None)
    body = "".join(h)
    if HOST is not None and hasattr(HOST, "page"):
        HOST.page(PAGE, body)
    else:
        os.makedirs(HOME, exist_ok=True)
        with open(data(PAGE), "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset='utf-8'><title>Job shortlist</title><style>body{font:15px system-ui;margin:2em;max-width:1100px}table{border-collapse:collapse;width:100%}"
                    "td,th{padding:6px 10px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}.muted{color:#666}.num{text-align:right}</style>" + body)
    return {"page": PAGE, "counts": c, "say": say, **{k: {"fits": len(fits[k]), "top": (f"{top[k]['company']}, {top[k]['title']} ({top[k].get('fit')})" if top[k] else None)} for k, _, _ in REGIONS}}


def main():
    for stream in (sys.stdout, sys.stderr):                  # names and letters have accents; a Windows console does not by itself
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="jobs.py")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("facts"); sub.add_parser("criteria"); sub.add_parser("next"); sub.add_parser("status"); sub.add_parser("page")
    p = sub.add_parser("answers"); p.add_argument("what", nargs="?", default="show"); p.add_argument("key", nargs="?"); p.add_argument("value", nargs="*")
    p.add_argument("--for", dest="posting", default="", help="set-question: an answer for this one posting's form only")
    p = sub.add_parser("add")
    for k in ("--url", "--title", "--company", "--location", "--source", "--text-file"):
        p.add_argument(k, default="")
    p = sub.add_parser("judge"); p.add_argument("id"); p.add_argument("--fit", type=int, default=None); p.add_argument("--scores", default=""); p.add_argument("--out", default=""); p.add_argument("--why", required=True)
    p = sub.add_parser("rejudge"); p.add_argument("--above", type=int, default=55, help="also the ones passed over by a judgement at this fit or more")
    sub.add_parser("setup"); sub.add_parser("style")
    p = sub.add_parser("board"); p.add_argument("what", choices=["list", "add", "read", "sift", "take", "learn", "remove"]); p.add_argument("name", nargs="?", default="")
    p.add_argument("--url", default=""); p.add_argument("--file", default="")
    p = sub.add_parser("tailor"); p.add_argument("id"); p.add_argument("--cv", required=True); p.add_argument("--letter", required=True)
    p = sub.add_parser("search"); p.add_argument("--query", default=""); p.add_argument("--region", default="", help="rest = the whole of Switzerland in one pass (jobs.ch); the finance board is always the whole country")
    p.add_argument("--source", default="", help="jobs.ch or efc (eFinancialCareers) alone; default both"); p.add_argument("--days", type=int, default=0)
    p = sub.add_parser("show"); p.add_argument("id")
    p = sub.add_parser("allow"); p.add_argument("what", choices=["rule", "status", "stop", "accounts", "answers"]); p.add_argument("--off", action="store_true"); p.add_argument("--a-day", type=int, default=3); p.add_argument("--until", default=""); p.add_argument("--confirm", default="")
    p = sub.add_parser("apply"); p.add_argument("id", nargs="?", default=""); p.add_argument("--ask", action="store_true"); p.add_argument("--confirm", default="")
    p = sub.add_parser("applied"); p.add_argument("id"); p.add_argument("--proof", required=True)
    p = sub.add_parser("needs-him"); p.add_argument("id"); p.add_argument("--why", required=True); p.add_argument("--at", default="")
    p = sub.add_parser("decline"); p.add_argument("id"); p.add_argument("--why", default="")
    p = sub.add_parser("failed"); p.add_argument("id"); p.add_argument("--why", required=True)
    p = sub.add_parser("question"); p.add_argument("id"); p.add_argument("text")
    p = sub.add_parser("learn"); p.add_argument("site"); p.add_argument("--file", required=True)
    p = sub.add_parser("site"); p.add_argument("site")
    p = sub.add_parser("account"); p.add_argument("site"); p.add_argument("--company", default=""); p.add_argument("--login", required=True); p.add_argument("--password-kept", default="")
    p.add_argument("--made-by", default="the agent filled the form, he set the password"); p.add_argument("--verified", action="store_true"); p.add_argument("--sign-in", default="")
    sub.add_parser("book")
    p = sub.add_parser("stage"); p.add_argument("id"); p.add_argument("--stage", default="", help="applied, replied, interview, offer, closed"); p.add_argument("--event", default="", help='something that happened without a new stage, e.g. "followed up"')
    p.add_argument("--note", default=""); p.add_argument("--when", default="", help="the day of an interview"); p.add_argument("--outcome", default="", help="for closed: rejected, withdrawn, no answer, accepted")
    p = sub.add_parser("list"); p.add_argument("--state", default=""); p.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    try:
        if a.cmd == "facts":
            res = {k: v for k, v in facts().items() if k != "_"}
        elif a.cmd == "criteria":
            res = {k: v for k, v in criteria().items() if k != "_"}
        elif a.cmd == "add" and not (a.title and a.company):
            raise Refused("a posting needs at least --title and --company")
        elif a.cmd in ("search", "add", "next", "judge", "tailor", "show", "list", "status", "answers", "page",
                       "allow", "apply", "applied", "needs-him", "decline", "failed", "question", "learn", "site", "account", "book", "rejudge", "setup", "style", "board", "stage"):
            res = globals()["cmd_" + a.cmd.replace("-", "_")](a)
        else:
            res = {"commands": __doc__.split("\n\n")[1]}
        print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    except Exception as e:
        if type(e).__name__ not in ("Refused", "AppError"):
            raise
        print(json.dumps({"ok": False, "error": str(e), **({"hint": e.hint} if getattr(e, "hint", "") else {})}, ensure_ascii=False))
        sys.exit(1)


