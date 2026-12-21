"""Is there a newer version of the app, and taking it.

Looked at once a day at most, and only the app's own address on GitHub is asked (nothing about the person goes out).
A folder made with git is brought up to date with `git pull` on the person's yes, and the app starts again by itself;
a folder that came as a zip is told where to download the new one. Their data is outside the app's folder
(.job-search), so an update never touches it."""
import json, os, re, shutil, subprocess, time, urllib.request

from . import VERSION, core as C, log

REPO = "dashzinho/job-search"
SEEN = C.data("update.json")
DAY = 24 * 3600


def git(*args, wait=60):
    return subprocess.run(["git", *args], cwd=C.ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=wait,
                          creationflags=0x08000000 if os.name == "nt" else 0)


def by_git():
    return os.path.isdir(os.path.join(C.ROOT, ".git")) and bool(shutil.which("git"))


def number(text):
    m = re.search(r'VERSION\s*=\s*"([\d.]+)"', text or "")
    return m.group(1) if m else ""


def newer(a, b):
    """is version a newer than b?"""
    t = lambda v: tuple(int(x) for x in v.split(".") if x.isdigit())
    return bool(a) and t(a) > t(b)


def look():
    """what is out there, asked now: {"version", "behind"}"""
    if by_git():
        r = git("fetch", "--quiet", "origin")
        if r.returncode:
            raise C.Refused("GitHub could not be reached: " + (r.stderr.strip()[-200:] or "no answer"))
        behind = git("rev-list", "--count", "HEAD..@{u}").stdout.strip()
        return {"version": number(git("show", "@{u}:app/__init__.py").stdout), "behind": int(behind) if behind.isdigit() else 0}
    req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/main/app/__init__.py", headers={"User-Agent": "job-search"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return {"version": number(r.read(4000).decode("utf-8", "replace")), "behind": None}


def check(now=False):
    """{"version", "new", "how", "say"}: from what was seen today, or asked now"""
    seen = C.rj(SEEN, {})
    if now or time.time() - float(seen.get("at") or 0) > DAY:
        try:
            seen = {**look(), "at": int(time.time())}
        except Exception as ex:
            if now:
                raise C.Refused(str(ex)) if not isinstance(ex, C.Refused) else ex
            log.caught("update check")
            seen = {**seen, "at": int(time.time())}        # offline: asked again tomorrow, not every minute
        C.wj(SEEN, seen)
    return state(seen)


def state(seen=None):
    seen = C.rj(SEEN, {}) if seen is None else seen
    new = newer(seen.get("version"), VERSION) or bool(seen.get("behind"))
    how = "git" if by_git() else "download"
    return {"version": VERSION, "out": seen.get("version") or "", "new": new, "how": how, "download": f"https://github.com/{REPO}/archive/refs/heads/main.zip",
            "say": (f"Version {seen.get('version') or 'newer'} is out (this is {VERSION})." if new else f"This is the newest version ({VERSION}).")}


def take():
    """git pull, the packages it may need now, then the app starts again (the page reloads by itself)"""
    if not by_git():
        raise C.Refused("this copy came as a zip: download the new one and put it in place of this folder (your data is elsewhere and stays)")
    changed = [l for l in git("status", "--porcelain", "--untracked-files=no").stdout.splitlines() if l.strip()]
    if changed:
        raise C.Refused(f"files of the app were changed here ({len(changed)}): an update would mix with them. Ask your agent to sort it out")
    r = git("pull", "--ff-only", "--quiet", wait=120)
    if r.returncode:
        raise C.Refused("the update could not be taken: " + (r.stderr.strip()[-200:] or "git said no"))
    own = os.path.join(C.ROOT, ".venv", "Scripts", "python.exe")
    if os.path.isfile(own):
        subprocess.run([own, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", os.path.join(C.ROOT, "requirements.txt")], capture_output=True, timeout=600,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    C.wj(SEEN, {"at": 0})
    return {"updated": True, "say": "Updated. The app starts again; this page comes back by itself in a few seconds."}
