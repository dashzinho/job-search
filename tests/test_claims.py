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


if __name__ == "__main__":
    unittest.main()
