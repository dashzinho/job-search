"""An application form filled by itself: which field gets what. No browser in here, only the decisions.

The browser side (formfill.py) reads a form as a list of fields and asks `decide` about each one. A field is

    {n, kind: text|area|select|radio|checks|check|file, label, name, type, required, seen, options: [text], value, combo}

and the answer is one of

    {do: "fill", value}      type this
    {do: "pick", index}      choose option `index`
    {do: "type_pick", value} a search box: type this, take the suggestion that matches
    {do: "check"}            tick it
    {do: "upload", file}     "cv", "letter", or "papers" (with `paths`: their own diplomas, certificates of employment)
    {do: "leave", why}       not touched
    {do: "ask", question}    required, and nothing the person gave answers it: the application stops here
    {do: "trap"}             a field no person can see. Never touched: a form catches programs with these.

Nothing is ever guessed. What is typed comes from the person's facts, their answers.json, or an answer they gave to
this very question before (`_questions`)."""
import datetime as dt, os, re, unicodedata


def fold(s):
    s = unicodedata.normalize("NFKD", re.sub("[\u2018\u2019\u02bc`]", "'", str(s or ""))).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9+@.]+", " ", s).split())


def question(label):
    """a label as the person would read it: no asterisk, no "(required)", no "0/4000" counter, one line"""
    t = re.sub(r"\s*\b0\s*/\s*\d{2,5}\b.*$", "", str(label or ""), flags=re.S) or str(label or "")
    t = re.sub(r"(?i)\(?\b(required|optional|pflichtfeld|obligatoire)\b\)?", " ", t)
    t = re.sub(r"[*\u2731\u2217\u204e\uff0a]", " ", t)
    return " ".join(t.split())[:300]


# who they are: (key in `him`, what the label says). Only short labels count: "e-mail" inside a long question is not the e-mail field.
WHO = [
    ("first_name", r"\b(first name|given name|vorname|prenom|forename|preferred name)\b|^first$"),
    ("last_name", r"\b(last name|surname|family name|nachname|nom de famille)\b|^nom$|^last$"),
    ("full_name", r"^(your |full |legal )?name$|\bfull name\b|\blegal name\b|vor und nachname|nom complet|^name surname$"),
    ("email", r"\be ?mail\b|\bcourriel\b"),
    ("phone", r"\b(phone|mobile|telefon|telephone|handy|cell)\b"),
    ("linkedin", r"linkedin"),
    ("github", r"github"),
    ("street", r"\b(street|address line|strasse|rue)\b|^(address|adresse|anschrift)$"),
    ("postcode", r"\b(post ?code|postal code|zip|plz|code postal)\b"),
    ("city", r"\b(city|town|ville|wohnort|current location)\b|^(ort|location|standort)$|city of residence|where are you (currently )?(based|located)"),
    ("country", r"^(country|land|pays)( of residence)?$|country of residence|\bwohnsitzland\b|country (do |are )?you (currently )?(live|reside|based|located)|what country are you|current country"),
]
# what forms ask again and again: (key in answers.json, what the label says)
ASKED = [
    ("salary_expectation", r"salary expectation|expected salary|desired salary|compensation expectation|salary requirement|gehaltsvorstellung|lohnvorstellung|pretentions? salariales?|expected compensation"),
    ("current_salary", r"current salary|current compensation|aktuelles gehalt|salaire actuel"),
    ("notice_period", r"notice period|kundigungsfrist|preavis"),
    ("earliest_start", r"earliest (possible )?start|start date|available (to start|from)|when (can|could|would) you (be able to )?(start|join)|quand pouvez vous commencer|when could you start|eintrittsdatum|fruhest|verfugbar ab|date de debut|disponibilite"),
    ("nationality", r"nationalit|citizenship|staatsangehorigkeit"),
    ("date_of_birth", r"date of birth|birth ?date|geburtsdatum|date de naissance"),
    ("years_experience", r"years of (relevant |professional |work |total )?experience|berufserfahrung in jahren"),
    ("how_did_you_hear", r"how (did )?you (first )?(hear|heard|find|found|learn)|where did you (hear|find|see)|wie (haben|sind) sie .*(erfahren|aufmerksam)|comment avez vous (connu|entendu)"),
    ("needs_sponsorship", r"sponsorship|visa support|support with your work authori[sz]ation|require (a |an )?(work |employment )?visa"),
    ("authorised_to_work", r"(authori[sz]ed|eligible|entitled|permitted|allowed|legal right|right) to work|legally work|arbeitsberechtig"),
    ("german_level", r"german (language )?(proficiency|level|skills|knowledge)|deutschkenntnisse|niveau d allemand"),
    ("english_level", r"english (language )?(proficiency|level|skills|knowledge)|englischkenntnisse|niveau d anglais"),
    ("french_level", r"french (language )?(proficiency|level|skills|knowledge)|franzosischkenntnisse|niveau de francais"),
    ("work_permit", r"work permit|arbeitsbewilligung|arbeitserlaubnis|permis de travail|residence permit|aufenthaltsbewilligung|type of permit"),
    ("willing_to_relocate", r"relocat|umzug|demenag"),
]
PRIVATE = r"\b(gender|geschlecht|sex|race|racial|ethnic|ethnicity|veteran|disabilit|disabled|hispanic|latino|pronouns?|sexual orientation|transgender|religio|marital|behinderung)"
DECLINE = r"decline|prefer not|rather not|do not wish|don t wish|not wish to|not to (say|answer|disclose|specify|declare|self identify)|keine angabe|ne souhaite pas|no answer|choose not"
CONSENT = r"privacy|data protection|datenschutz|personal data|personenbezogene|processing of my|gdpr|dsgvo|protection des donnees|donnees personnelles|(politique|declaration) de confidentialite|(conservation|traitement) de mes donnees|candidate notice|applicant notice|terms (and|&) conditions|terms of use|nutzungsbedingungen"
NOT_CONSENT = (r"newsletter|marketing|talent (pool|community|network)|future (opportunit|vacanc|role|position|opening)|other (role|position|opening|opportunit)|job alert|keep (me|my)|"
               r"background check|sms|text message|whatsapp|retain my|stay in touch|updates about|similar (jobs|roles)|kunftige|weitere stellen|futurs? (postes?|emplois?)|futures? (offres?|opportunites?)|vivier")
AGREE = r"^(yes )?(i )?(have read (and |& )?)?(agree|accept|acknowledge|consent|confirm|understand)\b|^(ich )?(stimme zu|akzeptiere|bestatige|einverstanden|zustimmen)|^(j )?accepte\b|^d accord"
# their own papers, by the name of the file: (what the form's upload field says, what the file's name says). A permit or an ID is never sent by itself.
PAPERS = [(r"\bdiplom|degree certificate|university certificate|transcript|academic (record|certificate)|hochschul|studienabschluss|releves? de notes", r"diplom|degree|bachelor|master|transcript|hochschul|releve"),
          (r"certificats? de travail|arbeitszeugnis|work certificate|certificates? of (employment|work)|employment (certificate|reference)|reference letter|lettres? de recommandation", r"certificats? (de )?travail|arbeitszeugnis|zwischenzeugnis|work cert|employment|reference|recommandation")]
# where they found the posting, for a form that asks and offers only its own words: (the kind of place, the options that mean it)
FOUND = {"board": r"^(online )?job ?(board|portal|site|platform)s?\b|jobborse|stellenportal|stellenborse|jobportal|site d emploi|plateforme d emploi",
         "own": r"(career|company|corporate|employer|our|firm)s? (web ?)?(site|page)|karriere(seite|website)|unternehmenswebsite|site (web )?(de l entreprise|carriere)|^website$", "other": r"^(other|andere[rs]?|sonstiges?|autres?)$"}
CV_FILE = r"\b(resume|cv|lebenslauf|curriculum)\b"
LETTER_FILE = r"cover ?letter|motivation|anschreiben|lettre"
LETTER_TEXT = r"cover ?letter|motivation(al)? letter|motivationsschreiben|anschreiben|lettre de motivation|message to (the )?(hiring|recruit)"
MORE_TEXT = r"^additional information|additional information (you|that)|anything else|add a (note|message)|your message|nachricht|^message$|^comments?$|^notes?$"
PARSER = r"autofill|auto fill|parse|import (your )?(resume|cv|profile)|apply with|use my last"
PASS = r"password|passwort|mot de passe|verification code|security code|one time code|otp\b|\bssn\b|social security|ahv|passport (number|no)|id (card )?number|iban|bank account|credit card|card number"
NOT_AN_ANSWER = r"ask me|when a form needs it|^-+$|^n/?a$|^\?+$"
YES, NO = r"^(yes|ja|oui|si|y|true)\b", r"^(no|nein|non|n|false)\b"


def given(v):
    """what the person wrote, or '' when it is empty or says to ask them"""
    v = " ".join(str(v or "").split())
    return "" if not v or re.search(NOT_AN_ANSWER, fold(v)) else v


def choose(options, answer):
    """the index of the one option that says what the person answered, else None. Never a near guess between two."""
    a = fold(answer)
    if not a or not options:
        return None
    opts = [fold(o) for o in options]
    exact = [i for i, o in enumerate(opts) if o == a]
    if len(exact) == 1:
        return exact[0]
    for rx in (YES, NO):
        if re.search(rx, a):
            hit = [i for i, o in enumerate(opts) if re.search(rx, o)]
            return hit[0] if len(hit) == 1 else None
    hit = [i for i, o in enumerate(opts) if o and len(o) >= 3 and (re.search(r"(?<![a-z0-9])" + re.escape(o) + r"(?![a-z0-9])", a) or re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", o))]
    return hit[0] if len(hit) == 1 else None


def day(value, today=None):
    """what they wrote about a day, as YYYY-MM-DD: a date as it is; "3 months" or "immediately" counted from today, up to the first of a month. '' when it says no day"""
    t, today = fold(value), today or dt.date.today()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(value)) or re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", str(value))
    try:
        if m:
            g = [int(x) for x in m.groups()]
            return (dt.date(*g) if g[0] > 31 else dt.date(g[2], g[1], g[0])).isoformat()
        if re.search(r"^(immediately|now|asap|at once|right away|(ab )?sofort|per sofort|immediatement|de suite)\b", t):
            return today.isoformat()
        m = re.match(r"(?:in |within |after )?(\d{1,2}) (day|week|month|tag|woche|monat|jour|semaine|mois)", t)
        if m:
            n, unit = int(m.group(1)), m.group(2)
            if unit in ("month", "monat", "mois"):
                at = today.month - 1 + n + (today.day > 1)
                return dt.date(today.year + at // 12, at % 12 + 1, 1).isoformat()
            return (today + dt.timedelta(days=n * (7 if unit in ("week", "woche", "semaine") else 1))).isoformat()
    except ValueError:
        pass
    return ""


def found(options, source):
    """the option that says where the posting was found (`source`: a board's name, or "careers page"), else None"""
    s = fold(source)
    if not s:
        return None
    opts = [fold(o) for o in options]
    own = bool(re.search(r"career|company", s))
    named = [i for i, o in enumerate(opts) if not own and len(o) > 2 and re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", o)]
    for hit in (named, [i for i, o in enumerate(opts) if re.search(FOUND["own" if own else "board"], o)], [i for i, o in enumerate(opts) if re.search(FOUND["other"], o)]):
        if len(hit) == 1:
            return hit[0]
    return None


def papers(f, p, label, said):
    """their own papers for an upload field: the ones they named for it, else the ones whose names say what it asks for"""
    by = {fold(os.path.basename(x)): x for x in p.get("papers") or []}
    named = [by[k] for k in (fold(x) for x in re.split(r"[;\n]", said or "")) if k in by]
    hit = named or next(([x for n, x in by.items() if re.search(name, n)] for asks, name in PAPERS if re.search(asks, label)), [])
    return hit if len(hit) == 1 or (hit and f.get("multiple")) else []


def placeholder(option):
    return not fold(option) or bool(re.search(r"^(please )?(select|choose|bitte wahlen|auswahlen|selectionner|choisir)\b|^-+$", fold(option)))


def profile(packet):
    """what the browser side may type, flat: who they are, their answers, the answers they gave to a form's own questions"""
    him = dict(packet.get("him") or {})
    ans = {k: given(v) for k, v in (packet.get("answers") or {}).items()}
    name = " ".join(x for x in (him.get("first_name"), him.get("last_name")) if x)
    where = [p.strip() for p in str(him.get("city") or "").split(",") if p.strip()]
    who = {"first_name": him.get("first_name"), "last_name": him.get("last_name"), "full_name": ans.get("sign_off_name") or name, "email": him.get("email"), "phone": him.get("phone"),
           "linkedin": him.get("linkedin"), "github": him.get("github"), "street": ans.get("address_street"), "postcode": ans.get("address_postcode"),
           "city": ans.get("address_city") or (where[0] if where else ""), "country": packet.get("country") or (where[-1] if len(where) > 1 else "")}
    return {"who": {k: given(v) for k, v in who.items()}, "answers": ans,
            "said": {fold(question(q)): given(v) for q, v in (packet.get("form_answers") or {}).items() if given(v)},
            "letter_text": packet.get("letter_text") or "", "papers": packet.get("documents") or [], "found": packet.get("found") or ""}


def decide(f, p, ctx=None):
    """what to do with one field. `p` is profile(packet); `ctx` says what the form has besides (has_letter_file)."""
    ctx = ctx or {}
    kind, label = f.get("kind"), fold(question(f.get("label")))
    if kind == "text" and f.get("combo"):                          # a box that opens a list of its own is a choice, not a text
        kind = "select"
    hint = fold(" ".join(str(f.get(k) or "") for k in ("name", "id", "type", "autocomplete")))
    q = question(f.get("label")) or str(f.get("name") or "this field")
    req = bool(f.get("required"))
    stop = lambda: {"do": "ask", "question": q} if req else {"do": "leave", "why": "nothing of theirs answers it, and it is not required"}

    if not f.get("seen"):
        return {"do": "trap"}
    if re.search(PASS, label) or f.get("type") == "password":
        return {"do": "ask", "question": q, "theirs": True}        # never typed by a program, required or not

    if kind == "file":
        if re.search(PARSER, label):
            return {"do": "leave", "why": "a résumé reader that fills the form by itself: it mangles fields"}
        if re.search(LETTER_FILE, label + " " + hint):
            return {"do": "upload", "file": "letter"}
        if re.search(CV_FILE, label + " " + hint) or ctx.get("only_file"):
            return {"do": "upload", "file": "cv"}
        hit = papers(f, p, label, p["said"].get(label)) if req or p["said"].get(label) else []
        return {"do": "upload", "file": "papers", "paths": hit} if hit else stop()

    said = p["said"].get(label)                                    # they answered this very question before
    options = [str(o) for o in f.get("options") or []]

    if kind == "check":                                            # one box on its own
        about = fold(f.get("about"))                               # what stands over the box: "I have read the above" is about that
        if about and re.search(NOT_CONSENT, about) and not said:
            return {"do": "ask", "question": f"{question(f['about'])}: {q}"[:300]} if req else {"do": "leave", "why": "not needed to apply"}
        if re.search(NOT_CONSENT, label):
            return {"do": "ask", "question": q} if req and not re.search(CONSENT, label) else {"do": "leave", "why": "not needed to apply (marketing, talent pool, alerts)"}
        if re.search(CONSENT, label) or re.search(r"\b(i (agree|accept|consent|acknowledge|confirm|have read)|ich (stimme|akzeptiere|bestatige)|j accepte|je (confirme|consens))\b", label):
            return {"do": "check"} if req else {"do": "leave", "why": "a consent the form does not require"}
        if said:
            return {"do": "check"} if re.search(YES, fold(said)) else {"do": "leave", "why": "they said no to it"}
        return stop()

    if re.search(PRIVATE, label) and kind in ("select", "radio", "checks"):
        hit = [i for i, o in enumerate(options) if re.search(DECLINE, fold(o))]
        if hit:
            return {"do": "pick", "index": hit[0]}
        if f.get("combo") and not options:
            return {"do": "open"}
        return stop()
    if re.search(PRIVATE, label) and not said:
        return stop()

    who = next((k for k, rx in WHO if len(label) <= 60 and re.search(rx, label)), None)
    if not who and kind in ("text", "area"):
        who = {"email": "email", "tel": "phone"}.get(f.get("type")) or next((k for k, rx in (("email", r"\bemail\b"), ("first_name", r"first ?name|given ?name"), ("last_name", r"last ?name|family ?name"), ("phone", r"\b(phone|tel)\b")) if not label and re.search(rx, hint)), None)
    asked = next((k for k, rx in ASKED if re.search(rx, label)), None)
    value = said or (p["who"].get(who) if who else "") or (p["answers"].get(asked) if asked else "")

    if kind in ("select", "radio"):
        if f.get("combo") and not options and who == "phone":      # the country beside the number
            code = re.match(r"\+\d{1,3}", str(p["who"].get("phone") or "").replace(" ", " ").split(" ")[0])
            if code and re.search(re.escape(code.group(0)) + r"(?!\d)", str(f.get("value") or "")):
                return {"do": "leave", "why": "already their country"}
            return {"do": "type_pick", "value": code.group(0)} if code else stop()
        if f.get("combo") and not options:
            return {"do": "type_pick", "value": value} if value and who in ("city", "country", "street", "postcode") else {"do": "open"}
        real = [i for i, o in enumerate(options) if not placeholder(o)]
        yes = [i for i in real if re.search(AGREE, fold(options[i]))]
        if len(yes) == 1 and not said and (len(real) == 1 or re.search(CONSENT, label)):                      # a consent drawn as a list: "Privacy Statement: I agree"
            if re.search(NOT_CONSENT, label):
                return stop()
            return {"do": "pick", "index": yes[0]} if req else {"do": "leave", "why": "a consent the form does not require"}
        if who == "phone" or re.search(r"country code|phone country|landesvorwahl|indicatif", label):          # the country code beside a phone box
            code = re.match(r"\+\d{1,3}", str(p["who"].get("phone") or "").replace(" ", ""))
            hit = [i for i in real if code and re.search(re.escape(code.group(0)) + r"(?!\d)", options[i])] if code else []
            return {"do": "pick", "index": hit[0]} if len(hit) == 1 else stop()
        i = choose([options[i] for i in real], value) if value else None
        if i is not None:
            return {"do": "pick", "index": real[i]}
        if asked == "how_did_you_hear":
            i = found([options[i] for i in real], p.get("found"))
            if i is not None:
                return {"do": "pick", "index": real[i]}
        return stop()
    if kind == "checks":
        want = [fold(x) for x in re.split(r"[;\n]|,\s", said)] if said else []
        hit = [i for i, o in enumerate(options) if fold(o) in want]
        return {"do": "pick_many", "indexes": hit} if hit else stop()

    # a box to type in
    if kind == "area" and not said:
        if re.search(LETTER_TEXT, label) or (re.search(MORE_TEXT, label) and not ctx.get("has_letter_file")):
            return {"do": "fill", "value": p["letter_text"]} if p["letter_text"] else stop()
        if re.search(MORE_TEXT, label) and not req:
            return {"do": "leave", "why": "the letter goes as a file"}
    if value:
        if f.get("combo"):
            return {"do": "type_pick", "value": value}
        if f.get("type") == "date" or f.get("date"):
            value = day(value)
            if not value:
                return stop()
            return {"do": "fill", "value": value, **({"date": True} if f.get("type") != "date" else {})}
        if f.get("type") == "number":
            m = re.fullmatch(r"[^\d]*(\d[\d'’ ,.]*)[^\d]*", value)
            if not m:
                return {"do": "ask", "question": q}
            value = re.sub(r"[^\d.]", "", m.group(1).replace(",", "")).rstrip(".")
        return {"do": "fill", "value": value}
    if f.get("combo") and not options:
        return {"do": "open"}
    return stop()


def plan(fields, packet):
    """every field with its decision, in the order of the form: [(field, decision)]"""
    p = profile(packet)
    files = [f for f in fields if f.get("kind") == "file" and f.get("seen") and not re.search(PARSER, fold(f.get("label")))]
    ctx = {"has_letter_file": any(re.search(LETTER_FILE, fold(f.get("label")) + " " + fold(f.get("name"))) for f in files), "only_file": len(files) == 1}
    return [(f, decide(f, p, ctx)) for f in fields]


SUBMIT = (r"^(submit( now)?|submit (my |your |the )?application|send( (my |your |the )?application)?|apply( now| for this job)?|je postule( a cette offre)?|complete application|finish|"
          r"(bewerbung )?(ab)?senden|bewerbung (ab|ein)(schicken|reichen)|jetzt bewerben|envoyer( ma candidature)?|postuler|soumettre( ma candidature)?)$")
NEXT = r"^(next( step)?|continue|save (and|&) continue|weiter|suivant|review( (my |your )?application)?)$"
OPEN = (r"^((interested )?apply( now| online| for this (job|role|position)| to this job| manually| here)?|i m interested|(jetzt |hier |online |manuell )?(online )?bewerben|(je )?postule[r]?( maintenant| en ligne| ici| manuellement| a cette offre)?|start (your )?application|application)$")
ELSEWHERE = r"linkedin|indeed|xing|seek|google|facebook|apple|sign in|log ?in|anmelden|connexion|autofill|referr"
SENT = (r"thank you for (applying|your application|your interest|submitting)|thanks for applying|application (has been |was |is )?(successfully )?(submitted|received|sent)|"
        r"(we ve|we have|we) (successfully )?received your application|successfully applied|vielen dank fur (ihre|deine) bewerbung|bewerbung (ist |wurde )?(erfolgreich )?(eingegangen|gesendet|versendet|ubermittelt|erhalten)|"
        r"merci (pour|de) votre candidature|candidature (a bien ete |a ete )?(envoyee|recue|transmise)|your application is on its way")
CLOSED = r"no longer (available|accepting|open|active)|position has been filled|job (is |was )?not found|(posting|job|position) (has )?(expired|closed|been closed)|stelle (ist )?nicht mehr|plus disponible|page not found|page you (are|re) looking for (doesn t|does not|no longer) exist|seite die sie suchen (ist nicht vorhanden|existiert nicht)|page que vous (recherchez|cherchez) (n existe|est introuvable)"
HUMAN = r"verify (that )?you are (a )?human|are you a robot|i m not a robot|checking your browser|just a moment|unusual activity|prove you re human|security check|press and hold"
CODE = r"verification code|security code|enter the code|code (we )?(sent|emailed)|confirm your e ?mail|bestatigungscode"


def button(text):
    """what a button is for: 'send', 'next', 'open' (leads to the form), or '' """
    t = fold(text)
    if not t or len(t) > 40 or re.search(ELSEWHERE, t):
        return ""
    return "send" if re.search(SUBMIT, t) else "next" if re.search(NEXT, t) else "open" if re.search(OPEN, t) else ""


def opens(text):
    """a button or link that leads to the form ("Apply now" on a posting's page)"""
    t = fold(text)
    return bool(t) and len(t) <= 40 and not re.search(ELSEWHERE, t) and bool(re.search(OPEN, t))


def standard(q):
    """the standard answer (a key of answers.json) a question is about, or None"""
    label = fold(question(q))
    return next((k for k, rx in ASKED if re.search(rx, label)), None)
