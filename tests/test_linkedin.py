"""python -m unittest tests.test_linkedin      reading LinkedIn is the person's own choice, off until they make it"""
import os, shutil, sys, tempfile, unittest
from types import SimpleNamespace as NS

os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")      # an empty JOBS_HOME too: never their own data
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import autopilot as P, core as C, linkedin as L, server as S      # noqa: E402

PLAN = NS(query="", force=True)


class Reading(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(C.PROFILE, ignore_errors=True)
        if os.path.exists(L.LAST):
            os.remove(L.LAST)

    def test_off_for_somebody_new_until_they_switch_it_on(self):
        C.cmd_setup(None)
        for run in (lambda: L.cmd_plan(PLAN), lambda: L.cmd_script(None)):
            with self.assertRaisesRegex(C.Refused, "restrict"):
                run()
        self.assertNotIn("tell_them", C.cmd_status(None))
        S.api("PUT", "/api/profile/criteria", {}, {"value": {"goal": "planning", "auto": {"linkedin": True}}})       # not by saving a profile
        self.assertRaises(C.Refused, L.cmd_plan, PLAN)
        S.api("POST", "/api/autopilot/alone", {}, {"what": "linkedin", "value": True})
        self.assertTrue(L.cmd_plan(PLAN)["steps"])
        self.assertTrue(P.alone()["linkedin"])

    def test_a_profile_from_before_keeps_it_and_is_told_once(self):
        os.makedirs(C.PROFILE, exist_ok=True)
        C.wj(C.prof("criteria.json"), {"goal": "planning", "searches": ["planner"]})
        self.assertIn("LinkedIn", C.cmd_status(None)["tell_them"])
        self.assertNotIn("tell_them", C.cmd_status(None))
        self.assertTrue(L.cmd_plan(PLAN)["searches"])
        self.assertNotIn("tell_them", C.cmd_status(None))
        self.assertEqual(C.criteria(), {"goal": "planning", "searches": ["planner"]})                                # nothing decided for them
        S.api("POST", "/api/autopilot/alone", {}, {"what": "linkedin", "value": False})
        self.assertRaises(C.Refused, L.cmd_plan, PLAN)


if __name__ == "__main__":
    unittest.main()
