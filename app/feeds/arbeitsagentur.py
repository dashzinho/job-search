"""Bundesagentur für Arbeit: Germany's public job board, the largest there (also every posting of many other boards).
Its public search, the one its own site uses; no account."""
import base64, urllib.parse

NAME, LABEL = "arbeitsagentur", "Bundesagentur für Arbeit"
WHAT = "Germany's public job board, the largest there. Asked search by search, from the searches in your profile."
COUNTRIES, FIELD, REMOTE, KEY = {"DE"}, None, False, None
HOSTS = ["arbeitsagentur.de"]
API = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service"
HEAD = {"X-API-Key": "jobboerse-jobsuche"}            # the public key its own site sends, the same for everyone


def read(ctx):
    for q in ctx.searches:
        for place in ctx.places:
            ctx.say(q + (f" in {place}" if place else ""), None)
            for page in range(1, (4 if not place else 2) + 1):
                try:
                    d = ctx.get(f"{API}/pc/v6/jobs?" + urllib.parse.urlencode({"was": q, "wo": place, "size": 50, "page": page, "angebotsart": 1, "veroeffentlichtseit": min(ctx.days, 100)}), HEAD)
                except Exception as ex:
                    ctx.failed(f"{q} / {place}", ex)
                    break
                rows = d.get("ergebnisliste") or []
                for j in rows:
                    ref = j.get("referenznummer") or ""
                    where = ((j.get("stellenlokationen") or [{}])[0].get("adresse") or {})

                    def more(ref=ref, j=j):
                        det = ctx.get(f"{API}/pc/v4/jobdetails/" + base64.b64encode(ref.encode()).decode(), HEAD)
                        return det.get("stellenangebotsBeschreibung") or "", {"method": "external", "url": det.get("externeURL") or j.get("externeURL") or "", "questions": []}
                    yield {"id": "ba" + ref, "url": f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}", "title": j.get("stellenangebotsTitel") or "",
                           "company": j.get("firma") or "", "location": where.get("ort") or "", "published": j.get("datumErsteVeroeffentlichung") or "", "more": more}
                if page * 50 >= int(d.get("maxErgebnisse") or 0):
                    break
