"""Adzuna: one search over the job boards of many countries. Needs a free key of the person's (an app id and a key).
It gives the start of each posting's text only; the judge works with what there is."""
import urllib.parse

NAME, LABEL = "adzuna", "Adzuna"
WHAT = "The postings of many job boards in one search, in 19 countries. Needs a free key from Adzuna."
COUNTRIES = {"GB", "US", "DE", "FR", "AT", "AU", "BE", "BR", "CA", "CH", "ES", "IN", "IT", "MX", "NL", "NZ", "PL", "SG", "ZA"}
FIELD, REMOTE = None, False
KEY = {"env": ["ADZUNA_APP_ID", "ADZUNA_APP_KEY"], "parts": ["app id", "app key"], "get": "https://developer.adzuna.com/signup"}
HOSTS = ["adzuna."]
API = "https://api.adzuna.com/v1/api/jobs"


def read(ctx):
    app_id, app_key = (ctx.key.split(":", 1) + [""])[:2]
    land = ctx.code.lower()
    for q in ctx.searches:
        for place in ctx.places:
            ctx.say(q + (f" in {place}" if place else ""), None)
            for page in range(1, 3):
                try:
                    d = ctx.get(f"{API}/{land}/search/{page}?" + urllib.parse.urlencode({"app_id": app_id, "app_key": app_key, "what": q, "where": place, "results_per_page": 50,
                                                                                         "max_days_old": ctx.days, "sort_by": "date"}))
                except Exception as ex:
                    ctx.failed(f"{q} / {place}", str(ex).replace(app_key, "…") if app_key else ex)
                    break
                rows = d.get("results") or []
                for j in rows:
                    yield {"id": "az" + str(j.get("id") or ""), "url": j.get("redirect_url") or "", "title": j.get("title") or "", "company": (j.get("company") or {}).get("display_name") or "",
                           "location": (j.get("location") or {}).get("display_name") or "", "published": j.get("created") or "", "text": j.get("description") or "",
                           "apply": {"method": "external", "url": "", "questions": []}}
                if len(rows) < 50:
                    break
