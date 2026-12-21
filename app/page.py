"""The shortlist as one page for a screen (job-shortlist.html)."""
import datetime as dt, html, os, re

from .base import (HOME, HOST, data)
from .applying import (open_fits, regions)
from .tracking import (counts)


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
