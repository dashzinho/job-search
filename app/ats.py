"""Employers' own job boards, read as data.

Most employers publish their openings through one of a handful of hiring systems, and each of those gives the list
out publicly as data, anywhere in the world: no account, no key, no browser. Given the address of a careers page
(or of the board itself), this finds which system it is and reads the openings:

    Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Workable, Personio, Workday

read(url, want) -> [{title, company, location, url, text, published}] or None when the address is none of them.
`want(title, location)` says which openings are worth their full text where that costs one more request each."""
import html, json, re, time, urllib.parse, urllib.request
from xml.etree import ElementTree

from . import log

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DETAILS = 40       # at most this many openings are opened one by one in a read
PAGES = 15         # Workday gives 20 a page

FAMILIES = [
    ("greenhouse", r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?/?\?for=)?([A-Za-z0-9_-]+)"),
    ("lever", r"jobs\.(eu\.)?lever\.co/([A-Za-z0-9_.-]+)"),
    ("ashby", r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)"),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([A-Za-z0-9_-]+)"),
    ("workable", r"apply\.workable\.com/([A-Za-z0-9_-]+)"),
    ("personio", r"([a-z0-9-]+)\.jobs\.personio\.(de|com)"),
    ("recruitee", r"([a-z0-9-]+)\.recruitee\.com"),
    ("workday", r"([a-z0-9_-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:wday/cxs/[^/]+/)?(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"),
]
SKIP = {"embed", "api", "js", "v1", "careers", "jobs", "wday"}


def get(url, data=None, accept="application/json", limit=12_000_000):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en", **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(limit).decode("utf-8", "replace")


def plain(markup):
    t = html.unescape(str(markup or ""))
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/tr)\s*/?>", "\n", t)
    t = re.sub(r"(?i)<\s*li[^>]*>", "- ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def detect(text):
    """(family, match) for the first hiring system named in an address or in a page, else (None, None)"""
    for name, pattern in FAMILIES:
        for m in re.finditer(pattern, str(text or "")):
            token = m.group(m.lastindex if name not in ("personio", "workday", "lever") else (2 if name == "lever" else 1))
            if token.lower() not in SKIP:
                return name, m
    return None, None


def day(x):
    if isinstance(x, (int, float)):
        return time.strftime("%Y-%m-%d", time.gmtime(x / 1000 if x > 1e11 else x))
    return str(x or "")[:10]


def read(url, want=lambda title, location: True, company="", pages=PAGES):
    fam, m = detect(url)
    if not fam:
        return None
    out, opened = [], 0
    one = lambda title, where, link, text, when="", org="": out.append({"title": " ".join(str(title or "").split()), "company": org or company, "location": " ".join(str(where or "").split()),
                                                                         "url": link or url, "text": text or "", "published": day(when)})
    if fam == "greenhouse":
        d = json.loads(get(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs?content=true"))
        for j in d.get("jobs") or []:
            one(j.get("title"), (j.get("location") or {}).get("name"), j.get("absolute_url"), plain(j.get("content")), j.get("updated_at") or j.get("first_published"), j.get("company_name") or "")
    elif fam == "lever":
        d = json.loads(get(f"https://api.{m.group(1) or ''}lever.co/v0/postings/{m.group(2)}?mode=json"))
        for j in d if isinstance(d, list) else []:
            lists = "\n".join(f"{x.get('text', '')}\n{plain(x.get('content'))}" for x in j.get("lists") or [])
            one(j.get("text"), (j.get("categories") or {}).get("location"), j.get("hostedUrl"), "\n".join(x for x in (j.get("descriptionPlain"), lists, j.get("additionalPlain")) if x), j.get("createdAt"))
    elif fam == "ashby":
        d = json.loads(get(f"https://api.ashbyhq.com/posting-api/job-board/{m.group(1)}"))
        for j in d.get("jobs") or []:
            if j.get("isListed", True):
                one(j.get("title"), j.get("location"), j.get("jobUrl"), j.get("descriptionPlain") or plain(j.get("descriptionHtml")), j.get("publishedAt"))
    elif fam == "workable":
        d = json.loads(get(f"https://apply.workable.com/api/v1/widget/accounts/{m.group(1)}?details=true"))
        for j in d.get("jobs") or []:
            one(j.get("title"), ", ".join(x for x in (j.get("city"), j.get("country")) if x) or ("Remote" if j.get("telecommuting") else ""), j.get("url"), plain(j.get("description")), j.get("published_on"), d.get("name") or "")
    elif fam == "recruitee":
        d = json.loads(get(f"https://{m.group(1)}.recruitee.com/api/offers/"))
        for j in d.get("offers") or []:
            one(j.get("title"), j.get("location") or ", ".join(x for x in (j.get("city"), j.get("country")) if x), j.get("careers_url"), plain(j.get("description")) + "\n" + plain(j.get("requirements")), j.get("published_at"), j.get("company_name") or "")
    elif fam == "personio":
        root = ElementTree.fromstring(get(f"https://{m.group(1)}.jobs.personio.{m.group(2)}/xml", accept="application/xml"))
        for p in root.iter("position"):
            text = "\n".join(f"{(x.findtext('name') or '').strip()}\n{plain(x.findtext('value'))}" for x in p.iter("jobDescription"))
            one(p.findtext("name"), p.findtext("office"), f"https://{m.group(1)}.jobs.personio.{m.group(2)}/job/{p.findtext('id')}", text, p.findtext("createdAt"), p.findtext("subcompany") or "")
    elif fam == "smartrecruiters":
        base = f"https://api.smartrecruiters.com/v1/companies/{m.group(1)}/postings"
        for offset in range(0, 500, 100):
            d = json.loads(get(f"{base}?limit=100&offset={offset}"))
            for j in d.get("content") or []:
                loc = j.get("location") or {}
                where = ", ".join(x for x in (loc.get("city"), loc.get("country")) if x) or ("Remote" if loc.get("remote") else "")
                text = ""
                if want(j.get("name"), where) and opened < DETAILS:
                    opened += 1
                    try:
                        s = (json.loads(get(f"{base}/{j.get('id')}")).get("jobAd") or {}).get("sections") or {}
                        text = "\n".join(f"{v.get('title', '')}\n{plain(v.get('text'))}" for v in s.values() if isinstance(v, dict))
                        time.sleep(0.3)
                    except Exception:
                        log.caught("ats read")
                        pass
                one(j.get("name"), where, f"https://jobs.smartrecruiters.com/{m.group(1)}/{j.get('id')}", text, j.get("releasedDate"), (j.get("company") or {}).get("name") or "")
            if offset + 100 >= int(d.get("totalFound") or 0):
                break
    elif fam == "workday":
        tenant, wd, site = m.group(1), m.group(2), m.group(3)
        host = f"https://{tenant}.{wd}.myworkdayjobs.com"
        base = f"{host}/wday/cxs/{tenant}/{site}"
        for page in range(pages):
            d = json.loads(get(base + "/jobs", json.dumps({"limit": 20, "offset": page * 20, "searchText": "", "appliedFacets": {}}).encode()))
            posts = d.get("jobPostings") or []
            for j in posts:
                where, text, link, when = j.get("locationsText") or "", "", f"{host}/{site}{j.get('externalPath') or ''}", ""
                vague = not where or re.fullmatch(r"\d+ Locations?", where)
                if j.get("externalPath") and want(j.get("title"), "" if vague else where) and opened < DETAILS:
                    opened += 1
                    try:
                        i = json.loads(get(base + j["externalPath"])).get("jobPostingInfo") or {}
                        text, when = plain(i.get("jobDescription")), i.get("startDate") or ""
                        where = "; ".join([str(i.get("location") or "")] + [str(x) for x in i.get("additionalLocations") or []]).strip("; ") or where
                        link = i.get("externalUrl") or link
                        time.sleep(0.3)
                    except Exception:
                        log.caught("ats read")
                        pass
                one(j.get("title"), where, link, text, when)
            if len(posts) < 20 or (page + 1) * 20 >= int(d.get("total") or 0):
                break
            time.sleep(0.3)
    return [p for p in out if p["title"]]
