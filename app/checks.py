"""Nothing invented: a CV or a letter compared, word by word, with the person's own facts. tests/claims.py measures how well."""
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


# What a claim is made of besides names, in the three languages this was measured in (tests/claims.py): numbers written as
# words, and words that say more of someone than their facts may (in charge, senior, certified, a degree, fluent).
VALUES = [*range(2, 21), 30, 40, 50, 100]
NUMBERS = {"en": "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty hundred",
           "fr": "deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize - - - vingt trente quarante cinquante cent",
           "de": "zwei drei vier funf sechs sieben acht neun zehn elf zwolf dreizehn vierzehn funfzehn sechzehn siebzehn achtzehn neunzehn zwanzig dreissig vierzig funfzig hundert"}
NUMBERS = {k: dict(zip(v.split(), VALUES)) for k, v in NUMBERS.items()}
NO_NUMBER = r"(?<= )sept(?= (?:\S+ ){0,2}(?:19|20)\d\d )|(?:(?<= per )|(?<= pour ))cent(?= )"      # sept. 2019, 18 per cent, 18 pour cent: neither seven nor a hundred
YEARS = r"(?:years?|months?|ans?|annees?|mois|jahre?n?|monate?n?)"
MASTER = r"master's|(?<! i )(?<! to )(?<! scrum )masters?(?! (?:data|plan|file|schedule) )|msc|mba"
# "": counts in their facts in any language; "title": counts there only in the title of a role or of a degree.
MORE = {"in charge": {"en": r"led(?! to)|leads?(?! to)|leading(?! to)|manag(?:e|es|ed|ing)|head(?:ed|ing)|direct(?:ed|ing)|supervis(?:e|es|ed|ing)|own(?:ed|ing)|oversaw|oversee\w*|spearhead\w*|in charge|responsible for",
                      "fr": r"dirig\w+|direction|encadr\w+|pilot(?:e|ee|es|er|age|ant)|manag(?:e|ee|er|ement)|supervis\w+|responsable|gere[er]?s?",
                      "de": r"(?:projekt|team|stations|abteilungs|bereichs|gruppen)?leit(?:e|et|ete|eten|en|ung|er|erin)|geleitet|fuhr(?:e|te|en|ten)|gefuhrt|fuhrungskraft|verantwort\w+",
                      "title": r"\w*managers?|head|chef\w*|direct(?:or|eur|rice)|\w*leit(?:ung|er|erin)"},
        "senior": {"en": r"senior|principal|chief|director|experts?|head of", "fr": r"seniors?|direct(?:eur|rice)|cheff?e?s?|expert\w*", "de": r"senior|leitende\w*|chef\w*|expert\w*"},
        "certified": {"en": r"certif\w+|chartered|licen[cs]ed|accredited", "fr": r"certif\w+|agree\w*|accredite\w*", "de": r"zertifi\w+|zertifikat\w*|weiterbildung\w*|zugelassen\w*"},
        "degree": {"en": r"degrees?", "fr": r"diplom\w+|titulaire", "de": r"studium|studiert\w*|diplom\w*", "": r"bts|universi\w+|hochschul\w*|ecole", "title": "but"},
        "bachelor": {"en": r"bachelor\S*|bsc", "fr": r"(?<! driving )licence|bachelor|bsc", "de": r"bachelor\w*|bsc", "title": "ba"},
        "master": {"en": MASTER, "fr": MASTER, "de": MASTER + r"|master(?:studium|abschluss|arbeit)", "title": "ma"},
        "doctorate": {"en": r"phd|ph d|doctorate|doctoral", "fr": r"doctorat|doctorante?|phd", "de": r"promoviert\w*|promotion(?= (?:in [a-z]|an |am |zu[mr] |uber |habe |abgeschlossen))|doktor\w*|phd"},
        "fluent": {"en": r"fluent\w*|native|bilingual", "fr": r"courant|couramment|bilingue|langue maternelle", "de": r"fliessend|verhandlungssicher\w*|muttersprach\w*|zweisprachig", "": r"c1|c2"}}
DEGREES = ["degree", "bachelor", "master", "doctorate"]         # who has one of these may claim those before it
# somebody else who was in charge ("for the operations manager", "pour la direction", "für den Leiter")
SOMEBODY = r"(?<= )(?:managing directors?|\w*managers?|(?:the|our|le|la|l|du|au|de|notre|der|die|den|dem|zur|zum) (?:direct(?:ion|or|eur|rice)|responsables?|\w*leit(?:ung|er|erin)|head))(?= )"
TONGUES = [set(x.split()) for x in ("english anglais englisch ingles inglese", "german allemand deutsch aleman tedesco alemao", "french francais franzosisch frances francese",
                                    "italian italien italienisch italiano", "spanish espagnol spanisch espanol spagnolo espanhol", "portuguese portugais portugiesisch portugues portoghese")]


def supported(tok, corpus, lang=""):
    t = re.sub(r"[^a-z0-9+#%]+", " ", fold(tok)).strip()
    if not t or t in COMMON_CAPS or fold(tok).replace("’", "'") in COMMON_CAPS:
        return True
    forms = {t, t.rstrip("s"), t + "s", re.sub(r"(?:'s|’s)$", "", t)}
    return any(f and f" {f} " in corpus for f in forms) or any(str(n) == t and f" {w} " in re.sub(NO_NUMBER, "-", corpus) for w, n in NUMBERS.get(lang, {}).items())


def unsupported(text, corpus, lang=""):
    seen, bad = set(), []
    for tok in special_tokens(text, lang == "de"):
        if fold(tok) not in seen and not supported(tok, corpus, lang):
            bad.append(tok)
        seen.add(fold(tok))
    return bad


def borne_out(word, claim, corpus):
    """do these facts say it of the person: a word of the same group (of degrees: the same or a higher one), or the claimed word itself"""
    if claim in ("in charge", "senior") and f" {word} " in corpus:
        return True
    groups = [MORE[k] for k in (DEGREES[DEGREES.index(claim):] if claim in DEGREES else [claim])]
    anywhere = [p for g in groups for k, p in g.items() if k != "title"]
    titles, ends = [g["title"] for g in groups if "title" in g], "period|bullets|title|employer|education"      # the keys that may follow a title in the facts
    if claim in ("in charge", "senior"):
        ends += "|to|for|of|de|du|des|der"                     # "assistant to the manager" is not one
    if claim == "senior":
        anywhere, titles = [], anywhere
    theirs = re.sub(SOMEBODY, "-", corpus)
    return bool(anywhere and re.search(rf"(?<= )(?:{'|'.join(anywhere)})(?= )", theirs)
                or titles and re.search(rf" title (?:(?!(?:{ends}) )\S+ )*?(?:{'|'.join(titles)}) ", corpus))


def said_more(text, corpus, lang):
    """the numbers written as words, the languages and the words of rank or qualification in a text that the corpus does not bear out"""
    t, bad = " " + re.sub(r"[^a-z0-9'+#%]+", " ", fold(text).replace("’", "'")) + " ", []
    for m in re.finditer(r"(?<= )(\S+)(?= (\S+) )", re.sub(NO_NUMBER, "-", t)):
        n = NUMBERS.get(lang, {}).get(m[1])
        if n and (n > 2 or re.fullmatch(YEARS, m[2])) and not re.match(r"reasons?|things?|raisons?|choses?|grunde?|dinge?", m[2]) and not supported(str(n), corpus, lang):
            bad.append(m[1])
    for claim, group in MORE.items():
        m = re.search(rf"(?<= )(?:{group[lang]})(?= )", t) if lang in group else None
        if m and not borne_out(m[0], claim, corpus):
            bad.append(m[0])
    for tongue in TONGUES:
        for w in tongue:
            if f" {w} " in t:
                level = rf"(?:\S+ ){{0,2}}(?:{'|'.join(MORE['fluent'].values())}) " if re.search(rf" (?:{MORE['fluent'].get(lang, '$^')}) ", t) else ""
                if not re.search(rf" (?:{'|'.join(tongue)}) {level}", corpus):
                    bad.append(w)
    return bad


# A sentence of a letter, clause by clause: is this one about what the person is, has or did (then every word of it must be
# theirs), or about the company, the posting, a wish, something they lack (then it may use the posting's words)?
CLAUSE = {"en": r"[,;:()–—]|\b(?:which|because|where|while|but|so that|that|and (?=(?:i|you|your|the|would)\b))",
          "fr": r"[,;:()–—]|\b(?:parce que|car|mais|ou|dont|et (?=(?:je|vous|votre|vos|c'est|j')\b))|\bqu(?:e\b|')",
          "de": r"[,;:()–—]|\b(?:weil|dass|aber|wo|und (?=(?:ich|sie|ihr\w*|würde|möchte)\b))"}
THEIRS_TO_SAY = {"en": r"\b(?:you|your|yours|the (?:role|position|posting|job|company|vacancy))\b", "fr": r"\b(?:vous|votre|vos|le poste|l'annonce|l'offre|l'entreprise)\b",
                 "de": r"\b(?:sie|ihr\w*|die stelle|der stelle|die ausschreibung|das unternehmen|ein haus)\b"}
NO_CLAIM = {"en": r"\b(?:would|could|will|want|wish|hope|like to|eager|learn(?:ing)?|look(?:ing)? for\w*|attract\w*|excite\w*|interest\w*|curious|apply\w*|writ(?:e|ing) to|read|seen|saw|noticed|heard|if|not|never|no|yet)\b|\w'd\b|\wn't\b",
          "fr": r"\b(?:voudrais|serais|aimerais|pourrais|souhait\w+|veux|envie|apprendr\w*|apprendre|attir\w+|interess\w+|curieu\w+|postul\w+|candidat\w*|lu|vu|remarque|si|pas|jamais|aucune?)\b",
          "de": r"\b(?:mochte|wurde|konnte|will|werde|wunsch\w*|lernen|lerne|reizt|interess\w+|bewerb\w*|freue|gelesen|gesehen|gehort|wenn|nicht|nie|keine?\w?)\b"}
OF_THEM = {"en": r"\b(?:i|i'm|i've|my|me|myself)\b|^\s*(?:with|as an?|after)\b", "fr": r"\b(?:je|mon|ma|mes|moi)\b|\b[jm]'\w+|^\s*(?:fort|forte|avec|en tant que|titulaire|apres)\b",
           "de": r"\b(?:ich|mein\w*|mich|mir)\b|^\s*(?:mit|als|nach)\b"}


def of_them(text, lang, else_so=False):
    """the clauses of a text that say what the person is, has or did (else_so: also those that do not say of whom)"""
    for sent in re.split(r"(?<=[.!?])\s+|\n+", str(text or "")):
        parts = [p for p in re.split(CLAUSE[lang], sent, flags=re.I) if p.strip()]
        kinds = []
        for p in parts:
            t = fold(p).replace("’", "'")
            mine, theirs = re.search(OF_THEM[lang], t), re.search(THEIRS_TO_SAY[lang], t)
            years = re.search(rf"\b(?:with|mit|avec|fort|forte|nach|after|apres)\b(?: \S+){{1,3}} {YEARS}\b", t)
            kinds.append(True if years and not theirs else False if re.search(NO_CLAIM[lang], t) or theirs and not (mine and mine.start() < theirs.start()) else True if mine else None)
        for i, (p, k) in enumerate(zip(parts, kinds)):
            if k is None:                              # it does not say of whom: as those before it, else as the one after
                before = [x for x in kinds[:i] if x is not None]
                k = else_so or (all(before) if before else next((x for x in kinds[i:] if x is not None), False))
            if k:
                yield ("" if i == 0 else "x ") + p.strip()


def claimed(text, own, posting, lang):
    """what a letter or an answer says the person is, has or did that only the posting says, or nobody"""
    if lang not in CLAUSE:
        return []
    named = own + corpus_of(posting.get("title"), posting.get("company"), posting.get("location"))
    names = set(special_tokens(text, lang == "de")) - set(TELL.get(lang, "").title().split())      # asked of the whole text: a clause does not show which word began a sentence
    bad = [w for p in of_them(unnamed(text, posting), lang) for w in [x for x in unsupported(p, named, lang) if x in names] + said_more(p, own, lang)]
    return list(dict.fromkeys(bad))


def unnamed(text, posting):
    """a text without the title and the company applied to: "a senior engineer" is a claim, "the Senior Engineer role" is not"""
    for name in (posting.get("title"), posting.get("company")):
        if name:
            text = re.sub(re.escape(name), " ", text, flags=re.I)
    return text


def nearest(bullet, source):
    """the bullet of theirs this one rewords, and any other it has taken in almost whole"""
    w = words(bullet)
    near = max(source, key=lambda s: len(words(s) & w), default="")
    return [near] + [s for s in source if s != near and len(words(s) & w) >= 0.6 * max(1, len(words(s)))]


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


def shared_out(given, f, lang=""):
    """each role's points in a tailored CV, in the order of the facts. The CV names a role by its title: where they had that title more than once, a point
    belongs to the role that says it, or has its numbers and names and comes nearest; a role that gets none (None) keeps its own"""
    roles = [r for x in f.get("experience", []) for r in x["roles"]]
    out = [None] * len(roles)

    def near(b, r):
        return -len(unsupported(b, corpus_of(r["bullets"]), lang)), max((len(words(b) & words(s)) for s in r["bullets"]), default=0)
    for title, points in given.items():
        same = [i for i, r in enumerate(roles) if r["title"] == title]
        if len(same) == 1:
            out[same[0]] = points
            continue
        for b in (points or []) if same else []:
            for i in [i for i in same if b in roles[i]["bullets"]] or [max(same, key=lambda i: near(b, roles[i]))]:
                out[i] = [*(out[i] or []), b]
    return out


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
        bad = unsupported(h, all_corpus, out["language"])
        if out["language"] in CLAUSE:
            bad += [w for p in of_them(unnamed(h, e or {}), out["language"], True) for w in said_more(p, corpus_of(f), out["language"])]
        if bad or len(h) > 650:
            problems.append(f"headline: {'not in his facts: ' + ', '.join(bad) if bad else 'longer than 650 characters'}")
        # the hospital applied to may be called one like theirs, and the job they seek may be the one they have; a name of theirs in full is theirs, unless it is part of the one applied to
        hf, full, aimed, aim = fold(unnamed(h, e or {})), fold(h), fold(f"{company} {target}"), {w[:5] for w in title_words(target)}
        heads = {(x.get("employer") or "").split(" ")[0] for x in f.get("experience", [])}
        first = {fold(w) for w in h.split() if de or w[0].isupper() or w in heads} - set(aimed.split())          # "Clinique ..." with a capital may be theirs, "une clinique" is any
        named = [n for x in f.get("experience", []) for n in [x.get("employer") or ""] + [r["title"] for r in x["roles"] if not ({w[:5] for w in title_words(r["title"])} or {""}) <= aim]
                 if n and (any(p in hf or p in full and p not in aimed for p in (fold(n), fold(n.split(" - ")[-1])))
                           or (n == x.get("employer") and len(fold(n).split()[0]) >= 5 and fold(n).split()[0] in first))]
        if named:
            problems.append(f"headline: names his job title or employer ({', '.join(named)}); say what he seeks and brings to THIS role instead")
        out["headline"] = h
    given = cv.get("roles") or {}
    known = {r["title"] for x in f.get("experience", []) for r in x["roles"]}
    for t in given:
        if t not in known:
            problems.append(f"role {t!r}: not one of his roles (titles are copied exactly: {sorted(known)})")
    out["experience"], shares = [], iter(shared_out(given, f, out["language"]))
    for x in f.get("experience", []):
        roles = []
        for r in x["roles"]:
            bullets = next(shares)
            if bullets is None:
                bullets = r["bullets"]
            if not bullets and r["bullets"]:
                problems.append(f"role {r['title']!r}: no bullets left (a role is never emptied)")
            for b in bullets:
                if b in r["bullets"]:
                    continue
                near = nearest(b, r["bullets"])
                corpus = corpus_of(near, x["employer"], {"title": r["title"]})
                bad = unsupported(b, corpus, out["language"]) + said_more(b, corpus, out["language"])
                w = words(b)
                share = len(w & words(" ".join(near))) / len(w) if w else 1
                if bad:
                    problems.append(f"role {r['title']!r}: \"{b[:70]}...\" says what their own bullet does not: {', '.join(bad)} (theirs: \"{near[0]}\")")
                elif share < 0.5:
                    problems.append(f"role {r['title']!r}: \"{b[:70]}...\" is too far from anything he did in this role (reword his own bullets; do not write new ones)")
            roles.append({"title": r["title"], "period": r["period"], "bullets": [str(b).strip() for b in bullets]})
        out["experience"].append({"employer": x["employer"], "place": x["place"], "period": x["period"], "roles": roles})
    edu_given = cv.get("education") or {}
    out["education"] = []
    for e in f.get("education", []):
        bullets = edu_given.get(e["title"], e["bullets"])
        for b in bullets:
            bad = unsupported(b, corpus_of(e), out["language"])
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


def fewer(cv, f):
    """the roles this CV gives fewer points than their facts have"""
    return [f"{r['title']}: {len(r['bullets']) - len(s['bullets'])} of {len(r['bullets'])} points" for x, y in zip(f.get("experience") or [], cv["experience"])
            for r, s in zip(x["roles"], y["roles"]) if len(s["bullets"]) < len(r["bullets"])]


def left_out(cv, f, layout):
    """what their facts hold and this CV (checked: what check_cv gives) does not print, for whoever reads it before it goes"""
    shown, out = [s for s in layout.get("sections") or [] if s in SECTIONS] or SECTIONS, []
    if "experience" in shown:
        out += fewer(cv, f)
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


NOT_THEIRS = "says of the person what their facts do not say (the posting asking for it does not make it theirs): "


def check_letter(letter, f, posting):
    problems = []
    own = corpus_of(f, rj(PROJECTS, {}), rj(ANSWERS, {}).get("sign_off_name"))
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
    bad = unsupported("\n".join([str(letter.get("subject") or ""), body]), own + corpus_of(*(posting.get(k) for k in ("title", "company", "location", "text"))), "de" if de else lang)
    if bad:
        problems.append("letter: says what is neither in his facts nor in the posting: " + ", ".join(bad))
    bad = [w for w in claimed(body, own, posting, lang) if w not in bad]
    if bad:
        problems.append("letter: " + NOT_THEIRS + ", ".join(bad))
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
