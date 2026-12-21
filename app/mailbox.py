"""The code or the link a career site mails to confirm an account or an application, read by the app itself.

Only when the person set it up (criteria.json `mail`: {host, user, port?}; the mailbox password is typed by them once,
into the app, and kept by the keychain: vault.py, name "mail"). It reads through IMAP, read-only: it never sends,
moves, marks or deletes anything. It looks only at mail that came in after the app asked for the code, and takes a
message only when it comes from the site the form is on or names the employer; everything else is not opened further.
A link is followed only when it leads to that same site.

    wait(home, cfg, host, company, since, seconds)  -> {"code": "123456"} | {"link": "https://..."} | {} (nothing came)
    ready(home, cfg)                                -> '' or why it cannot be read

Gmail, Outlook and the like want an "app password" for this (made in the account's security settings); the person's
normal password is not used and is never asked for."""
import email, email.utils, imaplib, re, time
from email.header import decode_header, make_header

from . import log, vault

CODE_NEAR = r"(?:code|pin|otp|passcode|verification|bestatigungscode|best[aä]tigungscode|code de (?:v[ée]rification|confirmation))"
LINK_WORDS = r"verif|confirm|activat|validate|validat|token|registration|best[aä]tig|aktivier|email[-_]?check"
GENERIC = {"com", "net", "org", "io", "co", "ch", "de", "fr", "eu", "uk", "www", "jobs", "careers", "career", "mail", "email", "apply", "hire", "app", "wd1", "wd3", "wd5", "myworkdayjobs", "successfactors"}


def site(host):
    """the name that matters in an address: 'career5.successfactors.eu~acme' -> {'successfactors', 'acme'}; 'jobs.acme.com' -> {'acme'}"""
    h, _, who = str(host or "").lower().partition("~")
    h = re.sub(r"^https?://", "", h).split("/")[0].split(":")[0]
    parts = h.split(".")
    reg = ".".join(parts[-2:]) if len(parts) >= 2 else h
    return {"reg": reg, "names": {p for p in parts[:-1] + ([who] if who else []) if p and p not in GENERIC and len(p) > 2}}


def text_of(msg):
    out = []
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_maintype() != "text":
            continue
        try:
            t = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        except Exception:
            continue
        if part.get_content_subtype() == "html":
            t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
            t = re.sub(r'(?i)<a\b[^>]*href="([^"]+)"[^>]*>', r" \1 ", t)
            t = re.sub(r"(?s)<[^>]+>", " ", t)
        out.append(t)
    return re.sub(r"&amp;", "&", " ".join(out))


def pick(messages, host, company=""):
    """from [{from, subject, text}] (newest first): the code or the link of the one that belongs to this site. Pure."""
    s = site(host)
    firm = {w for w in re.findall(r"[a-z0-9]+", str(company or "").lower()) if len(w) > 3}
    for m in messages:
        sender = (email.utils.parseaddr(m.get("from") or "")[1] or "").lower()
        dom = sender.split("@")[-1]
        blob = (m.get("from") or "") + " " + (m.get("subject") or "") + " " + (m.get("text") or "")[:4000]
        low = blob.lower()
        mine = dom.endswith(s["reg"]) or any(n in dom for n in s["names"]) or any(re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", low) for n in s["names"] | firm)
        if not mine:
            continue
        body = (m.get("subject") or "") + "\n" + (m.get("text") or "")
        c = re.search(CODE_NEAR + r"[^0-9]{0,40}?(?<![0-9A-Za-z])([0-9]{4,8})(?![0-9A-Za-z])", body, re.I) or re.search(r"(?<![0-9A-Za-z])([0-9]{4,8})(?![0-9A-Za-z])[^0-9]{0,40}?" + CODE_NEAR, body, re.I)
        links = [u.rstrip(".,)>\"'") for u in re.findall(r"https://[^\s<>\"']+", body)]
        good = [u for u in links if re.search(LINK_WORDS, u, re.I) and (re.sub(r"^https://", "", u).split("/")[0].split(":")[0].lower().endswith(s["reg"])
                                                                         or any(n in re.sub(r"^https://", "", u).split("/")[0].lower() for n in s["names"]))]
        if c:
            return {"code": c.group(1)}
        if good:
            return {"link": good[0]}
    return {}


def _open(home, cfg):
    secret = vault.get(home, "mail")
    if not (cfg and cfg.get("host") and cfg.get("user") and secret):
        return None
    box = imaplib.IMAP4_SSL(cfg["host"], int(cfg.get("port") or 993), timeout=25)
    box.login(cfg["user"], secret)
    box.select(cfg.get("folder") or "INBOX", readonly=True)
    return box


def ready(home, cfg):
    if not (cfg and cfg.get("host") and cfg.get("user")):
        return "no mailbox is set up for confirmation codes"
    if not vault.get(home, "mail"):
        return "the mailbox has no password kept yet: give it in the app (Autopilot, Confirmation mail)"
    try:
        box = _open(home, cfg)
        box.logout()
        return ""
    except Exception as ex:
        log.caught("mailbox ready")
        return "the mailbox could not be opened: " + str(ex).split("\n")[0][:120]


def recent(home, cfg, since, limit=12):
    """mail that came after `since` (a time.time()), newest first, as [{from, subject, text}]"""
    if cfg.get("file"):                                          # the tests: messages from a file instead of a mailbox
        import json
        try:
            with open(cfg["file"], encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []
    box = _open(home, cfg)
    if box is None:
        return []
    try:
        day = time.strftime("%d-%b-%Y", time.gmtime(since - 86400))
        _, data = box.search(None, "SINCE", day)
        out = []
        for num in reversed((data[0] or b"").split()[-limit * 3:]):
            _, got = box.fetch(num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(got[0][1])
            try:
                at = email.utils.parsedate_to_datetime(msg.get("Date")).timestamp()
            except Exception:
                log.caught("mailbox recent")
                at = since
            if at < since - 90:
                continue
            out.append({"from": str(make_header(decode_header(msg.get("From") or ""))), "subject": str(make_header(decode_header(msg.get("Subject") or ""))), "text": text_of(msg)})
            if len(out) >= limit:
                break
        return out
    finally:
        try:
            box.logout()
        except Exception:
            log.caught("mailbox recent")
            pass


def wait(home, cfg, host, company, since, seconds=150, read=None):
    """look every few seconds until the site's mail is there"""
    end = time.time() + seconds
    while True:
        try:
            hit = pick((read or recent)(home, cfg, since), host, company)
        except Exception:
            log.caught("mailbox wait")
            hit = {}
        if hit or time.time() >= end:
            return hit
        time.sleep(8)
