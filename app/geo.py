"""Where the postings are, for the map: a place name -> where it is on the earth, and the outline of its country.

Looked up once at OpenStreetMap's free search (one question a second, as it asks) and kept in geo.json in the data
folder, so nothing is asked twice. Only the place name of a posting and the name of a country go out ("Lyon,
France"): nothing about the person, the posting or the search. The map itself is drawn by the page: no map service.
Any country, and several at once: the outlines drawn are those of the countries the postings are in."""
import json, re, threading, time, urllib.parse, urllib.request

from . import core as C, log

CACHE = C.data("geo.json")
STATE = {"running": False}
AGENT = "job-search-app/1.0 (a desktop app; looks up the towns of job postings, cached)"
NOISE = re.compile(r"\b(remote|hybrid|on[- ]?site|home ?office|t[ée]l[ée]travail|flexible|full[- ]time|part[- ]time|\d+ ?%|area|region|greater|metropolitan)\b", re.I)
BORDER = "border:"            # the key of a country's outline in the cache: border:ch
COUNTRIES = 12                # outlines drawn at most: the countries with the most postings


def clean(loc):
    """the part of a posting's location that names a place: 'Lyon (hybrid) / Paris' -> 'Lyon'"""
    s = re.sub(r"\([^)]*\)", " ", str(loc or ""))
    s = re.split(r"\s+/\s+|;|\||\bor\b|\bou\b|\+", s)[0]
    s = NOISE.sub(" ", s)
    s = re.sub(r"^\s*\d{4,5}\s+(?=\D)", "", s)        # a postcode in front of the town
    s = re.sub(r"\s+", " ", s).strip(" ,-·")
    return s[:80]


def known():
    return C.rj(CACHE, {})


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def ask(place, country=""):
    """{"at": [lat, lon], "cc": "fr", "country": "France"}, or None when nothing is found"""
    q = place if "," in place or not country else f"{place}, {country}"
    hits = get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 1, "addressdetails": 1}))
    if not hits:
        return None
    adr = hits[0].get("address") or {}
    return {"at": [round(float(hits[0]["lat"]), 4), round(float(hits[0]["lon"]), 4)], "cc": str(adr.get("country_code") or "").lower(), "country": str(adr.get("country") or "")}


def outline(country):
    """a country's border as rings of [lon, lat], simplified; its far-away parts (islands overseas) are left out"""
    hits = get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"country": country, "format": "json", "limit": 1, "polygon_geojson": 1, "polygon_threshold": 0.02}), 40)
    g = (hits[0].get("geojson") or {}) if hits else {}
    polys = g.get("coordinates") or []
    rings = [poly[0] for poly in (polys if g.get("type") == "MultiPolygon" else [polys])] if g.get("type") in ("Polygon", "MultiPolygon") else []
    rings = [[[round(float(x), 3), round(float(y), 3)] for x, y in ring] for ring in rings if len(ring) >= 4]
    if not rings:
        return []
    box = lambda ring: (min(x for x, _ in ring), min(y for _, y in ring), max(x for x, _ in ring), max(y for _, y in ring))
    size = lambda ring: (box(ring)[2] - box(ring)[0]) * (box(ring)[3] - box(ring)[1])
    main = max(rings, key=size)
    x0, y0, x1, y1 = box(main)
    dx, dy = (x1 - x0) * 0.35, (y1 - y0) * 0.35
    near = [ring for ring in rings if box(ring)[0] >= x0 - dx and box(ring)[2] <= x1 + dx and box(ring)[1] >= y0 - dy and box(ring)[3] <= y1 + dy]
    return sorted(near, key=size, reverse=True)[:12]


def placed(v):
    return v if isinstance(v, dict) and v.get("at") else None


def stale(got, place):
    """not looked up yet, or kept by an older version without its country"""
    return place not in got or isinstance(got[place], list)


def fill(places, lock=None, pause=1.1):
    """looks up what is not known yet, in the background: the places first, then the outline of each country they are in"""
    got = known()
    todo = [p for p in dict.fromkeys(places) if p and stale(got, p)]
    lands = lambda: {v["cc"]: v["country"] for v in known().values() if placed(v) and v.get("cc") and v.get("country")}
    if STATE["running"] or (not todo and all(BORDER + cc in got for cc in lands())):
        return len(todo)
    STATE["running"] = True
    home = (C.criteria().get("country") or {}).get("name") or ""

    def keep(k, v):
        if lock:
            with lock:
                C.wj(CACHE, {**known(), k: v})
        else:
            C.wj(CACHE, {**known(), k: v})

    def work():
        try:
            for p in todo[:120]:
                keep(p, ask(p, home))
                time.sleep(pause)
            for cc, name in list(lands().items())[:40]:
                if BORDER + cc not in known():
                    keep(BORDER + cc, outline(name))
                    time.sleep(pause)
        except Exception:
            log.caught("geo work")
            pass                                # no network, or asked to slow down: the next look at the map goes on
        finally:
            STATE["running"] = False
    threading.Thread(target=work, daemon=True).start()
    return len(todo) or 1


def points(rows, lock=None, look=True):
    """the postings by place: {"points": [{"place", "lat", "lon", "cc", "postings"}], "outlines": {"fr": rings}, "nowhere", "looking"}"""
    by = {}
    for e in rows:
        by.setdefault(clean(e.get("location")), []).append(e)
    got = known()
    spots, nowhere, missing = {}, 0, []
    for place, es in by.items():
        v = placed(got.get(place)) if place else None
        if v:                                   # "Lyon" and "Lyon, France" are one spot: the same point, the shorter name
            at = v["at"]
            s = spots.setdefault((round(at[0], 2), round(at[1], 2)), {"place": place, "lat": at[0], "lon": at[1], "cc": v.get("cc") or "", "es": []})
            s["place"] = min(s["place"], place, key=len)
            s["es"] += es
        else:
            nowhere += len(es)
            if place and stale(got, place):
                missing.append(place)
    out = [{"place": s["place"], "lat": s["lat"], "lon": s["lon"], "cc": s["cc"],
            "postings": [{k: e.get(k) for k in ("id", "title", "company", "fit", "state")} for e in sorted(s["es"], key=lambda e: -(e.get("fit") or 0))]} for s in spots.values()]
    count = {}
    for s in out:
        count[s["cc"]] = count.get(s["cc"], 0) + len(s["postings"])
    top = sorted((cc for cc in count if cc), key=lambda cc: -count[cc])[:COUNTRIES]
    left = fill(missing, lock) if look else 0
    return {"points": out, "nowhere": nowhere, "looking": bool(left) or STATE["running"], "outlines": {cc: got[BORDER + cc] for cc in top if got.get(BORDER + cc)}}
