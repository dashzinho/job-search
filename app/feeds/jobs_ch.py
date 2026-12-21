"""jobs.ch / jobup.ch: Switzerland, asked search by search and place by place."""
import urllib.parse

NAME, LABEL = "jobs_ch", "jobs.ch / jobup.ch"
WHAT = "Switzerland's largest job board. Asked search by search, from the searches in your profile."
COUNTRIES, FIELD, REMOTE, KEY = {"CH"}, None, False, None
HOSTS = ["jobs.ch", "jobup.ch"]
API = "https://www.jobs.ch/api/v1/public/search"


def read(ctx):
    for q in ctx.searches:
        for place in ctx.places:
            ctx.say(q + (f" in {place}" if place else ""), None)
            docs = []
            for page in range(1, (5 if not place else 3) + 1):         # 20 a page at most; the whole country gets more pages
                try:
                    d = ctx.get(API + "?" + urllib.parse.urlencode({"query": q, "location": place, "rows": 20, "sort": "date", "page": page}))
                except Exception as ex:
                    ctx.failed(f"{q} / {place}", ex)
                    break
                docs += d.get("documents") or []
                if page >= int(d.get("num_pages") or 1) or (docs and ctx.old(docs[-1].get("publication_date"))):
                    break
            for doc in docs:
                if not doc.get("is_active", True):
                    continue
                fid, links = doc.get("job_id"), doc.get("_links") or {}
                url = (next((links[k] for k in [f"detail_{x}" for x in ctx.languages + ["en", "fr", "de"]] if links.get(k)), {}).get("href") or "").replace("jobup.ch", "jobs.ch")

                def more(fid=fid, doc=doc):
                    det = ctx.get(f"{API}/job/{fid}")
                    return (det.get("template_text") or det.get("template") or doc.get("preview") or "",
                            {"method": det.get("application_method") or "", "url": det.get("application_url") or det.get("external_url") or "",
                             "questions": det.get("application_questions") or [], "contact": det.get("contact_person") or det.get("contacts") or []})
                yield {"id": fid, "url": url, "title": doc.get("title") or "", "company": doc.get("company_name") or "", "location": doc.get("place") or "",
                       "published": doc.get("publication_date") or "", "more": more}
