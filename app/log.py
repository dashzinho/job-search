"""What went wrong and what was done, in one file of theirs: ~/.job-search/logs/app.log (and the one before it, app.1.log).

    log.note("search", "12 new")              something happened
    log.caught("reading a page")              inside an `except`: what broke, and where. The app goes on; the file remembers.

It never fails and never holds a password: of an error only its first line is kept, and where it came from. Several
programs write to it at once (the page, the browser program, an agent's command): one line each, opened and closed."""
import os, sys, time

MOST = 1_000_000       # bytes, then a new file is begun


def path():
    return os.path.join(os.path.abspath(os.environ.get("JOBS_HOME") or os.path.join(os.path.expanduser("~"), ".job-search")), "logs", "app.log")


def note(where, text, level="info"):
    try:
        p = path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.isfile(p) and os.path.getsize(p) > MOST:
            try:
                os.replace(p, p[:-4] + ".1.log")
            except OSError:
                pass                                 # another program has it open: the next one will do it
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {level:<5} {where}: {' '.join(str(text).split())[:400]}\n")
    except Exception:
        pass


def caught(where):
    """the error being handled now: its kind, its first line, and the last places in the app it came through"""
    kind, ex, tb = sys.exc_info()
    if ex is None:
        return
    at = []
    while tb:
        name = os.path.basename(tb.tb_frame.f_code.co_filename)
        if os.path.dirname(os.path.abspath(__file__)) in os.path.abspath(tb.tb_frame.f_code.co_filename):
            at.append(f"{name}:{tb.tb_lineno}")
        tb = tb.tb_next
    note(where, f"{kind.__name__}: {(str(ex).splitlines() or [''])[0][:240]} [{' > '.join(at[-4:])}]", "warn" if kind.__name__ == "Refused" else "error")
