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

    def test_western_text_keeps_the_built_in_fonts(self):
        self.assertEqual(render.Look({}, "André Müller, Genève").font, "Helvetica")


if __name__ == "__main__":
    unittest.main()
