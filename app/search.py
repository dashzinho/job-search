"""What every reading of a board needs: a polite request, a page made plain, what was found kept. The boards themselves are in feeds/."""
import datetime as dt, html, json, re, time

from . import log, store

from .base import (BOARDS, LEDGER, criteria, ledger, rj)
from .postings import (key_of, plainly_not, put, twin_of)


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



def keep_new(fresh):
    """the postings just found, into the ledger as it is NOW (a judgement made meanwhile is not written over)"""
    store.add(LEDGER, fresh)


PROGRESS = {"running": False, "step": "", "found": 0, "started": 0, "done": 0}     # a search under way, for whoever watches (the page)


def progress(step, found=None):
    PROGRESS["step"] = step
    if found is not None:
        PROGRESS["found"] = found
