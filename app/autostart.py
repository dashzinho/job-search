"""Whether the app starts with the computer, without a window, so that the daily round has something to run in.

One small file where each system looks for such things, written and removed here and nowhere else:
Windows: the Startup folder; macOS: ~/Library/LaunchAgents; Linux: ~/.config/autostart."""
import os, sys
from xml.sax.saxutils import escape

from .base import ROOT, Refused

NAME = "job-search-app"


def place(system=None, home=None, appdata=None):
    """(the file, what is in it, its encoding)"""
    system, home = system or sys.platform, home or os.path.expanduser("~")
    exe, main = sys.executable, os.path.join(ROOT, "jobs.py")
    if system == "win32":
        folder = os.path.join(appdata or os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming"), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        return (os.path.join(folder, NAME + ".vbs"), f'CreateObject("WScript.Shell").Run """{exe}"" ""{main}"" app --no-open", 0, False\r\n', "utf-16")
    if system == "darwin":
        args = "".join(f"<string>{escape(x)}</string>" for x in (exe, main, "serve", "--no-open"))
        return (os.path.join(home, "Library", "LaunchAgents", NAME + ".plist"),
                '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                f'<plist version="1.0"><dict><key>Label</key><string>{NAME}</string><key>ProgramArguments</key><array>{args}</array><key>RunAtLoad</key><true/></dict></plist>\n', "utf-8")
    q = lambda s: '"' + "".join("\\\\" + c if c in '"`$\\' else "%%" if c == "%" else c for c in s) + '"'
    return (os.path.join(home, ".config", "autostart", NAME + ".desktop"),
            f"[Desktop Entry]\nType=Application\nName=Job search\nExec={q(exe)} {q(main)} serve --no-open\nX-GNOME-Autostart-enabled=true\n", "utf-8")


def on():
    return os.path.isfile(place()[0])


def switch(value):
    path, text, enc = place()
    try:
        if value:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding=enc, newline="") as f:
                f.write(text)
        elif os.path.isfile(path):
            os.remove(path)
    except OSError as ex:
        raise Refused(f"that could not be changed on this computer: {ex}")
    return {"autostart": on(), "say": "The app starts with the computer from now on, without a window." if value else "The app no longer starts with the computer."}
