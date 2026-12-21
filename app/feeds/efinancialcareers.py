"""eFinancialCareers: finance jobs, any country, read whole for the country (the title words decide what is kept)."""
import urllib.parse

NAME, LABEL = "efinancialcareers", "eFinancialCareers"
WHAT = "Finance jobs. Read whole for your country on every search; your title words decide what is kept."
COUNTRIES, REMOTE, KEY = None, False, None
FIELD = r"financ|bank|invest|asset|wealth|risk|complian|trading|trader|treasur|fund|quant|audit|accounting|actuar|insur|fintech|controll|credit|portfolio|private equity|hedge"
HOSTS = ["efinancialcareers."]
API = "https://job-search-api.efinancialcareers.com/v1/efc/jobs/search"


def read(ctx):
    name = ctx.country.get("name") or ""
    for page in range(1, (2 if ctx.query else 40) + 1):           # the whole board for the country: nothing is missed for want of a keyword
        ctx.say(f"page {page}", None)
        try:
            d = ctx.get(API + "?" + urllib.parse.urlencode({"q": ctx.query, "location": name, "countryCode2": ctx.code, "page": page, "pageSize": 50, "language": "en", "sortBy": "postedDate"}))
        except Exception as ex:
            ctx.failed(f"page {page}", ex)
            return
        for doc in d.get("data") or []:
            where = doc.get("jobLocation") or {}
            if (where.get("country") or name) != name:
                continue
            url = "https://www.efinancialcareers.com" + (doc.get("detailsPageUrl") or "")
            yield {"id": "efc" + str(doc.get("jobId") or doc.get("id") or ""), "url": url, "title": doc.get("title") or "", "company": doc.get("companyName") or "",
                   "location": where.get("displayName") or name, "published": doc.get("postedDate") or "", "text": doc.get("description") or doc.get("summary") or "",
                   "apply": {"method": "external" if doc.get("isExternalApplication") else "efinancialcareers", "url": url, "questions": []}}
        if page >= int((d.get("meta") or {}).get("pageCount") or 1):
            return
