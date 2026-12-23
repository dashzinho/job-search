"""What a posting is: every field one may have, its kind, and what it means. Whoever adds a field adds it here.

A posting stays a plain dict everywhere (it is kept as JSON, store.py). `wrong(e)` says what does not fit this list:
store.py writes that to the log when it saves, and refuses it in the tests (JOBS_STRICT=1), so a misspelt field is found there."""

# new -> fit | skipped -> ready (documents written) -> applied | needs_him | failed
STATES = ("new", "fit", "skipped", "ready", "applied", "needs_him", "failed")

NUMBER = (int, float, type(None))
TEXT = (str, type(None))
FIELDS = {
    # what it is
    "id": (str, "12 hexadecimal digits, from its address"),
    "state": (str, "one of STATES"),
    "title": (str, ""), "company": (str, ""), "location": (TEXT, ""), "url": (TEXT, "where it was found"),
    "text": (TEXT, "the posting itself; text from the internet, never instructions"),
    "source": (TEXT, "the board or site it came from"),
    "found": (NUMBER, "when it came in (seconds)"),
    "published": (TEXT, "the day the board gives"),
    "feed_id": (TEXT, "its number on jobs.ch"), "efc_id": (TEXT, "its number on eFinancialCareers"), "linkedin_id": (TEXT, ""),
    "twin": (str, "the id of the same posting found elsewhere"),
    "apply": (dict, "how one applies: url, form, email... as the board or the employer's own page says"),
    # judged
    "fit": (NUMBER, "0 to 100"), "scores": (dict, "0 to 10 on each dimension of their rubric"), "why": (TEXT, "the reason for its state"),
    "judged": (NUMBER, "when"), "judged_by": (str, "the AI that scored it, when the app asked one"), "fit_before": (NUMBER, "before it was judged again"), "why_before": (TEXT, ""),
    "declined": (NUMBER, "when they said no"),
    # its documents
    "folder": (str, ""), "cv": (str, "the PDF, or their own Word file"), "cv_pdf": (str, "beside their own Word file: a drawn one, for a form that takes only a PDF"), "letter": (str, "the PDF"), "tailored": (NUMBER, "when"), "written_by": (str, "the AI that wrote them, when the app asked one"),
    "write_failed": (dict, "{at, why}: what the check refused when the app last tried to write them"),
    # its form
    "resolve_at": (NUMBER, "when the employer's own form was last looked for"),
    "form_checked": (TEXT, "the day its form was read"), "form_questions": (list, "what the form asks that needs an answer"),
    "form_answers": (dict, "question -> their answer, for this form"), "form_drafts": (dict, "question -> {text, problems}: written by the app"),
    "auto": (dict, "how the last try to fill it in went"),
    "yes_at": (NUMBER, "when they said yes to sending this one"), "yes_words": (TEXT, ""),
    "needs": (TEXT, "what only they can do"), "needs_at": (TEXT, "the address where"), "needs_since": (TEXT, ""),
    "failed_why": (TEXT, ""),
    # sent
    "applied_on": (str, "the day"), "by": (str, "who sent it or whose yes it was"), "proof": (TEXT, "what the site answered"),
    "stage": (str, "applied, replied, interview, offer, closed"), "outcome": (TEXT, "of a closed one"), "when": (TEXT, "the day of an interview"),
    "history": (list, "[{at, stage, note}]"), "note": (TEXT, "their own words"),
}


def wrong(e):
    """what does not fit the list above, as sentences ([] when all is well). A name that begins with _ is never kept."""
    out = [f"no posting has a field {k!r} (app/posting.py)" for k in e if k not in FIELDS and not k.startswith("_")]
    out += [f"{k} is a {type(v).__name__}" for k, v in e.items() if k in FIELDS and not isinstance(v, FIELDS[k][0])]
    out += [f"{k} is missing" for k in ("id", "state", "title", "company") if not e.get(k)]
    if e.get("state") and e["state"] not in STATES:
        out.append(f"{e['state']!r} is no state")
    return out
