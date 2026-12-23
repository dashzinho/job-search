# For a coding agent working in this folder (Claude Code, Codex, ...)

This folder is an app for one person's job search. They are probably not a programmer: do the technical part for
them, say what you do in plain words, and ask before you install anything.

## "Set this up" (the first time on this computer)

1. Python 3.10 or newer must be there: `python --version` (or `python3`). Missing: tell them and offer to install it
   the usual way for their system (winget, brew, apt); only with their yes.
2. Ask once, then: `python start.py`. The first time it makes the app's own Python in `.venv` in this folder and puts
   the four packages of requirements.txt in it (PDFs, reading a PDF, Excel, filling in forms); nothing else on the
   computer changes. Then it starts the app and opens it (http://127.0.0.1:8770). `start.bat` is the same to
   double-click; offer to put a shortcut to it on their desktop.
3. A newer version is shown on the page; `python jobs.py version --now` asks now. Taking it is their yes (a button).
4. Tell them to answer the questions on the page: it sets itself up by talking with them and reads any CV or letter
   they drop into it. They would rather talk to you: `python jobs.py setup` lists what is open; ask the same
   things and write their answers where it says (`SKILL.md`).
5. The app needs an AI for its words. It takes `claude` or `codex` by itself when one is installed and signed in;
   anything else (a key, a model on this computer) they choose on the page under Profile, The AI. A key is theirs to
   paste there: never ask for it in the chat, never type it. `python jobs.py ai test` says whether it answers.
6. When the page says they are set up, read `SKILL.md` and offer the first search. Job sites the app marked "read
   in your browser" are yours to read (`python jobs.py board list`, then `board read NAME` for each): that needs a
   browser tool; say so if you have none.

## Every other time

When they ask about jobs, applications, their CV or a motivation letter, read `SKILL.md` first and follow it: it
says which command does what and what is never yours to decide (their facts, their answers, their yes before
anything is sent, their passwords).

Everything of theirs is in `.job-search` in their user folder (`jobs.py setup` prints where), outside this folder. Do not copy any of it anywhere else, and do not commit it.

Changing the app itself: the code is in `app/`, the tests run with `python tests/run.py` (a minute; `--real-pace` fills the forms at a person's speed, as `python -m unittest discover tests` and GitHub do).

How it is laid out. Each file says at its top what it is for; a file uses only those above it in this list.
- `posting.py` what a posting is: every field it may have. A new field is added there first.
- `store.py` the postings on disk. Read, change, save: only what you changed is written, so two programs can work at once.
- `log.py` what went wrong, in `.job-search/logs/app.log`. An `except` that lets the app go on calls `log.caught(...)`.
- `base.py` where their data is and how it is read; then `postings.py` (coming in, being judged), `checks.py` (nothing
  invented), `search.py`, `feeds/` (the job boards built in: one file each, picked by the person's country), `boards.py` (their own sites), `ownfile.py` (their own Word file as the CV), `documents.py`, `applying.py`, `tracking.py`, `page.py`.
- `core.py` the front door to all of these (`core.find`, `core.cmd_search`, ...) and the command line.
- `ai.py` the only file that knows which AI is asked, and how. A new one is a row in `PROVIDERS`; everything else calls `ai.ask`.
- `static/` the page: `index.html` loads the scripts of `static/js/` in order (one shared scope, no build step); `base.js` has the small tools and keeps what is typed, `posting.js` a posting and its next step wherever it is shown, `main.js` starts it.
- `work.py` everything done in the background. Start nothing long in a thread of your own.
- On top: `writer.py`, `flow.py`, `assist.py`, `interview.py`, `sources.py` (what a model is asked), `autopilot.py` with
  `formfill.py` (forms, in a browser), `rounds.py` (one posting's whole way, once a day), `autostart.py`, and `server.py` with `static/` (the page).
