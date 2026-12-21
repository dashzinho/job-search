"""Arbeitnow: jobs in Germany, many of them in English, the newest first; read whole (the title words decide)."""
NAME, LABEL = "arbeitnow", "Arbeitnow"
WHAT = "Jobs in Germany, many in English and with visa help. Read whole, newest first; your title words decide what is kept."
COUNTRIES, FIELD, REMOTE, KEY = {"DE"}, None, False, None
HOSTS = ["arbeitnow.com"]
API = "https://www.arbeitnow.com/api/job-board-api"


def read(ctx):
    for page in range(1, 6):
        ctx.say(f"page {page}", None)
        try:
            d = ctx.get(f"{API}?page={page}")
        except Exception as ex:
            ctx.failed(f"page {page}", ex)
            return
        rows = d.get("data") or []
        for j in rows:
            yield {"id": "an" + str(j.get("slug") or ""), "url": j.get("url") or "", "title": j.get("title") or "", "company": j.get("company_name") or "",
                   "location": (j.get("location") or "") + (" (remote)" if j.get("remote") else ""), "published": j.get("created_at") or "", "text": j.get("description") or "",
                   "apply": {"method": "external", "url": "", "questions": []}}
        if not rows or ctx.old(rows[-1].get("created_at")) or not (d.get("links") or {}).get("next"):
            return
