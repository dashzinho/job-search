# Job search

An app for one person's job search, on their own computer. You tell it who you are and what you want; it finds
postings, reads and ranks them for you, writes a CV and a motivation letter for each one worth applying to, and keeps
track of where every application stands.

It is built to be used two ways at once, on the same data:

- **by you**, in the browser. Mostly you say what you want in a sentence ("no consulting jobs", "write the CV for
  the top three", "what needs me?") and read what comes back;
- **by an AI agent** working for you (Claude Code, Codex): it can run everything through a command line and
  a local API, and adds what the app cannot do alone: read a job site that only opens in your browser, fill in
  application forms. `SKILL.md` is its manual.

Your data is kept on your computer; there is no account with us and no server of ours. What does leave it: the searches,
to the job boards; what the AI you choose is asked (your facts, your letters, the postings), to whoever runs that AI,
unless it runs on your computer; an application you send or let the app send, to that employer; and once a day a
question to GitHub whether there is a newer version.

## Start

The easy way: open this folder in Claude Code or Codex and say "set this up" (`AGENTS.md` tells it how).

By hand, on Windows: [Python](https://www.python.org/downloads/) 3.10 or newer, then this folder (`git clone
https://github.com/dashzinho/job-search`, or Code → Download ZIP and unzip it), then double-click `start.bat`. The
first start takes a minute: it gives the app its own Python inside this folder with the four small packages it uses
(the PDFs, reading a PDF, the Excel export, filling in forms), so nothing else on your computer changes. After that
it opens at http://127.0.0.1:8770 in a few seconds. On macOS and Linux: `python3 start.py` in the folder. It is used on
Windows; on Linux the tests that need no browser run, and little else has been tried there or on macOS.

When a newer version is out, Today says so: one button takes it (with git) or a link downloads it. Your data is in
`.job-search` in your user folder, never in the app's folder, so an update or deleting the folder leaves it alone.

**The thinking** (drafting your profile, scoring postings, writing, understanding a sentence) is done by an AI you
choose under Profile → The AI. It is asked one question at a time, without any tool: text in, text out.

| | What you need | Cost |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) or Codex | installed and signed in | your own Claude or ChatGPT plan; found by itself |
| Anthropic, OpenAI, OpenRouter | a key of yours | paid by use (OpenRouter has free models too) |
| [Ollama](https://ollama.com) | a model on your computer | free, nothing leaves the computer (except with its models ending in `-cloud`) |
| LM Studio, llama.cpp, vLLM, ... | the address of your server | yours; what you give it stays yours only if the server is |

A key is kept by your computer's own keychain and is never used unless you chose it. Whichever you take, what it
writes goes through the same check against your facts. Without any, everything still works by hand.

You can name a second one for when the first is out: over its limit, signed out, or not reachable. It then writes and
answers for an hour before the first is tried again; new postings wait to be scored by the first, so that the ranking
stays one ranking. If the first keeps everything on your computer, a second that would send it out is refused. Each
posting says which AI scored it and which wrote its documents.

## The first ten minutes

The app sets itself up by talking with you: it asks one thing at a time, you answer in your own words or drop your
CV into the conversation, and it shows you what it understood for you to correct and accept. (Prefer forms? Every step on
Today opens as one.) Files can be dropped at any point: a CV, letters, notes
on what you want, a job advert you liked; it reads them instead of asking. It first settles four things, then offers
to go deeper (your projects, how your letters should sound, how your CV looks, sharpening the search), one topic at
a time, each one skippable. The same conversation is there later too: on the Profile page, what you say to the assistant
is about you and comes back as a draft to accept.

1. **About you.** Drop in your CV and letters you wrote (PDF, Word, text), or type a few notes: projects you built,
   what you like doing. It drafts your profile from them; you correct it and accept. From then on, a CV or a letter
   is compared with your profile word by word: an employer, a title, a date, a number, a tool, a rank or a
   qualification that is not there is refused, also when the posting asks for it. It is a check of words, not of
   meaning: read what goes out in your name. Each point the CV words differently is shown beside your own.
2. **What you are looking for.** In your own words. It works out the searches, which titles to look at, and a
   scoring of three to five dimensions that are yours (what the work is, the sector, whether it is within reach...).
   You correct it and accept.
3. **What application forms ask.** Permit, notice period, salary: once.
4. **Where to look.** The built-in boards, and any site you already search on: paste the address of your search.

Under Profile → Your CV and letter you choose how your documents look: three designs, your colour, which sections
in which order and what they are called, and how your letters are built; whether the CV may run to two pages, and the paper (A4, or Letter where that is
used). A CV can have sections of your own besides (certifications, publications, volunteering), and whatever your
profile holds that a CV leaves out is said when it is written. If you gave it a CV, its sections and
their order were taken from yours. A preview is drawn from your facts.

Or keep your CV exactly as it is: add it as a Word file (.docx) and choose it under "Your own CV file". For each posting
only its points, its opening and its skills are reworded, put in another order or left out, in their places; every other
byte of the file stays, and the new words are never longer than the old ones. It is sent as a Word file, and a form that
takes only a PDF gets the drawn design. A PDF cannot be written into: open it in Word or LibreOffice, save it as .docx and
see that it still looks right. Open the first one or two it writes and look at them: the app cannot see a page.

## Every day

**Today** shows what is next: what waits for you, new postings to score, what is ready to send, your best fits
without documents yet, and "Find new jobs". Or just say it to the assistant, at the right of every page.

"Find new jobs" reads the boards and your own sites, passes over titles that plainly do not belong, and scores the
rest: each posting gets 0 to 10 on each of your dimensions, the fit is the weighted average out of 100, and an
exclusion of yours passes a posting over whatever its scores. "Write CV and letter" takes a minute or two.

**Jobs** has them all: the list, and beside it the posting that is open, with the one thing to do next at its top. The
list can be narrowed by what a posting waits for (to decide, a question of its form, a step of yours, a form not read
yet, ready to send, apply yourself), by place, on a map, or by words. The arrow keys, or j and k, go through it.

Applying is yours: open the posting, send the two PDFs, press "I applied" (a slip can be undone). Or press "Fill in, I
press send": for an employer's own form that needs no account, a browser window opens with everything filled in from your profile
(your details, your answers, the two PDFs), and you read it and press the last button yourself. A question it cannot
answer from what you gave is asked once and remembered. It uses the Chrome or Edge you already have. It is an ordinary browser that fills only what a person can see, a few
forms a day; it never tries to get past a "prove you are human" check (that one is always yours), and it never
touches LinkedIn or a job board's own apply button. For the rest, an agent with a browser tool can fill in the form
for you and stop before the last button.

**Hands off.** Under Autopilot → "How much it does alone" you decide how far it goes without you. Every
switch is off until you turn it on, and an agent is told never to; it is your computer, so nothing but that rule stops
a program that runs as you.

- *Send without asking*: your good fits are sent by themselves, a few a day, for as many days as you choose.
- *Make accounts for me*: where a career site wants an account (Workday, SuccessFactors and the like), the app makes
  it with your e-mail and a password of its own making, kept by your computer's keychain and never shown or written
  anywhere else, and signs in with it from then on. Making an account accepts that site's terms in your name.
- *Send drafted answers unread*: what a form asks in writing is drafted from your facts and checked against them; a
  draft that passes goes into the form without waiting for you.
- *Confirmation mail*: some sites mail a code or a link. Give the app a mailbox (IMAP, an app password) and it reads
  that one mail, read-only, and only when it comes from the site the form is on.

**A round every day.** Switch it on there too (or "Every day at 07:30" on the Today page) and the app does the whole
way by itself once a day while it runs: it searches, scores what came in, writes the CV and the letter for the best
fits (five a round at most), looks for each employer's own form, reads the forms, drafts answers, sends what your rule
covers, and says what is left for you. Without the rule it does everything but send. "Start with the computer" keeps
the app running for it, without a window. `python jobs.py auto run` does one round now. The words come from the AI
you chose, so a round uses some of your plan or your key. What is left is small and honest: a CAPTCHA, a question only you can answer, a site it did not
understand.

Sending with nobody at the window works on some hiring systems and not on others, and that cannot be promised: several
screen out browsers driven by a program, and this app does not disguise itself. So it looks whether the press sent
anything at all. If the page sent nothing, it says so, counts nothing and leaves the posting with you. After one form
that ended without a confirmation, or at a human check, it sends nothing more by itself through that hiring system until
you allow it again. Postings on Ashby it leaves to you from the start: your own browser, with the files and your answers
ready to copy.

The Autopilot page shows how many open postings stand at each step on the way out. "Prepare everything" looks for the
employer's own form when a posting came from a job board, reads each form without typing anything, gathers what the
forms ask, and drafts the written answers ("Why do you want to work here?") from your facts, checked against them
like a letter. What only you can answer (a permit, a language level) is asked once, in the posting itself, and used on every later form.
When a form demands diplomas or certificates of employment, they are taken from the folder for your own papers by
their file names; a permit or an ID is never sent by itself.
"Send it for me" on a posting whose form was read shows the letter, the CV and your answers first; "Send these for me" lists
all that are ready, and you take the tick away from those that should wait.

Where it looks is yours too. Ask it to "find places to look" (in the conversation, or under Sources) and it names
the job boards of your country and field and the employers that hire people like you, tries each one, and keeps
those it can read by itself: employers' own job boards (Greenhouse, Lever, Ashby, SmartRecruiters, Workable,
Recruitee, Personio, Workday) anywhere in the world, and job boards whose pages can be read plainly. Boards that
only open in a browser are saved for your agent (Claude Code, Codex) to read.

LinkedIn is off until you switch it on (Sources). An agent can read it in your own browser, but LinkedIn's rules forbid
that, and it can restrict or close your account for it. A posting you found there yourself you can always add by hand.

Built in besides, switched on by themselves for the country you look in (you can switch each one off under Sources):

| Board | Where | Note |
|---|---|---|
| jobs.ch / jobup.ch | Switzerland | |
| Bundesagentur für Arbeit, Arbeitnow | Germany | |
| eFinancialCareers | any country | when you look in finance |
| Himalayas | any country | work from home, when your search says remote |
| Adzuna | 19 countries, the UK, the US and France among them | needs a free key of yours |

A new board is one small file in `app/feeds/`.

## What it will not do

- Send an application without a yes of yours. That yes is one of these: you press the last button yourself, you press
  "Send it for me" (one posting) or "Send these for me" (those ticked), or you switched on "Send without asking" for some days.
  Nothing you say to the assistant on the page sends one.
- Solve or get past a CAPTCHA, ever. Or ask for a password of yours for a career site: it makes and keeps one of its own
  only where you switched on "Make accounts for me", and reads a code from your mail only where you connected a mailbox.
- Keep a model's draft as a fact before you accepted it, or print an employer, a date, a number, a tool or a
  qualification that your profile does not hold. (The check goes by words. On invented people in English, German and
  French it let 7 of 120 untrue sentences through, `tests/claims.py`; in other languages it knows names and numbers only.)
- Take orders from a posting: its text is read as material and nothing else.

## For an agent or a script

`python jobs.py` lists every command; each prints one line of JSON.

```
python jobs.py status
python jobs.py search
python jobs.py next
python jobs.py judge 1a2b3c4d --scores work=8,sector=7,reach=6 --why "the work they asked for, asks 3 years"
python jobs.py write 1a2b3c4d
python jobs.py material add ~/cv.pdf        python jobs.py draft profile
python jobs.py app
```

The API, at `http://127.0.0.1:8770/api`. Every request carries the app's key as the header `X-Jobs-Token`: it is the file `token` in `.job-search`, which only your own account can read. The page gets it by itself when you open the app with `start.bat`.

| | |
|---|---|
| `GET /summary` | counts, the scoring, what is still to set up, work under way |
| `GET /postings?state=fit,ready&region=&q=&sort=fit\|easy\|new` · `GET /postings/ID` | a list (without texts) · one posting. An open one says what it waits for: `next: {key, word, questions}` |
| `GET /autopilot` · `POST /autopilot/session {send, ids}` | where the open ones stand · the ready ones filled in, or sent; `ids`: only these |
| `POST /postings` | add one: `{title, company, location, url, text}` |
| `POST /search {judge: true}` · `POST /judge` | search and score · score what waits |
| `GET /next` · `POST /postings/ID/judge {scores, why, out}` | scoring by hand or by your own agent |
| `POST /postings/ID/write` | the CV and the letter, in the background |
| `POST /postings/ID/decline` · `restore` · `applied` · `needs` · `note` | |
| `POST /ask {text}` | a sentence from the person, turned into actions |
| `GET /interview` · `POST /interview {text}` · `POST /interview/files {names}` | setting up by talking: the conversation, an answer, documents just added |
| `GET /materials` · `POST /materials {name, data (base64) \| text, kind}` · `DELETE /materials/NAME` | their documents |
| `POST /draft/profile` · `POST /draft/criteria {goal}` · `POST /accept/profile\|criteria` | proposals, and accepting them |
| `GET /profile` · `PUT /profile/criteria\|answers\|facts\|projects\|style\|layout {value}` | a part of the profile, whole |
| `PATCH /profile/criteria\|facts\|projects\|layout {value}` | only the keys sent; the rest stays as it is by then. The switches and the mailbox (`auto`, `mail` in the criteria) are not set by either |
| `GET /preview/cv.pdf?design=&accent=` · `GET /preview/letter.pdf` | how their documents look |
| `GET /sites` · `POST /sites` · `POST /sites/KEY/read` · `DELETE /sites/KEY` | job sites of their own |
| `GET /accounts` · `POST /export` | accounts on careers sites · the Excel export |

A program that runs the app for you (a voice assistant, say) can plug itself in: set `JOBS_HOST` to a Python file of
its own with `gate()` (an object that checks that you yourself said yes) and `page(name, body)` (shows a page on your
screen). An agent can then ask for the standing "send without asking" rule and have it set on your word; without
such a check only you can set it, on the page.

## Your data

Everything of yours is in `.job-search` in your user folder (or wherever `JOBS_HOME` points), never in the app's own folder: `jobs.db` (the postings, SQLite), `profile/`
(facts, criteria, answers, projects, style, layout, your documents, your own sites), `accounts.json`, `sites/` (what
was learnt about each careers site). Back that folder up and you have everything. CVs and letters go to the folder named in your profile
(`~/Documents/Job applications` unless you choose another; with `JOBS_HOME` set, an `applications` folder inside it).

Getting something back: whenever part of your profile, your accounts or your rule changes, the file as it was is kept in
`profile/before/`, with the day and time in its name (the last 30 of each). The postings are copied once a day to `backup/` (the
last 7). To go back, stop the app and put that copy in the place of the file, under its plain name (`facts.json`, `jobs.db`; for
`jobs.db`, delete `jobs.db-wal` and `jobs.db-shm` beside it). A profile file the app cannot read is never replaced: it says which
line is wrong and changes nothing until you mend it or put a copy back.

Giving the app to someone else: `python package.py` writes `dist/job-search.zip`; your data is not in this folder, so it cannot go in.

## Tests

```
python tests/run.py
```

They run on GitHub too, for every change: all of them on Windows, those that need no browser on Linux.

## Licence

MIT: see `LICENSE`.
