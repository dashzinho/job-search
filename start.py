"""Starts the app, and the first time sets it up.

    python start.py            (or double-click start.bat)

The first time, it makes a private Python for the app in its own folder (.venv) and puts the four packages it uses
in it: drawing the PDFs, reading a PDF you give it, the Excel export, filling in forms in your Chrome or Edge. Nothing
else on the computer is changed; deleting this folder removes all of it (your own data is in .job-search in your
user folder). After that it only starts the app.

    --check      say what is there and what is missing, change nothing
    --no-open    start it without opening the browser"""
import os, subprocess, sys, venv

HERE = os.path.dirname(os.path.abspath(__file__))
OWN = os.path.join(HERE, ".venv")
PY = os.path.join(OWN, "Scripts", "python.exe") if os.name == "nt" else os.path.join(OWN, "bin", "python")
NEED = {"reportlab": "draws the CV and the letter", "openpyxl": "the Excel export", "pypdf": "reads a CV you give it as PDF", "playwright": "fills in application forms in your Chrome or Edge"}


def say(text):
    print(text, flush=True)


def has(exe, module):
    return subprocess.run([exe, "-c", "import " + module], capture_output=True).returncode == 0


def missing(exe):
    return [m for m in NEED if not has(exe, m)]


def make():
    say("First start: making a private Python for the app in this folder (a minute or two, once).")
    try:
        venv.EnvBuilder(with_pip=True, clear=os.path.isdir(OWN)).create(OWN)
    except Exception as ex:
        sys.exit("Could not make it: " + str(ex))


def fill(exe, what):
    say("Putting in: " + ", ".join(f"{m} ({NEED[m]})" for m in what))
    r = subprocess.run([exe, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", os.path.join(HERE, "requirements.txt")])
    if r.returncode:
        sys.exit("That did not work: is this computer online? Start again to try once more.")


def main(argv):
    if sys.version_info < (3, 10):
        sys.exit("The app needs Python 3.10 or newer; this one is " + sys.version.split()[0] + ". Get it from https://www.python.org/downloads/")
    if "--check" in argv:
        exe = PY if os.path.isfile(PY) else sys.executable
        gone = missing(exe)
        say(f"Python {sys.version.split()[0]}; the app's own: {'yes' if os.path.isfile(PY) else 'not made yet'}; missing: {', '.join(gone) or 'nothing'}.")
        return
    if not os.path.isfile(PY) or subprocess.run([PY, "-c", "import sys"], capture_output=True).returncode:
        make()
    gone = missing(PY)
    if gone:
        fill(PY, gone)
    sys.exit(subprocess.run([PY, os.path.join(HERE, "jobs.py"), "app"] + [a for a in argv if a == "--no-open"]).returncode)


if __name__ == "__main__":
    main(sys.argv[1:])
