"""python -m unittest tests.test_update      a newer version: seen, told, taken. Against a git folder made for the test,
never this one, and never GitHub."""
import os, shutil, subprocess, sys, tempfile, unittest

HOME = os.environ.get("JOBS_HOME") or tempfile.mkdtemp(prefix="jobs-test-")
os.environ["JOBS_STRICT"] = "1"
os.environ["JOBS_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import VERSION, core as C, update as U      # noqa: E402


def git(where, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=where, check=True, capture_output=True)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Update(unittest.TestCase):
    def setUp(self):
        self.root, self.top = C.ROOT, tempfile.mkdtemp()
        self.origin, self.here = os.path.join(self.top, "origin.git"), os.path.join(self.top, "here")
        git(self.top, "init", "-q", "--bare", "-b", "main", self.origin)
        git(self.top, "clone", "-q", self.origin, self.here)
        self.write(self.here, VERSION)
        git(self.here, "push", "-q", "origin", "HEAD:main")
        git(self.here, "branch", "-q", "--set-upstream-to=origin/main")
        C.ROOT = self.here
        if os.path.exists(U.SEEN):
            os.remove(U.SEEN)

    def tearDown(self):
        C.ROOT = self.root
        shutil.rmtree(self.top, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))        # git keeps its files read-only

    def write(self, where, version, note="x"):
        os.makedirs(os.path.join(where, "app"), exist_ok=True)
        with open(os.path.join(where, "app", "__init__.py"), "w") as f:
            f.write(f'VERSION = "{version}"\n')
        with open(os.path.join(where, "note.txt"), "w") as f:
            f.write(note)
        git(where, "add", "-A")
        git(where, "commit", "-q", "-m", version)

    def release(self, version):
        other = os.path.join(self.top, "other")
        if not os.path.isdir(other):
            git(self.top, "clone", "-q", self.origin, other)
        git(other, "pull", "-q")
        self.write(other, version, version)
        git(other, "push", "-q", "origin", "HEAD:main")

    def test_versions(self):
        self.assertTrue(U.newer("1.10.0", "1.9.3"))
        self.assertFalse(U.newer("0.9.0", "0.9.0"))
        self.assertFalse(U.newer("", "0.9.0"))

    def test_seen_told_taken(self):
        self.assertFalse(U.check(now=True)["new"])
        self.release("9.0.0")
        self.assertFalse(U.check()["new"])                         # asked once a day, not each time
        s = U.check(now=True)
        self.assertEqual((s["new"], s["out"], s["how"]), (True, "9.0.0", "git"))
        with open(os.path.join(self.here, "note.txt"), "w") as f:
            f.write("changed by hand")
        self.assertRaisesRegex(C.Refused, "changed", U.take)        # nothing of theirs is mixed into an update
        git(self.here, "checkout", "-q", "--", "note.txt")
        self.assertTrue(U.take()["updated"])
        with open(os.path.join(self.here, "app", "__init__.py")) as f:
            self.assertIn("9.0.0", f.read())

    def test_a_copy_from_a_zip_is_sent_to_download(self):
        os.rename(os.path.join(self.here, ".git"), os.path.join(self.here, "was-git"))
        self.assertEqual(U.state()["how"], "download")
        self.assertRaisesRegex(C.Refused, "zip", U.take)


if __name__ == "__main__":
    unittest.main()
