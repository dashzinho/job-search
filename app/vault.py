"""Passwords the app keeps for the person: of the accounts it makes for them on employers' career sites, and of the
mailbox it reads confirmation codes from. Kept by the computer's own keychain, never in a file anyone can read, never
printed, never given to an agent, never in a log.

Where they are kept, the first that is there:
- the `keyring` package, when it is installed: Windows Credential Manager, the macOS Keychain, the Secret Service on Linux;
- on Windows without it: a file in the person's data folder, locked by Windows to their own Windows account (DPAPI):
  it opens for them on this computer and for nobody else.
Anywhere else there is no place to keep one, and the app makes no account (`pip install keyring` gives it one).

    put(home, name, secret)   keep it (replaces what was there)
    get(home, name)           the secret, or '' when there is none
    forget(home, name)
    where()                   where they are kept, in words ('' when nowhere)
    new_password()            one a site will take: 20 characters, letters of both cases, digits, signs"""
import base64, json, os, secrets, string

from . import log

SERVICE = "job-search"


def _keyring():
    try:
        import keyring
        from keyring.backends import fail
        if isinstance(keyring.get_keyring(), fail.Keyring):
            return None
        return keyring
    except ImportError:
        return None
    except Exception:
        log.caught("vault _keyring")
        return None


def _dpapi(data, lock):
    """Windows locks (or opens) bytes for the signed-in Windows account"""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = Blob(len(data), buf), Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if lock else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Windows would not " + ("lock" if lock else "open") + " it")
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        ctypes.windll.kernel32.LocalFree(out.p)


def where():
    if _keyring():
        return "this computer's own keychain"
    if os.name == "nt":
        return "a file only your Windows account can open"
    return ""


def _file(home):
    return os.path.join(home, "data", "vault.json")


def _read(home):
    try:
        with open(_file(home), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(home, d):
    os.makedirs(os.path.dirname(_file(home)), exist_ok=True)
    tmp = _file(home) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, _file(home))


def put(home, name, secret):
    k = _keyring()
    if k:
        k.set_password(SERVICE, name, secret)
        return True
    if os.name != "nt":
        return False
    d = _read(home)
    d[name] = base64.b64encode(_dpapi(secret.encode("utf-8"), True)).decode("ascii")
    _write(home, d)
    return True


def get(home, name):
    k = _keyring()
    try:
        if k:
            return k.get_password(SERVICE, name) or ""
        if os.name != "nt":
            return ""
        blob = _read(home).get(name)
        return _dpapi(base64.b64decode(blob), False).decode("utf-8") if blob else ""
    except Exception:
        log.caught("vault get")
        return ""


def forget(home, name):
    k = _keyring()
    try:
        if k:
            k.delete_password(SERVICE, name)
        elif os.name == "nt":
            d = _read(home)
            if d.pop(name, None) is not None:
                _write(home, d)
    except Exception:
        log.caught("vault forget")
        pass


def new_password():
    signs = "!#%*+-=?@"
    pick = secrets.choice
    while True:
        p = "".join(pick(string.ascii_letters + string.digits + signs) for _ in range(20))
        if (sum(c.islower() for c in p) >= 3 and sum(c.isupper() for c in p) >= 3 and sum(c.isdigit() for c in p) >= 3 and 2 <= sum(c in signs for c in p) <= 5
                and p[0].isalpha() and not any(p[i] == p[i + 1] for i in range(19))):
            return p
