"""How well the check tells what is true of a person from what is not, on invented people in three languages (claims.py)."""
import os, sys, tempfile, unittest

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
from app import core as C, essays      # noqa: E402
from claims import PEOPLE, said      # noqa: E402


def problems(lang, kind, role, text):
    p = PEOPLE[lang]
    C.wj(C.prof("facts.json"), p["facts"])
    C.wj(C.PROJECTS, p["projects"])
    if kind == "s":
        return essays.check(p["before"] + " " + text, p["posting"])
    if kind == "h":
        return C.check_cv({"headline": text}, p["facts"], p["posting"])[1]
    return C.check_cv({"roles": {role: [text]}}, p["facts"])[1]


class Claims(unittest.TestCase):
    def test_true_and_false(self):
        rows = [(lang, kind, true, text, problems(lang, kind, role, text)) for lang, kind, role, true, text in said()]
        missed = [r for r in rows if not r[2] and not r[4]]
        wronged = [r for r in rows if r[2] and r[4]]
        false, true = sum(not r[2] for r in rows), sum(r[2] for r in rows)
        told = f"{len(missed)} of {false} untrue ones pass:\n" + "\n".join(f"  {r[0]} {r[1]} {r[3]}" for r in missed) + f"\n{len(wronged)} of {true} true ones are refused:\n" + "\n".join(f"  {r[0]} {r[1]} {r[3]}  {r[4]}" for r in wronged)
        if __name__ == "__main__":
            print(told)
        self.assertGreaterEqual(len(rows), 150)
        self.assertLessEqual(len(missed) / false, 0.1, told)
        self.assertLessEqual(len(wronged) / true, 0.05, told)


NURSE = {"name": "Camille Exemple", "experience": [
    {"employer": "Clinique des Tilleuls", "place": "Lyon", "period": "2020 - 2026", "roles": [{"title": "Infirmière", "period": "2020 - 2026", "bullets": [
        "Prise en charge de 14 patients en chirurgie orthopédique.", "Réalisation des pansements complexes et surveillance post-opératoire."]}]},
    {"employer": "Hôpital Saint-Aubin", "place": "Bron", "period": "2016 - 2020", "roles": [{"title": "Infirmière", "period": "2016 - 2020", "bullets": [
        "Soins en médecine interne dans un service de 28 lits, de nuit.", "Administration des traitements selon les protocoles."]}]}]}


class TheSameJobElsewhere(unittest.TestCase):
    """most people look for the job they have, at another employer of the same kind"""

    def points(self, *given):
        cv, problems = C.check_cv({"roles": {"Infirmière": list(given)}}, NURSE)
        return [x["roles"][0]["bullets"] for x in cv["experience"]], problems

    def test_a_title_held_at_two_employers(self):
        first, second = (x["roles"][0]["bullets"] for x in NURSE["experience"])
        new = "Surveillance post-opératoire et réalisation des pansements complexes."
        self.assertEqual(self.points(new, first[0]), ([[new, first[0]], second], []))                       # the other one keeps its own
        self.assertEqual(self.points(second[1], first[0], "Soins de nuit en médecine interne, 28 lits."), ([[first[0]], [second[1], "Soins de nuit en médecine interne, 28 lits."]], []))
        self.assertIn("30", self.points("Soins en médecine interne dans un service de 30 lits, de nuit.")[1][0])

    def test_two_jobs_that_say_nearly_the_same(self):
        facts = {"experience": [{"employer": n, "place": "", "period": "", "roles": [{"title": "Plumber", "period": "", "bullets": [b]}]}
                                for n, b in (("Irwell Ltd", "Fitted bathrooms in 40 homes a year."), ("Medlock Ltd", "Fitted kitchens and bathrooms in 25 homes a year."))]}
        cv, problems = C.check_cv({"roles": {"Plumber": ["Fitted bathrooms in 25 homes a year."]}}, facts)
        self.assertEqual(([x["roles"][0]["bullets"][0] for x in cv["experience"]], problems), (["Fitted bathrooms in 40 homes a year.", "Fitted bathrooms in 25 homes a year."], []))
        self.assertEqual(C.check_cv({"roles": {"Plumber": None}}, facts)[1], [])

    def headline(self, text, title, company, facts=NURSE):
        return C.check_cv({"headline": text}, facts, {"title": title, "company": company})[1]

    def test_the_opening_may_name_the_job_and_the_employer_applied_to(self):
        self.assertEqual(self.headline("Je serais heureuse de travailler comme infirmière à la Clinique du Parc.", "Infirmière de jour", "Clinique du Parc"), [])
        self.assertEqual(self.headline("Je serais heureuse de travailler dans une clinique, au Centre du Lac.", "Infirmière de jour", "Centre du Lac"), [])
        plumber = {"experience": [{"employer": "Irwell Heating Ltd", "place": "Salford", "period": "2019 - 2026", "roles": [{"title": "Plumber", "period": "2019 - 2026", "bullets": ["Fit bathrooms."]}]}]}
        self.assertEqual(self.headline("I would be glad to work as a plumber at Bridgewater.", "Plumber (domestic)", "Bridgewater", plumber), [])
        self.assertIn("Irwell", self.headline("At Irwell I learnt what I would bring to Bridgewater.", "Plumber", "Bridgewater", plumber)[0])
        self.assertIn("Plumber", self.headline("I am a plumber and would be glad to join Bridgewater.", "Site Manager", "Bridgewater", plumber)[0])
        other = {"experience": [{"employer": "Завод", "place": "", "period": "", "roles": [{"title": "Сантехник", "period": "", "bullets": ["Ремонт."]}]}]}
        self.assertIn("Сантехник", self.headline("Сантехник, glad to join Bridgewater.", "Site Manager", "Bridgewater", other)[0])          # a title in other letters is still theirs
        self.assertIn("Tilleuls", self.headline("À la Clinique des Tilleuls, je soigne des patients comme ceux du Centre du Lac.", "Infirmière", "Centre du Lac")[0])

    def test_the_opening_never_names_their_own_employer_or_title(self):
        for employer, title, company, target, said in (("adidas AG", "Clerk", "Bridgewater", "Planner", "At adidas I built reports"), ("Siemens Energy", "Clerk", "Siemens", "Planner", "At Siemens Energy I built reports"),
                                                       ("Amazon Web Services", "Clerk", "On", "Planner", "At Amazon I built reports"), ("Irwell", "Data Analyst", "Bridgewater", "Analyst", "I am a data analyst")):
            facts = {"experience": [{"employer": employer, "place": "", "period": "", "roles": [{"title": title, "period": "", "bullets": ["Built reports."]}]}]}
            problems = self.headline(f"{said} and would be glad to work as {target.lower()} at {company}.", target, company, facts)
            self.assertIn("names his job title or employer", " ".join(problems), employer)


if __name__ == "__main__":
    unittest.main()
