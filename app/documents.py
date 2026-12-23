"""A tailored CV and letter checked, drawn as PDF, and the folder they are kept in."""
import datetime as dt, json, os, shutil, subprocess, tempfile, time

from .base import (DIR, HOME, LAYOUT, Refused, criteria, data, facts, find, layout, prof, python_with, rj, save_ledger, save_profile, slug, wj)
from .feeds import (code)
from .checks import (CONTACT, LETTER_WORD, check_cv, check_letter, fewer, left_out, nearest)
from . import ownfile


def look_of():
    """their layout; when they chose no paper, that of the country they look in"""
    return {"paper": "letter" if code(criteria()) in ("US", "CA") else "a4", **layout()}


def own_file():
    """the Word file of theirs that a CV is written into: its path, or '' when they chose one of the designs"""
    name = layout().get("own_file")
    if not name:
        return ""
    path = prof(os.path.join("materials", name))
    if not os.path.isfile(path):
        raise Refused(f"{name}, the file your CV is written into, is no longer among your documents: add it again, or choose a design (Profile, Your CV and letter)")
    return path


def use_own_file(name):
    """their choice: this document of theirs is their CV from now on, with only the words changed ('' = the designs again)"""
    lay = {k: v for k, v in layout().items() if k != "own_file"}
    if not name:
        save_profile(LAYOUT, lay)
        return {"own_file": None, "say": "Your CV is drawn in the design you chose."}
    name = os.path.basename(str(name))
    if not name.lower().endswith(".docx"):
        raise Refused("only a Word file (.docx) can be used as it is. From a PDF: open it in Word or LibreOffice, save it as .docx, see that it still looks right, and add that file")
    path = prof(os.path.join("materials", name))
    if not os.path.isfile(path):
        raise Refused("that file is not among your documents")
    f = facts()
    where = ownfile.find(path, f)
    roles = [(len(bullets), len(rows)) for (kind, _, bullets), rows in zip(ownfile.entries(f), where["points"]) if kind == "experience"]
    has, found = sum(n for n, _ in roles), sum(n for _, n in roles)
    if not found or any(n and not there for n, there in roles) or found < 0.8 * has:
        raise Refused(f"that file does not say what your profile says: {found} of {has} points were found in it. Missing, for example: " + "; ".join(where["not_there"][:3]) + ". Make the two agree (word for word), then choose it again")
    save_profile(LAYOUT, {**lay, "own_file": name})
    return {"own_file": name, "opening": ownfile.opening(path, f), "found": found, "of": has, "not_there": where["not_there"],
            "say": f"Your CV is {name} from now on: {found} of {has} points found in it. For each posting they are reworded or left out in their places; everything else stays as it is."}


def cmd_tailor(a):
    rows, e = find(a.id)
    if e["state"] not in ("fit", "ready", "needs_him"):
        raise Refused(f"that posting is {e['state']}: only one judged a fit gets a CV and a letter")
    f, own = facts(), own_file()
    cv_in, letter_in = rj(a.cv, None), rj(a.letter, None)
    if not isinstance(cv_in, dict) or not isinstance(letter_in, dict):
        raise Refused("--cv and --letter are JSON files (see SKILL.md for their shape)")
    cv_data, p1 = check_cv(cv_in, f, e)
    letter_data, p2 = check_letter(letter_in, f, e)
    if p1 + p2:
        return {"ok": False, "id": e["id"], "refused": p1 + p2, "next": "fix exactly these and run tailor again; the facts are in facts.json and nothing else may be said"}
    folder = os.path.join(jobs_folder(), f"{dt.date.today():%Y-%m-%d} {slug(e['company'], 30)} {slug(e['title'], 40)}")
    who = slug(f.get("name"), 30).replace("-", "_")
    with tempfile.TemporaryDirectory(prefix="jobs-") as made:       # moved into the folder only when all of it is good: a version that is refused never replaces one that is ready
        cv_out, letter_out = os.path.join(made, f"{who}_CV.pdf"), os.path.join(made, f"{who}_{LETTER_WORD.get(letter_data.get('language'), 'Letter')}_{slug(e['company'], 24)}.pdf")
        job = os.path.join(made, "job.json")
        wj(job, {"cv": cv_data, "cv_out": cv_out, "letter": letter_data, "letter_out": letter_out, "layout": look_of()})
        r = subprocess.run([python_with("reportlab"), os.path.join(DIR, "render.py"), job], capture_output=True, text=True, encoding="utf-8", timeout=120)
        try:
            pages = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            raise Refused("the PDFs could not be drawn: " + (r.stderr or r.stdout)[-300:])
        missing = pages.pop("missing", "")
        if missing:                                         # better no PDF than one with black squares in a name
            raise Refused(f"these letters cannot be printed with the fonts on this computer: {' '.join(missing)}. Install a font that has them (Arial, Liberation Sans or DejaVu Sans), or write them differently in the facts.")
        most = {"cv_pages": 99 if own else 2 if layout().get("pages") == 2 else 1, "letter_pages": 1}
        over = [k for k, v in pages.items() if v > most[k]]
        if over:
            return {"ok": False, "id": e["id"], "refused": [f"{k.split('_')[0]}: {pages[k]} pages ({'one page' if most[k] == 1 else 'two pages'} at most: cut bullets or sentences)" for k in over], "next": "shorten and run tailor again"}
        not_put, cv_pdf = [], ""
        if own:                                             # their own file is the CV; the drawn one is for a form that takes only a PDF
            cv_out, cv_pdf = cv_out[:-4] + ".docx", cv_out
            not_put, longer = ownfile.write(own, cv_out, f, cv_data)
            if longer > 0:
                return {"ok": False, "id": e["id"], "refused": [f"cv: {longer} characters longer than the words it replaces in their own file, which could run onto another page: shorten the headline or the bullets by that much"], "next": "shorten and run tailor again"}
        os.makedirs(folder, exist_ok=True)
        try:
            cv_out, letter_out, cv_pdf = (p and shutil.move(p, os.path.join(folder, os.path.basename(p))) for p in (cv_out, letter_out, cv_pdf))
        except OSError as ex:
            raise Refused(f"the new CV and letter could not be put into {folder}: close the old ones if they are open in another program, then run tailor again") from ex
    wj(os.path.join(folder, "posting.json"), {k: e.get(k) for k in ("title", "company", "location", "url", "source", "text")})
    wj(os.path.join(folder, "cv.json"), cv_in); wj(os.path.join(folder, "letter.json"), letter_in)
    e.update({"state": "ready", "folder": folder, "cv": cv_out, "letter": letter_out, "tailored": int(time.time())})
    e.pop("cv_pdf", None)
    e.pop("write_failed", None)
    if cv_pdf:
        e["cv_pdf"] = cv_pdf
    e.pop("written_by", None)
    if getattr(a, "by", ""):
        e["written_by"] = a.by
    save_ledger(rows)
    return {"id": e["id"], "state": "ready", "cv": cv_out, "letter": letter_out, "folder": folder, "not_printed": fewer(cv_data, f) + not_put if own else left_out(cv_data, f, layout()),
            "next": f"applying: jobs.py apply {e['id']} (the jobs skill, 'Applying'); `jobs.py page` shows them all"}


def beside_facts(e):
    """the CV written for a posting, beside their facts: what it says in other words than theirs, and what it leaves out"""
    cv, f = rj(os.path.join(e["folder"], "cv.json"), None) if e.get("folder") else None, facts()
    if not isinstance(cv, dict) or not f.get("experience"):
        return None
    data = check_cv(cv, f, e)[0]
    roles = [(r["title"], r["bullets"], s["bullets"]) for x, y in zip(f["experience"], data["experience"]) for r, s in zip(x["roles"], y["roles"])]
    return {"reworded": [{"role": title, "now": b, "was": nearest(b, theirs)[0]} for title, theirs, now in roles for b in now if b not in theirs],
            "not_printed": fewer(data, f) if layout().get("own_file") else left_out(data, f, layout())}


def preview(kind="cv", look=None):
    """a PDF of how their documents look, from their facts as they are: the bytes"""
    f = facts()
    if not (f.get("name") and f.get("experience")):
        raise Refused("a preview needs your facts first (your name and your experience)")
    cv_data, _ = check_cv({"headline": "Here go two sentences written for each posting: what you have done that proves you can do that role, and why you want it."}, f)
    sample = {**{k: f.get(k) for k in CONTACT}, "to": ["The company", "Its city"], "date": f"{(f.get('location') or '').split(',')[0]}, {dt.date.today():%d %B %Y}".strip(", "),
              "subject": "Application: the role", "greeting": "Dear hiring team,", "closing": "Kind regards,",
              "paragraphs": ["This is how a letter of yours is laid out. Its words are written for each posting, from your facts and your own projects only, and checked against them before anything is drawn."] * 3}
    out = os.path.join(tempfile.mkdtemp(prefix="jobs-"), "preview.pdf")
    job = out + ".json"
    wj(job, {"layout": {**look_of(), **(look or {})}, **({"cv": cv_data, "cv_out": out} if kind == "cv" else {"letter": sample, "letter_out": out})})
    r = subprocess.run([python_with("reportlab"), os.path.join(DIR, "render.py"), job], capture_output=True, text=True, encoding="utf-8", timeout=120)
    if not os.path.isfile(out):
        raise Refused("the preview could not be drawn: " + (r.stderr or r.stdout)[-300:])
    with open(out, "rb") as fh:
        data = fh.read()
    shutil.rmtree(os.path.dirname(out), ignore_errors=True)
    return data


def jobs_folder():
    """where the CVs and letters are kept: JOBS_FOLDER, else what they chose, else Documents (or, when the data lives
    somewhere of its own through JOBS_HOME, a folder inside it: a second set of data never writes into the first one's)"""
    own = os.path.join(HOME, "applications") if os.environ.get("JOBS_HOME") else "~/Documents/Job applications"
    return os.path.normpath(os.environ.get("JOBS_FOLDER") or os.path.expanduser(criteria().get("folder") or own))


def documents_folder():
    """his own documents (permit, ID, diplomas) to upload on forms: criteria.json documents_folder, relative to the jobs folder"""
    rel = criteria().get("documents_folder")
    return os.path.join(jobs_folder(), rel) if rel else None


def documents():
    """the NAMES of his documents (never their content)"""
    top = documents_folder()
    if not top or not os.path.isdir(top):
        return []
    return sorted(os.path.join(r, n) for r, _, fs in os.walk(top) for n in fs if not n.startswith(("~$", ".")))
