"""An account on an employer's career site, made and used by the app for the person. No browser in here, only the
reading of a page: is this a sign-in, a sign-up, or a "we sent you a code" page, and which field and button is which.

It is used only when the person allowed it (criteria.json auto.accounts, set by them in the app): making an account
accepts that site's terms in their name, and that is theirs to allow. The password is made by the app and kept by
the computer's keychain (vault.py); nobody reads it, the person included, unless they look it up there themselves.

Never here: a job board or a network (LinkedIn and the like), a "sign in with Google/LinkedIn" button, and anything
that asks who is there (a CAPTCHA). Those stay the person's."""
import re

from . import autofill as A

SIGNUP_WORDS = (r"create (an |my |your |a new |a )?account|sign ?up|register|registrieren|registrierung|konto (erstellen|anlegen)|neues konto|creer (un|mon|votre) compte|"
                r"s inscrire|inscription|new (user|candidate)|not (yet )?registered|no account|don t have an account|noch kein konto|pas encore de compte")
SIGNIN_BTN = r"^(sign in|log ?in|login|anmelden|einloggen|se connecter|connexion|sign in to (my|your) account)$"
MAKE_BTN = (r"^(create (an |my |your |a )?account|sign ?up|register( now)?|registrieren|jetzt registrieren|konto (erstellen|anlegen)|creer (un|mon) compte|s inscrire|"
            r"join( now)?|continue|next|weiter|submit|save)$")
OTHER_DOOR = r"linkedin|google|facebook|apple|microsoft|xing|indeed|seek|sso\b|single sign"
CONFIRM = r"confirm|repeat|re ?enter|re ?type|retype|verify|again|wiederhol|bestatig|confirmer|confirmation"
LOGIN = r"\be ?mail\b|user ?name|\buser id\b|benutzername|identifiant|courriel|^login$"
VERIFY = (A.CODE + r"|check your (e ?mail|inbox|mailbox)|verify your (e ?mail|account)|we (ve |have )?(just )?sent (you )?(an e ?mail|a link|a code|a verification)|"
          r"activation link|activate your account|e ?mail (adresse )?bestatigen|bestatigungslink|lien de (confirmation|verification)|verifiez votre")
REFUSED = r"incorrect|invalid (e ?mail|user|password|credentials|login)|wrong (password|e ?mail)|not recogni[sz]ed|did not match|doesn t match|do not match|falsch|ungultig|incorrecte?s?\b|try again"
EXISTS = r"already (exists|registered|in use|taken|have an account|been used)|account exists|bereits (registriert|vergeben|vorhanden)|existe deja|deja (utilise|enregistre)"
VERIFY_BTN = r"^(verify( e ?mail| code| account)?|confirm( e ?mail| code)?|continue|submit|next|weiter|bestatigen|valider|activate( account)?)$"
CODE_FIELD = r"code|otp|pin\b|token|bestatigung|verification"


def passwords(fields):
    return [f for f in fields if f.get("seen") and f.get("type") == "password"]


def seen_text(fields):
    return [f for f in fields if f.get("seen") and f.get("kind") == "text" and f.get("type") != "password"]


def kind(fields, buttons, text):
    """what stands where the form should be: 'signin' | 'signup' | 'verify' | ''"""
    pw = passwords(fields)
    words = [A.fold(b.get("text")) for b in buttons if not b.get("off")]
    if not pw:
        return "verify" if re.search(VERIFY, text or "") and len(seen_text(fields)) <= 2 else ""
    if len(pw) >= 2 or any(re.search(CONFIRM, A.fold(f.get("label"))) for f in pw):
        return "signup"
    named = any(re.search(r"first name|last name|vorname|nachname|prenom|^nom$|full name", A.fold(A.question(f.get("label")))) for f in seen_text(fields))
    if named and not any(re.search(SIGNIN_BTN, w) for w in words):
        return "signup"
    return "signin"


def login_field(fields):
    """where the e-mail (the login) goes"""
    c = seen_text(fields)
    hit = [f for f in c if f.get("type") == "email"] or [f for f in c if re.search(LOGIN, A.fold(A.question(f.get("label"))) + " " + A.fold(f.get("name")) + " " + A.fold(f.get("autocomplete")))]
    return hit[0] if hit else (c[0] if len(c) == 1 else None)


def press(buttons, rx, also=""):
    """the button for this, never one that leads through another company's sign-in. The last one that fits."""
    hits = [b for b in buttons if not b.get("off") and re.search(rx, A.fold(b.get("text"))) and not re.search(OTHER_DOOR, A.fold(b.get("text")))]
    if also and not hits:
        hits = [b for b in buttons if not b.get("off") and re.search(also, A.fold(b.get("text"))) and not re.search(OTHER_DOOR, A.fold(b.get("text"))) and len(A.fold(b.get("text"))) <= 60]
    hits.sort(key=lambda b: (bool(b.get("submit")), bool(b.get("inform")), b.get("n", 0)))
    return hits[-1] if hits else None


def to_signup(buttons):
    """the way from a sign-in page to where an account is made"""
    return press(buttons, r"^(" + SIGNUP_WORDS + r")( now| here)?$", also=SIGNUP_WORDS)


def consents(fields):
    """boxes that making an account needs: the site's terms and its privacy notice. Never a newsletter or a talent pool."""
    return [f for f in fields if f.get("seen") and f.get("kind") == "check" and not f.get("value")
            and re.search(A.CONSENT + r"|\b(i (agree|accept)|ich (stimme|akzeptiere)|j accepte)\b", A.fold(f.get("label"))) and not re.search(A.NOT_CONSENT, A.fold(f.get("label")))]


def code_field(fields):
    c = seen_text(fields)
    hit = [f for f in c if re.search(CODE_FIELD, A.fold(A.question(f.get("label"))) + " " + A.fold(f.get("name")) + " " + A.fold(f.get("autocomplete")))]
    return hit[0] if hit else (c[0] if len(c) == 1 else None)


def own_ask(q):
    """a question of the sign-up page that the app answers itself (the password it makes)"""
    return bool(q.get("theirs")) and bool(re.search(r"password|passwort|mot de passe|kennwort", A.fold(q.get("question"))))
