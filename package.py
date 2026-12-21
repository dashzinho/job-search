"""Writes dist/job-search.zip: the app to give to someone else, with nothing of yours in it.

    python package.py [words that must not appear anywhere in the package ...]

A person's data lives outside this folder (~/.job-search), so it cannot go in. The words are a second check: give your name, your employer, your e-mail and the like, and
the package is not written if one of them is found in any file."""
import os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = "job-search"
KEEP = ["jobs.py", "start.py", "start.bat", "LICENSE", "README.md", "SKILL.md", "AGENTS.md", "CLAUDE.md", "requirements.txt", ".gitignore", "package.py", "app", "tests"]
SKIP_DIRS = {"__pycache__", "data", "dist", ".git"}

files = []
for k in KEEP:
    full = os.path.join(HERE, k)
    if os.path.isfile(full):
        files.append(k)
    for top, dirs, names in os.walk(full):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        files += [os.path.relpath(os.path.join(top, n), HERE) for n in names if not n.endswith(".pyc")]

bad = []
for rel in files:
    t = open(os.path.join(HERE, rel), encoding="utf-8", errors="replace").read()
    if rel.replace("\\", "/") == "app/profile.example/facts.json" and '"name": ""' not in t:
        bad.append(rel + ": the example facts are not empty")
    bad += [f"{rel}: contains {w!r}" for w in sys.argv[1:] if w.lower() in t.lower()]
if bad:
    sys.exit("NOT PACKAGED: " + "; ".join(bad))

os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
out = os.path.join(HERE, "dist", TOP + ".zip")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in sorted(files):
        z.write(os.path.join(HERE, rel), TOP + "/" + rel.replace("\\", "/"))
print(f"packaged {len(files)} files: {out}")
