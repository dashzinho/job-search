"""Nothing invented: a CV or a letter compared, word by word, with the person's own facts."""
import datetime as dt, re

from .base import (ANSWERS, PROJECTS, fold, rj)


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


CONTACT = ("name", "location", "phone", "email", "linkedin", "github")
SECTIONS = ("experience", "education", "skills", "interests")


def check_cv(cv, f, e=None):
    """(the full CV data to draw, problems). The tailored CV names roles by their exact titles and gives its own
    bullets; everything else comes from the facts. With the job entry e, a headline is required."""
    problems = []
    target = str((e or {}).get("title") or "")
    company = str((e or {}).get("company") or "")  # the target company may and should be named; only his own employers are refused
    all_corpus = corpus_of(f) + " " + " ".join(title_words(target)) + " " + corpus_of(company) + " "
    de = german(" ".join([str(cv.get("headline") or "")] + [str(b) for x in f.get("experience", []) for r in x["roles"] for b in r["bullets"]]))
    out = {k: f.get(k) for k in CONTACT}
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
    want, out["sections"] = cv.get("sections") or {}, []          # a section of their own (certifications, publications, ...): its lines as they are in the facts, or some of them
    for s in f.get("sections") or []:
        lines = want.get(s["title"], s["items"])
        extra = [x for x in lines if x not in s["items"]]
        if extra:
            problems.append(f"section {s['title']}: not in the facts: {', '.join(map(str, extra))}")
        if lines:
            out["sections"].append({"title": s["title"], "items": list(lines)})
    for t in want:
        if t not in {s["title"] for s in f.get("sections") or []}:
            problems.append(f"section {t!r}: not one of the facts' own")
    return out, problems


def left_out(cv, f, layout):
    """what their facts hold and this CV (checked: what check_cv gives) does not print, for whoever reads it before it goes"""
    shown, out = [s for s in layout.get("sections") or [] if s in SECTIONS] or SECTIONS, []
    if "experience" in shown:
        for x, y in zip(f.get("experience") or [], cv["experience"]):
            for r, s in zip(x["roles"], y["roles"]):
                if len(s["bullets"]) < len(r["bullets"]):
                    out.append(f"{r['title']}: {len(r['bullets']) - len(s['bullets'])} of {len(r['bullets'])} points")
    out += [f"{s}: the whole section, your layout leaves it out" for s in SECTIONS if s not in shown and f.get(s)]
    groups = [(k, v, cv["skills"].get(k, [])) for k, v in (f.get("skills") or {}).items()] if "skills" in shown else []
    if "interests" in shown:
        groups.append(("interests", f.get("interests") or {}, cv["interests"]))
    printed = {s["title"]: s["items"] for s in cv["sections"]}
    groups += [(s["title"], s["items"], printed.get(s["title"], [])) for s in f.get("sections") or []]
    for name, has, prints in groups:
        gone = [str(x) for x in has if x not in prints]
        if gone:
            out.append(f"{name}: {', '.join(gone)}")
    return out + [f"{k}: a CV has no place for it; put it under \"sections\" in your facts" for k, v in f.items()
                  if v and k not in (*CONTACT, *SECTIONS, "sections", "_", "updated", "source")]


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
    out = {k: f.get(k) for k in CONTACT}
    out["language"] = lang
    out.update({"to": [str(x) for x in letter.get("to") or [posting.get("company") or ""] if str(x).strip()], "date": f"{(f.get('location') or '').split(',')[0]}, {date}".strip(", "),
                "subject": str(letter.get("subject") or "").strip(), "greeting": str(letter.get("greeting") or "").strip(), "paragraphs": paras, "closing": str(letter.get("closing") or "").strip()})
    return out, problems
