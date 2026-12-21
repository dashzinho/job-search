"""Himalayas: work from home, any country; only the openings that allow the person's country are kept."""
import urllib.parse

NAME, LABEL = "himalayas", "Himalayas"
WHAT = "Jobs you can do from home, open to your country. On when your search says remote."
COUNTRIES, FIELD, REMOTE, KEY = None, None, True, None
HOSTS = ["himalayas.app"]
API = "https://himalayas.app/jobs/api/search"


def read(ctx):
    land = ctx.country.get("name") or ""
    for q in ctx.searches:
        ctx.say(q, None)
        for page in range(1, 3):
            try:
                d = ctx.get(API + "?" + urllib.parse.urlencode({"q": q, "page": page, **({"country": land} if land else {})}))
            except Exception as ex:
                ctx.failed(q, ex)
                break
            rows = d.get("jobs") or []
            for j in rows:
                lands = j.get("locationRestrictions") or []
                if lands and land and land not in lands:
                    continue
                yield {"id": "hi" + str(j.get("guid") or ""), "url": j.get("applicationLink") or j.get("guid") or "", "title": j.get("title") or "", "company": j.get("companyName") or "",
                       "location": "Remote" + (f" ({', '.join(lands[:3])})" if lands else ""), "published": j.get("pubDate") or "", "text": j.get("description") or j.get("excerpt") or "",
                       "apply": {"method": "external", "url": "", "questions": []}}
            if len(rows) < 20:
                break
