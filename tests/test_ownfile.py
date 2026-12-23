"""python -m unittest tests.test_ownfile      a Word file of theirs as their CV: only the words of a tailored CV change in it.

The files are made here, in the shapes Word and LibreOffice write: bullets of a list and typed ones, cells, a text box
with the second copy Word keeps for old programs, a word cut over several runs, a field filled in from elsewhere."""
import copy, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from types import SimpleNamespace as NS
from xml.sax.saxutils import escape

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import core as C, ownfile as O, server as S, writer as W      # noqa: E402

FACTS = {"name": "Robin Example", "location": "Bern, Switzerland", "phone": "+41 79 555 01 02", "email": "robin@example.org", "interests": {},
         "experience": [{"employer": "Northwind Foods", "place": "Bern", "period": "2021 - present", "roles": [{"title": "Supply Planner", "period": "2021 - present", "bullets": [
             "Planned the monthly supply of 40 products for three warehouses in SAP.", "Built an Excel model for safety stock that cut rush orders by 18%.", "Ran the weekly meeting between sales & production."]}]},
             {"employer": "Contoso Logistics", "place": "Zürich", "period": "2018 - 2021", "roles": [{"title": "Junior Analyst", "period": "2018 - 2021", "bullets": [
                 "Reported transport costs for 12 carriers every month.", "Automated the cost report with Python, saving two days a month."]}]}],
         "education": [{"title": "BSc Business Administration", "period": "2015 - 2018", "bullets": []}], "skills": {"Tools": ["SAP", "Excel", "Python"], "Languages": ["German (native)", "English (C1)"]}}
OPENING = "Supply planner with six years in food and logistics, at home in SAP and Excel, who likes to turn a messy process into a calm one."
CV = {"headline": "I plan supply in SAP and build the models behind it in Excel, and I would like to do that for a team that feeds a region.",
      "roles": {"Supply Planner": ["Built an Excel model for safety stock that cut rush orders by 18%.", "Planned the monthly supply of 40 products in SAP."]}, "skills": {"Tools": ["Excel", "SAP"]}}
P1, P2 = FACTS["experience"][0]["roles"][0]["bullets"], FACTS["experience"][1]["roles"][0]["bullets"]
NS_ = " ".join(f'xmlns:{k}="{v}"' for k, v in {"mc": "http://schemas.openxmlformats.org/markup-compatibility/2006", "v": "urn:schemas-microsoft-com:vml", "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                                              "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"}.items())
LIST = "<w:numPr><w:ilvl w:val=\"0\"/><w:numId w:val=\"1\"/></w:numPr>"


def p(text, ppr=""):
    return f'<w:p><w:pPr>{ppr}</w:pPr><w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def split(text, ppr=""):
    """a word cut over runs, and a look that changes on the way"""
    runs = "".join(f"<w:r><w:rPr>{look}</w:rPr><w:t>{escape(t)}</w:t></w:r>" for t, look in ((text[:3], ""), (text[3:11], "<w:b/>"), (text[11:], "")))
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>".replace("<w:t> ", '<w:t xml:space="preserve"> ').replace(" </w:t>", "&#32;</w:t>")


def typed(text):
    return f'<w:p><w:r><w:t>•</w:t><w:tab/><w:t>{escape(text.rstrip("."))}</w:t></w:r></w:p>'


def box(inner):
    return f'<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wps:txbx><w:txbxContent>{inner}</w:txbxContent></wps:txbx></w:drawing></mc:Choice><mc:Fallback><w:pict><v:textbox><w:txbxContent>{inner}</w:txbxContent></v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>'


def table(*cells):
    return "<w:tbl><w:tr>" + "".join(f"<w:tc><w:tcPr/>{c}</w:tc>" for c in cells) + "</w:tr></w:tbl>"


def bound(text):
    return f'<w:sdt><w:sdtPr><w:dataBinding w:xpath="/x"/></w:sdtPr><w:sdtContent>{p(text)}</w:sdtContent></w:sdt>'


def made(body, name="cv.docx"):
    os.makedirs(C.prof("materials"), exist_ok=True)
    path = C.prof(os.path.join("materials", name))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS_}><w:body>{body}<w:sectPr/></w:body></w:document>')
        z.writestr("word/media/photo.png", b"\x89PNG not a real one")
    return path


def file_of(point, opening=p(OPENING), tools="Tools: SAP, Excel, Python"):
    return p("Robin Example") + p("robin@example.org") + opening + p("Supply Planner, Northwind Foods") + "".join(map(point, P1)) + p("Junior Analyst, Contoso Logistics") + "".join(map(point, P2)) + p(tools) + p("Hobby: rowing")


SHAPES = {"a list": file_of(lambda b: p(b, LIST)), "typed bullets": file_of(typed), "words cut over runs": file_of(split, split(OPENING)),
          "cells": p("Robin Example") + table(p(OPENING) + p("Tools: SAP | Excel | Python"), "".join(p(b) for b in P1 + P2)) + p("Hobby: rowing"),
          "boxes": box(p(OPENING)) + box("".join(p(b, LIST) for b in P1)) + "".join(p(b) for b in P2) + p("Tools: SAP, Excel, Python") + p("Hobby: rowing")}


def said(path):
    with zipfile.ZipFile(path) as z:
        return [(x.text, x.spare) for x in O.lines(z.read(O.PART)) if x.text.strip()]


class OwnFile(unittest.TestCase):
    def setUp(self):
        C.wj(C.prof("facts.json"), FACTS)
        C.wj(C.LAYOUT, {"design": "classic"})
        C.wj(C.prof("criteria.json"), {"goal": "planning", "min_fit": 70, "folder": os.path.join(C.HOME, "applications")})
        self.out = os.path.join(tempfile.mkdtemp(prefix="jobs-test-"), "out.docx")

    def tearDown(self):
        for path in (C.LEDGER, C.LEDGER + "-wal", C.LEDGER + "-shm", C.LAYOUT):                      # the next tests start without them
            if os.path.isfile(path):
                os.remove(path)

    def write(self, body, cv=CV):
        path = made(body)
        data, problems = C.check_cv(cv, FACTS)
        self.assertEqual(problems, [])
        return path, O.write(path, self.out, FACTS, data)

    def test_nothing_to_say_changes_nothing(self):
        for name, body in SHAPES.items():
            path, (not_put, longer) = self.write(body, {})
            with zipfile.ZipFile(path) as a, zipfile.ZipFile(self.out) as b:
                self.assertEqual([(n, a.read(n)) for n in a.namelist()], [(n, b.read(n)) for n in b.namelist()], name)
            self.assertEqual((not_put, longer), ([], 0), name)

    def test_only_their_words_change_and_in_their_places(self):
        for name, body in SHAPES.items():
            path, (not_put, longer) = self.write(body)
            self.assertEqual(not_put, [], name)
            self.assertLess(longer, 0, name)
            now = [t.lstrip("• ") for t, spare in said(self.out) if not spare]
            dot = "" if name == "typed bullets" else "."                                           # their own habit stays
            for words in (CV["headline"], CV["roles"]["Supply Planner"][0].rstrip(".") + dot, CV["roles"]["Supply Planner"][1].rstrip(".") + dot):
                self.assertIn(words, now, name)
            self.assertLess(now.index(CV["roles"]["Supply Planner"][0].rstrip(".") + dot), now.index(CV["roles"]["Supply Planner"][1].rstrip(".") + dot), name)      # in the order of the CV
            self.assertFalse([t for t in now if "weekly meeting" in t or "three warehouses" in t or t == OPENING], name)
            self.assertTrue({t for t, spare in said(self.out) if spare} <= {t for t, spare in said(self.out) if not spare}, name)      # the copy for old programs says the same
            self.assertTrue([t for t in now if t in ("Tools: Excel, SAP", "Tools: Excel | SAP")], name)
            self.assertIn("Hobby: rowing", now, name)
            with zipfile.ZipFile(path) as a, zipfile.ZipFile(self.out) as b:
                self.assertEqual(a.read("word/media/photo.png"), b.read("word/media/photo.png"))

    def test_the_look_of_what_stays_is_kept(self):
        self.write(file_of(split, split(OPENING)), {"roles": {"Supply Planner": ["Planned the monthly supply of 40 products for three warehouses.", *P1[1:]]}})
        with zipfile.ZipFile(self.out) as z:
            xml = z.read(O.PART).decode()
        self.assertIn("<w:rPr><w:b/></w:rPr><w:t>nned the</w:t>", xml)                              # the bold middle of a word, untouched
        self.assertIn("three warehouses.</w:t>", xml)

    def test_what_has_no_place_is_said(self):
        _, (not_put, _) = self.write(file_of(lambda b: p(b), opening=""))
        self.assertEqual(len(not_put), 1)
        self.assertIn("opening", not_put[0])
        _, (not_put, _) = self.write(file_of(p, opening=bound(OPENING)))                            # Word would write its own words over it again
        self.assertEqual(len(not_put), 1)
        self.assertIn(OPENING, [t for t, _ in said(self.out)])

    def test_the_last_paragraph_of_a_cell_stays(self):
        body = p(OPENING) + table(p(P1[0]), p(P1[1]), p(P1[2])) + "".join(map(p, P2)) + p("Tools: SAP, Excel, Python")
        _, (not_put, _) = self.write(body)
        with zipfile.ZipFile(self.out) as z:
            self.assertEqual(z.read(O.PART).count(b"<w:tc><w:tcPr/><w:p>"), 3)                      # no point can go: a cell without a paragraph is a broken file
        self.assertEqual([t for t, _ in said(self.out)][1:4], [*CV["roles"]["Supply Planner"], P1[2]])      # the one left out stays, not the one that was reworded
        self.assertEqual(len(not_put), 1)
        self.assertIn(P1[2], not_put[0])
        both = "Planned the monthly supply of 40 products in SAP, ran the weekly meeting between sales & production."
        _, (not_put, _) = self.write(body, {"roles": {"Supply Planner": [both, P1[1]]}})
        self.assertEqual([t for t, _ in said(self.out)][1:4], [both, P1[1], P2[0]])                  # two points made one: nothing of theirs is left to say in the third cell
        self.assertIn("empty", not_put[0])

    def test_the_same_title_at_two_employers(self):
        facts = copy.deepcopy(FACTS)
        facts["experience"][1]["roles"][0]["title"] = "Supply Planner"
        C.wj(C.prof("facts.json"), facts)
        path = made(SHAPES["a list"])
        r = C.use_own_file("cv.docx")
        self.assertEqual((r["found"], r["of"]), (5, 5))
        data, problems = C.check_cv({}, facts)
        self.assertEqual(problems, [])
        self.assertEqual(O.write(path, self.out, facts, data), ([], 0))
        self.assertEqual(said(self.out), said(path))
        data["experience"][1]["roles"][0]["bullets"] = [P2[1]]
        O.write(path, self.out, facts, data)
        now = [t for t, _ in said(self.out)]
        self.assertTrue(set(P1) <= set(now) and P2[1] in now and P2[0] not in now)

    def test_a_file_that_says_something_else_is_not_taken(self):
        made(file_of(lambda b: p(b if b == P2[0] else "Something I did years ago, in other words: " + b[:20])), "old.docx")
        with self.assertRaisesRegex(C.Refused, "does not say"):
            C.use_own_file("old.docx")
        open(C.prof(os.path.join("materials", "no.docx")), "wb").write(b"not a zip")
        self.assertRaisesRegex(C.Refused, "not a Word file", C.use_own_file, "no.docx")
        self.assertRaisesRegex(C.Refused, "Word file", C.use_own_file, "cv.pdf")
        self.assertNotIn("own_file", C.layout())

    def test_chosen_on_the_page_and_sent(self):
        made(SHAPES["a list"])
        r = S.api("POST", "/api/own-file", {}, {"name": "cv.docx"})
        self.assertEqual((r["found"], r["of"], r["opening"]), (5, 5, OPENING))
        S.api("PUT", "/api/profile/layout", {}, {"value": {"design": "compact"}})
        self.assertEqual(C.layout(), {"design": "compact", "own_file": "cv.docx"})                  # a change of the look does not take it back
        rows = C.ledger()
        e, _ = C.put(rows, "https://example.org/own", "Planner", "Fabrikam", "Bern", "test", "We plan supply.")
        e.update({"state": "fit", "fit": 80})
        C.save_ledger(rows)
        self.assertIn(f"headline at most {len(OPENING)} characters", W.brief(e))
        letter = {"language": "en", "subject": "Planner", "greeting": "Dear Fabrikam team,", "closing": "Kind regards,", "paragraphs": ["I would like to plan supply at Fabrikam. " + "I plan the monthly supply in SAP and I build models in Excel. " * 4,
                  "I keep the plan simple so that people can use it. " * 5, "I would be glad to meet you and talk about how you plan today. " * 4]}
        folder = tempfile.mkdtemp(prefix="jobs-test-")
        args = NS(id=e["id"], cv=os.path.join(folder, "cv.json"), letter=os.path.join(folder, "letter.json"))
        C.wj(args.letter, letter)
        C.wj(args.cv, {**CV, "roles": {}, "headline": CV["headline"] + " I like to work with people who plan, and I like a plan that people use."})
        r = C.cmd_tailor(args)
        self.assertEqual(r["ok"], False, r)
        self.assertIn("longer than the words it replaces", r["refused"][0])
        C.wj(args.cv, CV)
        r = C.cmd_tailor(args)
        self.assertEqual(r.get("state"), "ready", r)
        self.assertTrue(r["cv"].endswith(".docx"))
        self.assertIn(CV["headline"], [t for t, _ in said(r["cv"])])
        self.assertEqual(r["not_printed"], ["Supply Planner: 1 of 3 points"])
        before = {k: Path(r[k]).read_bytes() for k in ("cv", "letter")}
        C.wj(args.cv, {**CV, "roles": {}, "headline": CV["headline"] + " I like to work with people who plan, and I like a plan that people use."})
        C.wj(args.letter, {**letter, "subject": "Planner at Fabrikam"})
        self.assertFalse(C.cmd_tailor(args)["ok"])
        self.assertEqual({k: Path(r[k]).read_bytes() for k in ("cv", "letter")}, before)                # a new version that is refused leaves the ones that were ready
        C.wj(args.cv, CV)
        files = C.cmd_apply(NS(id=e["id"], confirm="", ask=False))["files"]
        self.assertTrue(files["cv"].endswith(".docx") and files["cv_pdf"].endswith(".pdf") and os.path.isfile(files["cv_pdf"]))
        os.remove(C.prof(os.path.join("materials", "cv.docx")))
        self.assertRaisesRegex(C.Refused, "no longer among", C.cmd_tailor, args)
        S.api("POST", "/api/own-file", {}, {"name": ""})
        self.assertTrue(C.cmd_tailor(args)["cv"].endswith(".pdf"))
        self.assertNotIn("cv_pdf", C.find(e["id"])[1])


if __name__ == "__main__":
    unittest.main()
