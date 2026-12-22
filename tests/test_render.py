"""The PDFs: letters outside Western European print, the file says whose it is, nothing empty is drawn."""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
try:
    import render, pypdf
except ImportError:
    render = None

CV = {"name": "Łukasz Čapek", "location": "Kraków", "email": "someone@example.org",
      "experience": [{"employer": "Szpital Świętej Anny", "place": "Kraków", "period": "2019 – now",
                      "roles": [{"title": "Nurse", "period": "2019 – now", "bullets": ["Cared for patients"]}]}],
      "education": [{"title": "Bachelor of Nursing", "period": "2013 – 2016", "bullets": []}],
      "skills": {"Domains": [], "Languages": ["Polish (native)"]}, "interests": {}}


@unittest.skipUnless(render, "needs reportlab and pypdf")
class Pdf(unittest.TestCase):
    def draw(self, design):
        out = os.path.join(tempfile.mkdtemp(), "cv.pdf")
        self.assertEqual(render.cv(CV, out, {"design": design}), 1)
        return pypdf.PdfReader(out)

    def test_names_print_in_every_design(self):
        if not render.wide("sans") or not render.wide("serif"):
            self.skipTest("no font with these letters on this computer")
        for design in render.DESIGNS:
            text = self.draw(design).pages[0].extract_text()
            self.assertIn("Łukasz Čapek", text, design)
            self.assertIn("Świętej", text, design)
        self.assertFalse(render.MISSING)

    def test_the_file_says_whose_it_is(self):
        meta = self.draw("timeline").metadata
        self.assertEqual(meta.get("/Author"), "Łukasz Čapek")
        self.assertIn("CV", meta.get("/Title"))

    def test_an_empty_group_is_not_drawn(self):
        text = self.draw("compact").pages[0].extract_text()
        self.assertNotIn("Domains", text)
        self.assertIn("Languages", text)

    def test_a_section_of_their_own_is_drawn_in_every_design(self):
        more = {**CV, "github": "https://github.com/someone", "sections": [{"title": "Certifications", "items": ["First aid <2024>", "Wound care"]}]}
        for design in render.DESIGNS:
            out = os.path.join(tempfile.mkdtemp(), "cv.pdf")
            render.cv(more, out, {"design": design})
            text = pypdf.PdfReader(out).pages[0].extract_text()
            for said in ("CERTIFICATIONS", "First aid <2024>", "Wound care", "github.com/someone"):
                self.assertIn(said, text, design)

    def test_two_pages_and_the_paper(self):
        role = lambda n: {"title": f"Role {n}", "period": "2019", "bullets": ["Cared for patients on a ward, day and night, with a team of nurses and doctors. " * 2] * 4}
        long = {**CV, "experience": [{"employer": "Clinic", "place": "Bern", "period": "2010 - 2019", "roles": [role(n) for n in range(8)]}]}
        for design in render.DESIGNS:
            out = os.path.join(tempfile.mkdtemp(), "cv.pdf")
            self.assertEqual(render.cv(long, out, {"design": design, "pages": 2, "paper": "letter"}), 2, design)
            pdf = pypdf.PdfReader(out)
            self.assertEqual([round(x) for x in pdf.pages[0].mediabox[2:]], [612, 792])
            first, second = (p.extract_text() for p in pdf.pages)
            self.assertTrue("Role 0" in first and "Role 4" in first and "Role 7" in second, design)       # the roles are shared out, not pushed whole to the next page
        self.assertEqual([round(x) for x in self.draw("classic").pages[0].mediabox[2:]], [595, 842])

    def test_western_text_keeps_the_built_in_fonts(self):
        self.assertEqual(render.Look({}, "André Müller, Genève").font, "Helvetica")


if __name__ == "__main__":
    unittest.main()
