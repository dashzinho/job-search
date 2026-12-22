"""Draws a CV and a motivation letter as PDFs, from data.

    render.py JOB.json      {"cv": {...}, "cv_out": "x.pdf", "letter": {...}, "letter_out": "y.pdf", "layout": {...}}
                            -> prints {"cv_pages": 1, "letter_pages": 1}

How they look is the person's `layout` (profile layout.json), every part optional:
    design     "timeline" (shaded section bands, a dotted line down the roles), "classic" (serif, centred name, ruled
               sections, dates on the right) or "compact" (sans, coloured section titles, dates on the right)
    accent     a colour, "#005599"
    sections   which sections, in which order: ["experience", "education", "skills", "interests"]
    titles     what each section is called: {"experience": "PROFESSIONAL EXPERIENCE"}
    headline   false leaves the opening sentences out
    pages      2 lets the CV run to a second page (a letter is always one)
    paper      "letter" instead of A4
    letter     {"subject": false, "date": false} leave those lines out

Needs reportlab (jobs.py runs this with a Python that has it). It only draws: what may be said is decided, and checked
against the person's facts, in core.py."""
import json, os, re, sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import CondPageBreak, Flowable, HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

L_MARGIN = R_MARGIN = 40
S_AFTER_HEADER, S_AFTER_HR, S_BETWEEN_SECTIONS, S_AFTER_SECTION_HEADER, S_BETWEEN_ITEMS = 5, 4, 8, 3, 2
SECTIONS = ["experience", "education", "skills", "interests"]
WORDS = {       # what the app itself prints on a CV, in the language the CV is written in
    "fr": {"experience": "EXPÉRIENCE PROFESSIONNELLE", "education": "FORMATION", "skills": "COMPÉTENCES", "interests": "CENTRES D'INTÉRÊT", "Domains": "Domaines", "Tools": "Outils", "Languages": "Langues"},
    "de": {"experience": "BERUFSERFAHRUNG", "education": "AUSBILDUNG", "skills": "KENNTNISSE", "interests": "INTERESSEN", "Domains": "Fachgebiete", "Tools": "Werkzeuge", "Languages": "Sprachen"},
    "pt": {"experience": "EXPERIÊNCIA PROFISSIONAL", "education": "FORMAÇÃO", "skills": "COMPETÊNCIAS", "interests": "INTERESSES", "Domains": "Áreas", "Tools": "Ferramentas", "Languages": "Idiomas"},
    "es": {"experience": "EXPERIENCIA PROFESIONAL", "education": "FORMACIÓN", "skills": "COMPETENCIAS", "interests": "INTERESES", "Domains": "Áreas", "Tools": "Herramientas", "Languages": "Idiomas"},
    "it": {"experience": "ESPERIENZA PROFESSIONALE", "education": "FORMAZIONE", "skills": "COMPETENZE", "interests": "INTERESSI", "Domains": "Aree", "Tools": "Strumenti", "Languages": "Lingue"}}
DESIGNS = {
    "timeline": {"font": "sans", "name": "left", "section": "band", "roles": "timeline"},
    "classic": {"font": "serif", "name": "center", "section": "rule", "roles": "plain"},
    "compact": {"font": "sans", "name": "left", "section": "colour", "roles": "plain"},
}
FONTS = {"sans": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"), "serif": ("Times-Roman", "Times-Bold", "Times-Italic")}
# The fonts above are built into every PDF reader but only know Western European letters: a Ł, a č, an ő, Greek or
# Cyrillic would be printed as a black square. When a text needs more, a font of the computer that has those letters
# is put into the PDF instead: (regular, bold, italic), the first family found.
WIDE = {"sans": [("arial.ttf", "arialbd.ttf", "ariali.ttf"), ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf"),
                 ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf"), ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf")],
        "serif": [("times.ttf", "timesbd.ttf", "timesi.ttf"), ("Times New Roman.ttf", "Times New Roman Bold.ttf", "Times New Roman Italic.ttf"),
                  ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf", "LiberationSerif-Italic.ttf"), ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif-Italic.ttf")]}
FONT_DIRS = [os.path.join(os.environ.get("WINDIR") or r"C:\Windows", "Fonts"), os.path.expanduser(r"~\AppData\Local\Microsoft\Windows\Fonts"),
             "/System/Library/Fonts/Supplemental", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"), "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
_wide = {}


def western(text):
    try:
        str(text).encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def wide(kind):
    """a font family of this computer that has more than Western European letters, put into the PDF: (regular, bold, italic, the letters it has) or None"""
    if kind in _wide:
        return _wide[kind]
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    found = {}
    for top in FONT_DIRS:
        if os.path.isdir(top):
            for root, _, names in os.walk(top):
                for n in names:
                    found.setdefault(n.lower(), os.path.join(root, n))
    _wide[kind] = None
    for i, family in enumerate(WIDE[kind]):
        if all(f.lower() in found for f in family):
            try:
                names = [f"Wide-{kind}-{i}-{j}" for j in range(3)]
                fonts = [TTFont(n, found[f.lower()]) for n, f in zip(names, family)]
                for f in fonts:
                    pdfmetrics.registerFont(f)
                pdfmetrics.registerFontFamily(names[0], normal=names[0], bold=names[1], italic=names[2], boldItalic=names[1])
                _wide[kind] = (*names, set(fonts[0].face.charToGlyph))
                break
            except Exception:
                continue
    return _wide[kind]


MISSING = set()        # letters asked for in this run that no font here could print


class Look:
    """the layout made concrete: fonts, colours, which sections"""

    def __init__(self, layout, text=""):
        layout = layout if isinstance(layout, dict) else {}
        self.design = DESIGNS.get(layout.get("design")) or DESIGNS["timeline"]
        self.font, self.bold, self.italic = FONTS[self.design["font"]]
        self.missing = ""                                # letters of the text that no font here can print
        if not western(text):
            w = wide(self.design["font"])
            if w:
                self.font, self.bold, self.italic = w[:3]
                self.missing = "".join(sorted({ch for ch in text if ord(ch) > 0x7f and ord(ch) not in w[3] and not ch.isspace()}))[:40]
            else:
                self.missing = "".join(sorted({ch for ch in text if not western(ch)}))[:40]
        accent = layout.get("accent") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(layout.get("accent") or "")) else "#005599"
        self.accent_hex = accent
        self.accent = colors.HexColor(accent)
        r, g, b = self.accent.red, self.accent.green, self.accent.blue
        self.dark = colors.Color(r * 0.6, g * 0.6, b * 0.6)
        self.light = colors.Color(1 - (1 - r) * 0.1, 1 - (1 - g) * 0.1, 1 - (1 - b) * 0.1)
        want = [s for s in layout.get("sections") or SECTIONS if s in SECTIONS]
        self.sections = list(dict.fromkeys(want)) or SECTIONS
        titles = layout.get("titles") if isinstance(layout.get("titles"), dict) else {}
        self.given = {s for s in SECTIONS if titles.get(s)}
        self.titles = {s: str(titles.get(s) or s.upper())[:40] for s in SECTIONS}
        self.headline = layout.get("headline") is not False
        self.page = LETTER if layout.get("paper") == "letter" else A4
        self.width = self.page[0] - L_MARGIN - R_MARGIN
        self.two_pages = layout.get("pages") == 2
        letter = layout.get("letter") if isinstance(layout.get("letter"), dict) else {}
        self.letter_subject, self.letter_date = letter.get("subject") is not False, letter.get("date") is not False
        big = 1.06 if self.design["font"] == "serif" else 1          # Times runs smaller than Helvetica at the same size
        st = getSampleStyleSheet()
        add = lambda name, **k: st.add(ParagraphStyle(name=name, **{"fontName": self.font, **k}))
        add("Header", fontSize=15 * big, leading=17 * big, spaceAfter=3, fontName=self.bold, textColor=self.dark, alignment=TA_CENTER if self.design["name"] == "center" else 0)
        add("Contact", fontSize=8.3 * big, leading=10.5 * big, textColor=colors.grey, alignment=TA_CENTER if self.design["name"] == "center" else 0)
        add("BodySmall", fontSize=9 * big, leading=11.5 * big, alignment=TA_JUSTIFY)
        add("Small", fontSize=8.3 * big, leading=10.5 * big, textColor=colors.grey)
        add("SmallRight", fontSize=8.3 * big, leading=12 * big, textColor=colors.grey, alignment=TA_RIGHT)
        add("JobTitle", fontSize=10 * big, leading=12 * big, fontName=self.bold)
        add("RoleTitle", fontSize=9.3 * big, leading=12 * big, fontName=self.bold)
        add("RoleBullet", fontSize=9 * big, leading=11.5 * big, alignment=TA_JUSTIFY)
        add("Bullet2", fontSize=9 * big, leading=11.5 * big, alignment=TA_JUSTIFY, leftIndent=10, firstLineIndent=-8)
        add("SectionRule", fontSize=10 * big, leading=12 * big, fontName=self.bold, textColor=colors.black)
        add("SectionColour", fontSize=10 * big, leading=12 * big, fontName=self.bold, textColor=self.accent)
        add("Letter", fontSize=10.5 * big, leading=15 * big, alignment=TA_JUSTIFY, spaceAfter=9)
        add("LetterPlain", fontSize=10.5 * big, leading=14 * big)
        add("LetterSubject", fontSize=10.5 * big, leading=14 * big, fontName=self.bold, spaceAfter=10)
        self.st = st


class Band(Flowable):
    def __init__(self, text, w, look):
        super().__init__(); self.text, self.w, self.look = text, w, look

    def wrap(self, aw, ah):
        return (self.w, 18)

    def draw(self):
        c = self.canv
        c.setFillColor(self.look.light); c.rect(0, 0, self.w, 14, stroke=0, fill=1)
        c.setFillColor(self.look.accent); c.rect(0, 0, 3, 14, stroke=0, fill=1)
        c.setFont(self.look.bold, 10); c.drawString(9, 4, self.text)


class TimelineRoles(Flowable):
    DOT_X, DOT_R, TEXT_LEFT, ROW_GAP = 6, 3.5, 20, 8

    def __init__(self, roles, w, look):
        super().__init__(); self.roles, self.w, self.look, self.layout, self.total = roles, w, look, [], 0

    def wrap(self, aw, ah):
        ps = self.look.st
        self.w, tw, self.layout = aw, aw - self.TEXT_LEFT, []
        for r in self.roles:
            paras = [Paragraph(f"<b>{r['title']}</b>", ps["RoleTitle"]), Paragraph(r["period"], ps["Small"])] + [Paragraph(f"• {b}", ps["RoleBullet"]) for b in r["bullets"]]
            hs = [p.wrap(tw, 9999)[1] for p in paras]
            self.layout.append((paras, hs, sum(hs) + 2))
        self.total = sum(x[2] for x in self.layout) + self.ROW_GAP * (len(self.layout) - 1)
        return (aw, self.total)

    def split(self, aw, ah):
        """between two roles, when the page ends here"""
        self.wrap(aw, ah)
        n, room = 0, ah
        while n < len(self.roles) and room >= self.layout[n][2]:
            room -= self.layout[n][2] + self.ROW_GAP
            n += 1
        return [TimelineRoles(rs, self.w, self.look) for rs in (self.roles[:n], self.roles[n:])] if n else []

    def draw(self):
        c, y, dots = self.canv, self.total, []
        for i, (paras, hs, bh) in enumerate(self.layout):
            y -= (self.ROW_GAP if i else 0) + 2
            dots.append(y - hs[0] / 2)
            py = y
            for p, h in zip(paras, hs):
                p.drawOn(c, self.TEXT_LEFT, py - h); py -= h
            y -= bh - 2
        c.setStrokeColor(colors.HexColor("#BBBBBB")); c.setLineWidth(1.5)
        for a, b in zip(dots, dots[1:]):
            c.line(self.DOT_X, a - self.DOT_R - 4, self.DOT_X, b + self.DOT_R + 4)
        c.setFillColor(self.look.accent); c.setStrokeColor(colors.white); c.setLineWidth(1)
        for d in dots:
            c.circle(self.DOT_X, d, self.DOT_R, stroke=1, fill=1)


def link(url, look):
    url = re.sub(r"^https?://", "", str(url).strip()).rstrip("/")
    return f'<a href="https://{escape(url)}" color="{look.accent_hex}">{escape(url)}</a>'


def header(d, look):
    st = look.st
    bits = [escape(d[k]) for k in ("location", "phone", "email") if d.get(k)] + [link(d[k], look) for k in ("linkedin", "github") if d.get(k)]
    return [Paragraph(escape(d.get("name") or ""), st["Header"]), Paragraph(" | ".join(bits), st["Contact"]), Spacer(1, S_AFTER_HEADER),
            HRFlowable(width="100%", thickness=1, color=look.accent), Spacer(1, S_AFTER_HR)]


def together(look):
    """on a CV of two pages, a heading is not left alone at the foot of the first"""
    return [CondPageBreak(75)] if look.two_pages else []


def section(title, look):
    kind = look.design["section"]
    if kind == "band":
        return together(look) + [Band(title, look.width, look), Spacer(1, S_AFTER_SECTION_HEADER)]
    return together(look) + [Paragraph(escape(title), look.st["SectionRule" if kind == "rule" else "SectionColour"]), Spacer(1, 1.5),
            HRFlowable(width="100%", thickness=0.6, color=colors.black if kind == "rule" else look.accent), Spacer(1, S_AFTER_SECTION_HEADER + 1)]


def esc_roles(roles):
    return [{"title": escape(r["title"]), "period": escape(r["period"]), "bullets": [escape(b) for b in r.get("bullets", [])]} for r in roles]


def two(left, right, look, left_style="RoleTitle"):
    """a title on the left, dates on the right, on one line"""
    t = Table([[Paragraph(left, look.st[left_style]), Paragraph(right, look.st["SmallRight"])]], colWidths=[(look.width - 12) * 0.74, (look.width - 12) * 0.26])      # 12: the page frame pads every paragraph by 6 on each side
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def roles(rs, look):
    rs = esc_roles(rs)
    if look.design["roles"] == "timeline":
        return [TimelineRoles(rs, look.width, look)]
    out = []
    for i, r in enumerate(rs):
        out += [Spacer(1, 4)] * bool(i) + [two(f"<b>{r['title']}</b>", r["period"], look)] + [Paragraph(f"• {b}", look.st["Bullet2"]) for b in r["bullets"]]
    return out


def build(out, elements, look, title="", author=""):
    doc = SimpleDocTemplate(out, pagesize=look.page, leftMargin=L_MARGIN, rightMargin=R_MARGIN, topMargin=24, bottomMargin=18,
                            title=title or "Document", author=author or "", subject=title or "", creator="")       # what a reader shows in its title bar, and a hiring system in its list
    doc.build(elements)
    return doc.page


def words(x):
    """every word of a document's data, to see which letters it needs"""
    if isinstance(x, dict):
        return " ".join(words(v) for v in x.values())
    if isinstance(x, (list, tuple)):
        return " ".join(words(v) for v in x)
    return "" if x is None else str(x)


def cv(d, out, layout=None):
    own = WORDS.get(d.get("language") or "", {})
    look = Look(layout, words(d) + words(own))
    st = look.st
    MISSING.update(look.missing)
    for s in SECTIONS:
        if s not in look.given and own.get(s):
            look.titles[s] = own[s]
    e = header(d, look)
    if d.get("headline") and look.headline:
        e += [Paragraph(escape(d["headline"]), st["BodySmall"]), Spacer(1, S_BETWEEN_SECTIONS)]
    for s in look.sections:
        if s == "experience" and d.get("experience"):
            e += section(look.titles[s], look)
            for x in d["experience"]:
                if len(x["roles"]) == 1 and (x["roles"][0].get("period") or "") == (x.get("period") or ""):
                    x = {**x, "period": ""}            # one role with the employer's own dates: said once, under the role
                where = " | ".join(v for v in (x.get("place"), x.get("period")) if v)
                e += together(look)
                if look.design["roles"] == "timeline":
                    e += [Paragraph(escape(x["employer"]), st["JobTitle"]), Spacer(1, S_BETWEEN_ITEMS), Paragraph(escape(where), st["Small"]), Spacer(1, S_AFTER_SECTION_HEADER)]
                else:
                    e += [two(escape(x["employer"]) + (f' <font size="8.3" color="grey">· {escape(x["place"])}</font>' if x.get("place") else ""), escape(x.get("period") or ""), look, "JobTitle"), Spacer(1, 2)]
                e += roles(x["roles"], look) + [Spacer(1, S_BETWEEN_SECTIONS)]
        elif s == "education" and d.get("education"):
            e += section(look.titles[s], look) + roles(d["education"], look) + [Spacer(1, S_BETWEEN_SECTIONS)]
        elif s == "skills" and any(d.get("skills", {}).values()):
            e += section(look.titles[s], look)
            for k, v in d["skills"].items():
                if not v:
                    continue
                e += [Paragraph(f"<b>{escape(own.get(k, k))}:</b> {escape(', '.join(v))}", st["BodySmall"]), Spacer(1, S_BETWEEN_ITEMS)]
            e += [Spacer(1, S_BETWEEN_SECTIONS - S_BETWEEN_ITEMS)]
        elif s == "interests" and d.get("interests"):
            e += section(look.titles[s], look)
            for k, v in d["interests"].items():
                said = str(v).strip().lower().startswith(str(k).strip().lower())        # "Hiking: Hiking in the Alps" says it twice
                e += [Paragraph(escape(v) if said else f"<b>{escape(k)}:</b> {escape(v)}", st["BodySmall"]), Spacer(1, S_BETWEEN_ITEMS)]
            e += [Spacer(1, S_BETWEEN_SECTIONS - S_BETWEEN_ITEMS)]
    for s in d.get("sections") or []:                  # their own, after the others
        e += section(s["title"].upper()[:60], look) + [Paragraph(f"• {escape(x)}", st["Bullet2"]) for x in s["items"]] + [Spacer(1, S_BETWEEN_SECTIONS)]
    return build(out, e, look, f"{d.get('name') or ''} - CV".strip(" -"), d.get("name") or "")


def letter(d, out, layout=None):
    look = Look(layout, words(d))
    st = look.st
    MISSING.update(look.missing)
    e = header(d, look) + [Spacer(1, 14)]
    for line in d.get("to", []):
        e.append(Paragraph(escape(line), st["LetterPlain"]))
    if look.letter_date and d.get("date"):
        e += [Spacer(1, 10), Paragraph(escape(d["date"]), st["LetterPlain"])]
    e.append(Spacer(1, 16))
    if look.letter_subject and d.get("subject"):
        e.append(Paragraph(escape(d["subject"]), st["LetterSubject"]))
    e.append(Paragraph(escape(d["greeting"]), st["Letter"]))
    e += [Paragraph(escape(p), st["Letter"]) for p in d["paragraphs"]]
    e += [Spacer(1, 4), Paragraph(escape(d["closing"]), st["LetterPlain"]), Spacer(1, 22), Paragraph(escape(d.get("name") or ""), st["LetterPlain"])]
    return build(out, e, look, " - ".join(x for x in (d.get("name"), d.get("subject")) if x), d.get("name") or "")


if __name__ == "__main__":
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    res = {}
    if job.get("cv"):
        res["cv_pages"] = cv(job["cv"], job["cv_out"], job.get("layout"))
    if job.get("letter"):
        res["letter_pages"] = letter(job["letter"], job["letter_out"], job.get("layout"))
    if MISSING:
        res["missing"] = "".join(sorted(MISSING))
    print(json.dumps(res))
