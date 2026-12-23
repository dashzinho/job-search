"""Job search: python jobs.py <command> [args]. Every command prints one line of JSON. (`python jobs.py serve` opens the app.)

The path of one posting:  new -> fit | skipped -> ready (CV and letter written, checked, drawn) -> applied | needs_him

  facts                          what is true about him (profile facts.json): the only source for a CV or a letter
  criteria                       what he is looking for (profile criteria.json)
  answers [set KEY "value"]      what forms ask again and again; only he gives these; `answers` lists the missing ones
  add --url U --title T --company C --location L [--source S] [--text-file F]
                                 a posting found somewhere; refused at once when it is plainly not for him
  search [--region rest] [--source efc|jobs.ch] [--query Q] [--days N]
                                 eFinancialCareers read whole for his country, jobs.ch / jobup.ch search by search; adds what is new
  next                           the next posting to judge, with its text
  judge ID --scores k=N,k=N --why ".." [--out "reason"]   a score 0-10 on each dimension of the criteria's rubric; the fit is computed; below min_fit it is skipped
  rejudge                        the criteria changed: judged postings go back to be judged again
  board list | add NAME --url U | read NAME | sift NAME --file F | take NAME --file F | learn NAME --file F | remove NAME
                                 job sites of their own: a saved search address each, read by fetch or in their browser by learnt notes
  setup                          the profile of the person this works for (facts, criteria, answers, projects, style): what is still to ask
  style                          his own rules for a CV and a letter
  tailor ID --cv cv.json --letter letter.json
                                 checks both against his facts (nothing invented), draws the PDFs into his folder
  show ID | list [--state S] | status | page
  apply [ID] [--ask | --confirm X]   everything needed to apply to one posting, the notes on its site, and whether the last
                                 button may be pressed (his standing rule, or his yes to this one)
  applied ID --proof ".." | needs-him ID --why ".." [--at URL] | decline ID [--why ".."] (he said no: -> skipped) | failed ID --why ".." | question ID "the form's question"
  stage ID [--stage replied|interview|offer|closed] [--event ".."] [--note ".."] [--when DAY] [--outcome ".."]     what happened after it was sent
  allow rule [--a-day N] [--until YYYY-MM-DD] | allow status | allow stop     the standing rule, by his spoken yes only
  site HOST | learn HOST --file notes.md      what was learnt about a careers site (or an ATS family: workday, greenhouse...)
  account HOST --login L [--company C]        an account made for him there (never its password)
  book                           exports "Job applications.xlsx" to his folder (the app shows the same, live: python jobs.py app)

This file sends nothing itself: the form is filled in his Chrome by you, under the rules `apply` gives.

What a tailored CV may do: choose, order and reword what facts.json says. What it may not: a new employer, title,
date, degree, number, tool or name. `tailor` refuses a text with any of those and says which words."""
import argparse, datetime as dt, json, sys

# Every part of the app reaches the others' functions through here (core.find, core.cmd_search, ...): each lives in the module named.
from . import store
from .base import (DIR, ROOT, HOME, data, LEDGER, STATES, HOST, rj, _mend, obj, JSON_AGAIN, wj, save_profile, PROFILE, prof, facts, criteria, ANSWERS, PROJECTS,
    LAYOUT, layout, ledger, save_ledger, Refused, fold, short, find, python_with, PLAIN, slug, BOARDS, BOARD_NOTES)
from .postings import (plainly_not, is_firm, sweep, key_of, FIRM_WORDS, firm, bare, same_title, twin_of, put, cmd_add, JUDGE_KEYS, rubric, fit_of, cmd_next,
    reads_linkedin, cmd_judge, cmd_rejudge)
from .checks import (STOP, COMMON_CAPS, corpus_of, TELL, MONTHS, LETTER_WORD, language_of, date_in, GERMAN, german, special_tokens, supported,
    unsupported, words, title_words, names_target, NOT_THEIRS, claimed, check_cv, check_letter)
from .search import (UA, feed, feed_text, plain, keep_new, PROGRESS, progress)
from .feeds import (cmd_search)
from .boards import (slug_of, board_of, board_notes, postings_in, links_in, posting_of, LINKS_A_READ, in_reach, site_postings, take_in, cmd_board)
from .documents import (own_file, use_own_file, cmd_tailor, beside_facts, preview, jobs_folder, documents_folder, documents)
from .applying import (RULE, ACCOUNTS, SITES, FAMILIES, gate, host_of, family_of, notes_of, rule_now, rule_here, cmd_allow, RULES_OF_THE_FORM,
    cmd_apply, to_copy, close, cmd_applied, mark_applied, restore, cmd_needs_him, cmd_decline, cmd_failed, cmd_question, cmd_learn, cmd_site, cmd_account, OPEN_FITS,
    regions, region_of, NO_ACCOUNT, ACCOUNT, how_of, open_fits, book, cmd_book, cmd_show, cmd_style, cmd_setup)
from .tracking import (STAGES, OUTCOMES, stage_of, history_of, waiting_days, follow_up_due, day_of, cmd_stage, cmd_list, counts, cmd_status,
    answers_now, cmd_answers)
from .page import (PAGE, PAGE_ROWS, cmd_page)


def main(entry=""):
    for stream in (sys.stdout, sys.stderr):                  # names and letters have accents; a Windows console does not by itself
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="jobs.py")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("facts"); sub.add_parser("criteria"); sub.add_parser("next"); sub.add_parser("status"); sub.add_parser("page")
    p = sub.add_parser("answers"); p.add_argument("what", nargs="?", default="show"); p.add_argument("key", nargs="?"); p.add_argument("value", nargs="*")
    p.add_argument("--for", dest="posting", default="", help="set-question: an answer for this one posting's form only")
    p = sub.add_parser("add")
    for k in ("--url", "--title", "--company", "--location", "--source", "--text-file"):
        p.add_argument(k, default="")
    p = sub.add_parser("judge"); p.add_argument("id"); p.add_argument("--fit", type=int, default=None); p.add_argument("--scores", default=""); p.add_argument("--out", default=""); p.add_argument("--why", required=True)
    p = sub.add_parser("rejudge"); p.add_argument("--above", type=int, default=55, help="also the ones passed over by a judgement at this fit or more")
    sub.add_parser("setup"); sub.add_parser("style")
    p = sub.add_parser("board"); p.add_argument("what", choices=["list", "add", "read", "sift", "take", "learn", "remove"]); p.add_argument("name", nargs="?", default="")
    p.add_argument("--url", default=""); p.add_argument("--file", default="")
    p = sub.add_parser("tailor"); p.add_argument("id"); p.add_argument("--cv", required=True); p.add_argument("--letter", required=True)
    p = sub.add_parser("search"); p.add_argument("--query", default=""); p.add_argument("--region", default="", help="rest = the places of search_places_rest instead of search_places")
    p.add_argument("--source", default="", help="one board alone, by its name (python jobs.py boards); default every board that is on"); p.add_argument("--days", type=int, default=0)
    p = sub.add_parser("show"); p.add_argument("id")
    p = sub.add_parser("allow"); p.add_argument("what", choices=["rule", "status", "stop", "accounts", "answers"]); p.add_argument("--off", action="store_true"); p.add_argument("--a-day", type=int, default=3); p.add_argument("--until", default=""); p.add_argument("--confirm", default="")
    p = sub.add_parser("apply"); p.add_argument("id", nargs="?", default=""); p.add_argument("--ask", action="store_true"); p.add_argument("--confirm", default="")
    p = sub.add_parser("applied"); p.add_argument("id"); p.add_argument("--proof", required=True)
    p = sub.add_parser("needs-him"); p.add_argument("id"); p.add_argument("--why", required=True); p.add_argument("--at", default="")
    p = sub.add_parser("decline"); p.add_argument("id"); p.add_argument("--why", default="")
    p = sub.add_parser("failed"); p.add_argument("id"); p.add_argument("--why", required=True)
    p = sub.add_parser("question"); p.add_argument("id"); p.add_argument("text")
    p = sub.add_parser("learn"); p.add_argument("site"); p.add_argument("--file", required=True)
    p = sub.add_parser("site"); p.add_argument("site")
    p = sub.add_parser("account"); p.add_argument("site"); p.add_argument("--company", default=""); p.add_argument("--login", required=True); p.add_argument("--password-kept", default="")
    p.add_argument("--made-by", default="the agent filled the form, he set the password"); p.add_argument("--verified", action="store_true"); p.add_argument("--sign-in", default="")
    sub.add_parser("book")
    p = sub.add_parser("stage"); p.add_argument("id"); p.add_argument("--stage", default="", help="applied, replied, interview, offer, closed"); p.add_argument("--event", default="", help='something that happened without a new stage, e.g. "followed up"')
    p.add_argument("--note", default=""); p.add_argument("--when", default="", help="the day of an interview"); p.add_argument("--outcome", default="", help="for closed: rejected, withdrawn, no answer, accepted")
    p = sub.add_parser("list"); p.add_argument("--state", default=""); p.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    try:
        if a.cmd == "facts":
            res = {k: v for k, v in facts().items() if k != "_"}
        elif a.cmd == "criteria":
            res = {k: v for k, v in criteria().items() if k != "_"}
        elif a.cmd == "add" and not (a.title and a.company):
            raise Refused("a posting needs at least --title and --company")
        elif a.cmd in ("search", "add", "next", "judge", "tailor", "show", "list", "status", "answers", "page",
                       "allow", "apply", "applied", "needs-him", "decline", "failed", "question", "learn", "site", "account", "book", "rejudge", "setup", "style", "board", "stage"):
            res = globals()["cmd_" + a.cmd.replace("-", "_")](a)
        else:
            res = {"commands": [x.rstrip() for part in (entry.split("\n\n")[1:2] + __doc__.split("\n\n")[2:3]) for x in part.splitlines()]}
        print(json.dumps({"ok": res.pop("ok", True), **res}, ensure_ascii=False))
    except OSError as e:
        print(json.dumps({"ok": False, "error": f"there is no file {e.filename}" if isinstance(e, FileNotFoundError) and e.filename else str(e)}, ensure_ascii=False))
        sys.exit(1)
    except Exception as e:
        if type(e).__name__ not in ("Refused", "AppError"):
            raise
        print(json.dumps({"ok": False, "error": str(e), **({"hint": e.hint} if getattr(e, "hint", "") else {})}, ensure_ascii=False))
        sys.exit(1)
