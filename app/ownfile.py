"""The person's own Word file as their CV: the same file, with only the words of a tailored CV changed in it.

A .docx is a zip; the text is in word/document.xml. Nothing is parsed and written again, because a file written by
another hand is one Word may want to repair: the places of the words are looked up in the bytes and only those bytes
change. Every other part of the file is copied as it is.

    find(path, facts)            which paragraph of the file says which fact, and what the file does not say
    write(path, out, facts, cv)  the file with the tailored points, opening and skills in the places of the old ones
    opening(path, facts)         the sentence of the file that the opening written for a posting takes the place of"""
import collections, difflib, re, zipfile
from xml.parsers import expat
from xml.sax.saxutils import escape

from .base import Refused
from .checks import nearest

PART = "word/document.xml"
SPACE = {"w:tab": " ", "w:br": " ", "w:cr": " ", "w:noBreakHyphen": "-"}      # in the line, but not words that can be written over
STAYS = {"w:sectPr", "w:sdt", "w:drawing", "w:pict", "w:object", "w:commentRangeStart", "w:commentReference", "w:footnoteReference"}      # a paragraph that carries more than its words
GLYPH = re.compile(r"^[\s•●◦▪■·‣⁃*–—-]*")
ALIKE = 0.9                     # how close a line of the file must be to a fact to be that fact


class Line:
    """one paragraph: `text`, the pieces it is made of [(text, from, to, tag from)] by place in the bytes (None: a tab or a break), where it begins and ends"""

    def __init__(self, begin, parent, spare):
        self.begin, self.end, self.parent, self.spare = begin, 0, parent, spare      # spare: the second copy Word keeps of a text box, for old programs
        self.bits, self.stays, self.marks = [], False, []      # stays: it carries more than its words, so it cannot be taken out
        self.bound = False                                      # a field Word fills in from elsewhere in the file: what is written there does not last

    @property
    def text(self):
        return "".join(b[0] for b in self.bits)


def lines(xml):
    """every paragraph of the part, in order. A paragraph inside a text box is a line of its own, not part of the one that holds the box"""
    out, open_, tags, spare, children = [], [], [], 0, {}
    p = expat.ParserCreate()
    p.buffer_text = False
    here, bound = {}, set()                                     # bound: the content controls that are such fields

    def start(tag, attrs):
        nonlocal spare
        at = p.CurrentByteIndex
        if tags:
            children.setdefault(tags[-1][1], []).append(tag)
        if tag == "mc:Fallback":
            spare += 1
        if tag in ("w:dataBinding", "w15:dataBinding"):
            bound.add(next(a for t, a in reversed(tags) if t == "w:sdt"))
        if tag == "w:p":
            open_.append(Line(at, tags[-1] if tags else None, spare > 0))
            open_[-1].bound = any(a in bound for t, a in tags if t == "w:sdt")
        elif open_:
            if tag in ("w:dataBinding", "w15:dataBinding"):
                open_[-1].bound = True
            if tag == "w:t":
                here.update(tag=at, text="", inner=xml.index(b">", at) + 1)
            elif tag in SPACE and (tag != "w:tab" or tags[-1][0] == "w:r"):      # a w:tab among the tab stops is not one in the text
                open_[-1].bits.append((SPACE[tag], None, None, None))
            elif tag in ("w:bookmarkStart", "w:bookmarkEnd"):
                open_[-1].marks.append((tag, attrs.get("w:id")))
            if tag in STAYS:
                open_[-1].stays = True
        tags.append((tag, at))

    def end(tag):
        nonlocal spare
        at = p.CurrentByteIndex
        tags.pop()
        if tag == "mc:Fallback":
            spare -= 1
        if tag == "w:t" and open_ and here:
            if xml[here["inner"] - 2:here["inner"] - 1] != b"/":                 # <w:t/> holds nothing
                open_[-1].bits.append((here["text"], here["inner"], at, here["tag"]))
            here.clear()
        elif tag == "w:p":
            x = open_.pop()
            x.end = at + len(b"</w:p>") if xml[at:at + 6] == b"</w:p>" else xml.index(b">", at) + 1
            out.append(x)

    def words(t):
        if here:
            here["text"] += t
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, words
    p.Parse(xml, True)
    out.sort(key=lambda x: x.begin)
    for x in out:
        starts, ends = [i for t, i in x.marks if t == "w:bookmarkStart"], [i for t, i in x.marks if t == "w:bookmarkEnd"]
        around = [c for c in children.get(x.parent[1], []) if not c.endswith("Pr")] if x.parent else []
        x.stays = x.stays or sorted(starts) != sorted(ends) or (x.parent and x.parent[0] in ("w:tc", "w:txbxContent") and set(around) != {"w:p"})
    return out


def opened(path):
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read(PART)
            if "word/settings.xml" in z.namelist() and b"<w:documentProtection" in z.read("word/settings.xml"):
                raise Refused("that file is protected against changes: save a copy without the protection")
        return xml, lines(xml)
    except (KeyError, zipfile.BadZipFile, expat.ExpatError) as ex:
        raise Refused("that is not a Word file (.docx) that can be read") from ex


def plain(s):
    return " ".join(GLYPH.sub("", str(s)).casefold().replace("\u00ad", "").replace("’", "'").split()).rstrip(" .;")


def entries(facts):
    """(experience or education, title, points) of every role and degree of the facts or of a checked CV, in the same order: a title alone may be there twice"""
    return [("experience", r["title"], r["bullets"]) for x in facts.get("experience") or [] for r in x["roles"]] + [("education", e["title"], e["bullets"]) for e in facts.get("education") or []]


def find(path, facts):
    """{"points": [[(their words, [paragraphs])] for each of `entries`], "opening": [paragraphs], "skills": {group: [paragraphs]}, "not_there": [words]}. A paragraph is a number; the copies of one go together"""
    _, ls = opened(path)
    texts = [plain(x.text) for x in ls]
    taken = set()

    def place(words):
        """the first paragraph that says this and is not another fact's yet, with its copies"""
        want, best = plain(words), (0, None)
        for i, t in enumerate(texts):
            if i in taken or not t or ls[i].spare or abs(len(t) - len(want)) > 0.25 * max(len(t), len(want)):
                continue
            r = 1.0 if t == want else difflib.SequenceMatcher(None, t, want, autojunk=False).ratio()
            if r > best[0]:
                best = (r, i)
        if best[0] < ALIKE:
            return []
        same = [best[1]] + [i for i, t in enumerate(texts) if ls[i].spare and i not in taken and t == texts[best[1]]][:1]
        taken.update(same)
        return same
    out = {"points": [], "opening": [], "skills": {}, "not_there": []}
    for _, _, bullets in entries(facts):
        rows = [(b, place(b)) for b in bullets]
        out["points"].append([r for r in rows if r[1]])
        out["not_there"] += [b for b, at in rows if not at]
    for group, items in (facts.get("skills") or {}).items():
        at = [i for i in range(len(ls)) if i not in taken and listed(ls[i].text, items)]
        if at:
            out["skills"][group] = at
            taken.update(at)
        elif items:
            out["not_there"].append(f"{group}: {', '.join(items)}")
    first = min((at[0] for rows in out["points"] for _, at in rows), default=len(ls))
    known = [plain(v) for v in (facts.get(k) for k in ("name", "location", "email", "phone", "linkedin", "github")) if v]
    for i in range(first):                                           # their opening: the first real sentence before the first point, that is not how to reach them
        if i not in taken and not ls[i].spare and len(texts[i]) >= 60 and len(texts[i].split()) >= 9 and not any(k in texts[i] for k in known):
            out["opening"] = [i] + [j for j, t in enumerate(texts) if ls[j].spare and t == texts[i]][:1]
            break
    return out


def opening(path, facts):
    _, ls = opened(path)
    return next((ls[i].text.strip() for i in find(path, facts)["opening"]), "")


def listed(text, items):
    """(from, to, what stands between two of them) where a paragraph lists these skills and nothing else, or None"""
    low, spots = text.casefold(), []
    for s in items:
        m = re.search(r"(?<!\w)" + re.escape(str(s).casefold()) + r"(?!\w)", low)
        if m:
            spots.append(m.span())
    spots.sort()
    if not spots or len(spots) < len(items) * 0.7:
        return None
    between = {text[a[1]:b[0]] for a, b in zip(spots, spots[1:])}
    if len(between) > 1 or any(not re.fullmatch(r"\s*[,;|/·•–-]?\s*", b) or not b for b in between) or plain(text[spots[-1][1]:]):
        return None
    return spots[0][0], spots[-1][1], (between or {", "}).pop()


def rewrite(xml, line, new):
    """the changes [(from, to, bytes)] that make a paragraph say `new`: what stays the same keeps its own look, what is new takes the look of most of what it replaces. None when it cannot be done: a tab or a break is in the way, or Word would write over it"""
    old = line.text
    if line.bound:
        return None
    if old == new:
        return []
    a = 0
    while a < min(len(old), len(new)) and old[a] == new[a]:
        a += 1
    b = 0
    while b < min(len(old), len(new)) - a and old[-1 - b] == new[-1 - b]:
        b += 1
    while a and (old[a - 1].isalnum() and (a < len(old) and old[a].isalnum() or a < len(new) and new[a].isalnum())):      # whole words only
        a -= 1
    while b and old[len(old) - b].isalnum() and (old[len(old) - b - 1:len(old) - b].isalnum() or new[len(new) - b - 1:len(new) - b].isalnum()):
        b -= 1
    lo, hi, middle = a, len(old) - b, new[a:len(new) - b]
    at, spots = 0, []
    for text, begin, end, tag in line.bits:
        spots.append((at, at + len(text), begin, end, tag, text))
        at += len(text)
    touched = [s for s in spots if s[0] < hi and s[1] > lo]
    if lo == hi:                                                     # only something put in: it goes on from what stands before it
        touched = [s for s in spots if s[2] is not None and s[0] <= lo <= s[1]][:1]
    if not touched or any(s[2] is None for s in touched):
        return None
    main = max(touched, key=lambda s: min(s[1], hi) - max(s[0], lo))
    out = []
    for s in touched:
        text = s[5][:max(0, lo - s[0])] + (middle if s is main else "") + s[5][max(0, hi - s[0]):] if s[0] < hi or s is main else s[5]
        out.append((s[2], s[3], escape(text).encode("utf-8")))
        if b"xml:space" not in xml[s[4]:s[2]]:
            out.append((s[4], s[4] + 4, b'<w:t xml:space="preserve"'))
    return out


def write(path, out, facts, cv):
    """the file at `out` = the file at `path` with this CV's words in it: (what could not be put there, in words, by how many characters it is longer than before)"""
    xml, ls = opened(path)
    where = find(path, facts)
    edits, gone, not_put, grown = [], [], [], []
    left = collections.Counter(x.parent for x in ls)                 # a cell or a box keeps at least one paragraph, or Word finds the file broken

    def say(at, words):
        """the paragraph (and its copy) says this; its own bullet sign and its habit of a full stop stay"""
        got = []
        for i in at:
            old = ls[i].text
            lead, tail = GLYPH.match(old)[0], old[len(old.rstrip()):]
            body = str(words).strip()
            if body.endswith(".") and not old.rstrip().endswith("."):
                body = body[:-1]
            e = rewrite(xml, ls[i], lead + body + tail)
            if e is None:
                return False
            got += e
        edits.extend(got)
        grown.append(len(lead + body + tail) - len(ls[at[0]].text))
        return True
    for rows, (_, title, theirs), (_, _, want) in zip(where["points"], entries(facts), entries(cv)):
        spots = sorted((at for _, at in rows), key=lambda at: at[0])
        said = {s for b in want for s in ([b] if b in theirs else nearest(b, theirs))}
        unsaid = [b for b, _ in rows if b not in said]
        extra = want[len(spots):]
        not_put += [f"{title}: \"{b}\" (the file has no place left for it)" for b in extra]
        want = want[:len(spots)]
        cut = []
        for at in reversed(spots):                                            # fewer points than places: the last ones that can go
            if len(cut) < len(spots) - len(want) and all(not ls[i].stays and (ls[i].parent[0] == "w:body" or left[ls[i].parent] > 1) for i in at):
                cut.append(at)
                gone += [(ls[i].begin, ls[i].end, b"") for i in at]
                left.subtract(ls[i].parent for i in at)
                grown.append(-len(ls[at[0]].text))
        kept = [at for at in spots if at not in cut]
        for at in kept[len(want):]:                                           # a place that cannot go: a point of theirs that this CV left out, else nothing
            words = unsaid.pop(0) if unsaid else ""
            want.append(words)
            not_put.append(f"{title}: \"{words}\" (left out, but it stays: its place in the file cannot be taken out)" if words else f"{title}: a place in the file that cannot be taken out stays empty")
        for at, words in zip(kept, want):
            if not say(at, words):
                not_put.append(f"{title}: \"{words}\" (that place in the file cannot be written in)")
    if cv.get("headline") and not (where["opening"] and say(where["opening"], cv["headline"])):
        not_put.append("the opening: the file has no paragraph for it")
    for group, at in where["skills"].items():
        have = facts["skills"][group]
        want = cv.get("skills", {}).get(group) or have
        if want == have:
            continue
        for i in at:
            a, b, between = listed(ls[i].text, have)
            e = rewrite(xml, ls[i], ls[i].text[:a] + between.join(want) + ls[i].text[b:])
            if e is None:
                not_put.append(f"{group}: that place in the file cannot be written in, it stays as it was")
            else:
                edits += e
    for a, b, text in sorted(edits + gone, reverse=True):
        xml = xml[:a] + text + xml[b:]
    expat.ParserCreate().Parse(xml, True)                                 # still well formed, or nothing is written
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(out, "w") as o:
        for i in z.infolist():
            o.writestr(i, xml if i.filename == PART else z.read(i.filename), compress_type=i.compress_type)
    return not_put, sum(grown)
