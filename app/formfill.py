"""The browser side of an application filled by itself. Run as its own program by autopilot.py:

    python formfill.py JOB.json          -> one line of JSON on stdout (progress on stderr)

JOB = {packet (what `jobs.py apply` gives), mode, headless, home, shots, wait_minutes}
mode:  check   open the form, read it, say what it would do. Types nothing.
       dry     fill everything, stop before the last button.
       send    fill everything and press the last button (autopilot gives this only when the person's yes holds).
       review  fill everything in a window and leave it to the person: they read it and press the button themselves.

How it behaves on someone else's site, on purpose:
- It is an ordinary browser (the person's installed Chrome or Edge, else Playwright's own) with its own profile
  folder. Nothing about it is disguised: no altered fingerprint, no hidden automation flags, no proxies.
- It fills only what a person could see and reach. A field hidden from people is a trap for programs and is never
  touched; that is the whole of "passing" one.
- A check that asks who is there (CAPTCHA, "verify you are human"): it stops. In a window the person can do that
  step themselves and it carries on; without a window it hands the posting to them. It never tries one.
- A sign-in, an account to make, a code sent by mail: the person's too, unless they let the app keep accounts for
  them (JOB.accounts, from criteria.json auto.accounts). Then it makes the account with their e-mail and a password
  of its own making that only the computer's keychain holds (vault.py), signs in with it from then on, and reads the
  confirming mail itself when they set a mailbox up (mailbox.py). Never through "sign in with Google/LinkedIn".
- It types and moves at a person's pace, one form at a time; autopilot.py keeps the number of forms a day small.

It decides nothing about what is true: every value comes from autofill.decide, which only uses what the person gave."""
import json, os, random, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import autofill as A, account as K, log, mailbox as M, vault as V      # noqa: E402

SCAN = r"""
() => {
  const txt = (x) => ((x && (x.innerText || x.textContent)) || '').replace(/\s+/g, ' ').trim();
  const W = Math.max(innerWidth || 0, document.documentElement.scrollWidth || 0, 800);
  const seen = (el) => {
    if (!el || !el.getBoundingClientRect) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) return false;
    if (r.right + scrollX < 1 || r.bottom + scrollY < 1 || r.left + scrollX > W) return false;      // parked off the page
    if (getComputedStyle(el).visibility !== 'visible') return false;
    for (let x = el; x && x.nodeType === 1; x = x.parentElement) {
      const s = getComputedStyle(x);
      if (s.display === 'none' || parseFloat(s.opacity) < 0.05) return false;
      if (x.hidden || x.inert || x.getAttribute('aria-hidden') === 'true') return false;
      if (x !== el && (s.overflow === 'hidden' || s.overflowX === 'hidden' || s.overflowY === 'hidden')) { const q = x.getBoundingClientRect(); if (q.width < 3 || q.height < 3) return false; }
      if (/inset\(\s*(50|100)%/.test(s.clipPath || '') || /rect\(\s*0(px)?[, ]+0(px)?[, ]+0(px)?[, ]+0(px)?\s*\)/.test(s.clip || '')) return false;
    }
    return true;
  };
  const labelEl = (el) => (el.id && document.querySelector('label[for="' + CSS.escape(el.id) + '"]')) || el.closest('label');
  // the box on the page that holds this control and no other one, and the label in it: "When can you start?" over a box that only says "Pick date..."
  const alone = (el) => {
    let box = null;
    for (let x = el.parentElement, i = 0; x && i < 5 && x.tagName !== 'FORM'; x = x.parentElement, i++) {
      if ([...x.querySelectorAll('input:not([type="hidden"]), select, textarea')].some((k) => k !== el && !(k.name && k.name === el.name))) break;
      box = x;
    }
    return box;
  };
  const over = (el) => {
    const box = alone(el);
    return box && [...box.querySelectorAll('label, legend')].find((k) => { const f = k.getAttribute('for'), o = f && document.getElementById(f); return !k.contains(el) && (!o || o === el) && txt(k).length > 1; });
  };
  const marked = (k) => !!k && /(^|[\s_-])required/i.test(k.getAttribute('class') || '') && !/not[_-]?required/i.test(k.getAttribute('class') || '');
  const labelOf = (el) => {
    let t = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean).map((i) => txt(document.getElementById(i))).join(' ').trim();
    if (!t) t = txt(labelEl(el));
    if (!t) t = el.getAttribute('aria-label') || '';
    if (!t) t = txt(over(el));
    if (!t) t = el.getAttribute('placeholder') || el.getAttribute('title') || '';
    for (let x = el.parentElement, i = 0; !t && x && i < 4; x = x.parentElement, i++) {
      const c = [...x.querySelectorAll('label, legend, [class*="label" i], [class*="question" i], h3, h4')].find((k) => !k.contains(el) && !k.querySelector('input,select,textarea') && txt(k).length > 1 && txt(k).length < 300);
      if (c) t = txt(c);
    }
    return t;
  };
  const need = (el, label) => el.required || el.getAttribute('aria-required') === 'true' || /[*\u2731\u2217]|\(required\)|\brequired\b|pflichtfeld|obligatoire/i.test(label) ||
    !!el.closest('.required, [class*="required" i], [data-required="true"]') || marked(labelEl(el)) || marked(over(el));
  const groupQ = (els) => {
    const fs = els[0].closest('fieldset');
    if (fs && fs.querySelector('legend')) return txt(fs.querySelector('legend'));
    const g = els[0].closest('[role="radiogroup"], [role="group"]');
    if (g) { const t = (g.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean).map((i) => txt(document.getElementById(i))).join(' ').trim() || g.getAttribute('aria-label'); if (t) return t; }
    let box = els[0].parentElement;
    while (box && !els.every((e) => box.contains(e))) box = box.parentElement;
    for (let i = 0; box && i < 4; box = box.parentElement, i++) {
      const c = [...box.querySelectorAll('legend, label, [class*="label" i], [class*="question" i], h3, h4, p, span, div')].find((k) => !k.querySelector('input,select,textarea') && !els.some((e) => { const l = labelEl(e); return l && (l === k || l.contains(k) || k.contains(l)); }) && txt(k).length > 2 && txt(k).length < 300);
      if (c) return txt(c);
    }
    return '';
  };
  document.querySelectorAll('[data-jf]').forEach((x) => x.removeAttribute('data-jf'));
  document.querySelectorAll('[data-jb]').forEach((x) => x.removeAttribute('data-jb'));
  document.querySelectorAll('[data-jt]').forEach((x) => x.removeAttribute('data-jt'));
  // a list drawn by the page over a hidden <select>: the thing a person clicks to open it
  const opener = (el) => {
    for (let x = el.parentElement, i = 0; x && i < 3; x = x.parentElement, i++) {
      if (x.querySelectorAll('select').length > 1) return null;
      if (!seen(x)) continue;
      const t = [...x.querySelectorAll('[role="combobox"], [aria-haspopup], button, [class*="select" i], [tabindex="0"]')].find((k) => k !== el && !k.contains(el) && seen(k));
      if (t) return t;
    }
    return null;
  };
  const fields = [], groups = {}, inside = new Set();
  let n = 0;
  // Yes / No as two buttons of which one stays pressed, often over a hidden box
  for (const g of document.querySelectorAll('[role="group"], [role="radiogroup"]')) {
    const bs = [...g.querySelectorAll('button[aria-pressed], [role="radio"]:not(input)')].filter((k) => seen(k) && txt(k));
    if (bs.length < 2 || bs.length > 12 || [...g.querySelectorAll('input, select, textarea')].some((k) => seen(k))) continue;
    if (bs[0].matches('button[aria-pressed]') && !g.querySelector('input') && g.getAttribute('role') !== 'radiogroup') continue;      // a toolbar, not a question
    const under = g.querySelector('input'), ns = bs.map((k) => { k.setAttribute('data-jf', String(n)); return n++; });
    g.querySelectorAll('input').forEach((k) => inside.add(k));
    let label = (g.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean).map((i) => txt(document.getElementById(i))).join(' ').trim() || g.getAttribute('aria-label') || '', head = null;
    for (let x = g.parentElement, i = 0; !label && x && i < 3; x = x.parentElement, i++) { head = [...x.querySelectorAll('label, legend, h3, h4')].find((k) => !g.contains(k) && txt(k).length > 2); if (head) label = txt(head); }
    const on = (k) => k.getAttribute('aria-pressed') === 'true' || k.getAttribute('aria-checked') === 'true';
    fields.push({ n: ns[0], name: (under && under.name) || '', id: '', type: '', autocomplete: '', kind: 'radio', press: true, label, required: marked(head) || g.getAttribute('aria-required') === 'true' || need(under || g, label), seen: true, ns, options: bs.map(txt), value: ns.filter((_, i) => on(bs[i])).join(',') });
  }
  for (const el of document.querySelectorAll('input, select, textarea')) {
    const tag = el.tagName.toLowerCase(), type = (el.getAttribute('type') || (tag === 'input' ? 'text' : '')).toLowerCase();
    if (['hidden', 'submit', 'button', 'image', 'reset'].includes(type) || el.disabled || inside.has(el)) continue;
    el.setAttribute('data-jf', String(n));
    const base = { n: n++, name: el.getAttribute('name') || '', id: el.id || '', type, autocomplete: el.getAttribute('autocomplete') || '' };
    if (type === 'radio' || type === 'checkbox') {
      const key = type + ':' + (el.getAttribute('name') || 'solo-' + base.n) + ':' + ((el.form && [...document.forms].indexOf(el.form)) || 0);
      (groups[key] = groups[key] || []).push([el, base]);
      continue;
    }
    if (type === 'file') {
      let ok = seen(el) || seen(labelEl(el));
      for (let x = el.parentElement, i = 0; !ok && x && i < 3 && !/^(FORM|MAIN|BODY)$/.test(x.tagName); x = x.parentElement, i++) ok = seen(x);      // the box around it, never the whole page
      const label = labelOf(el) + ' ' + (el.closest('[class*="field" i], [class*="upload" i], [class*="attach" i], fieldset, li, section') ? txt(el.closest('[class*="field" i], [class*="upload" i], [class*="attach" i], fieldset, li, section')).slice(0, 200) : '');
      fields.push({ ...base, kind: 'file', multiple: !!el.multiple, short: labelOf(el), label: label.trim(), required: need(el, labelOf(el)), seen: ok, value: el.files && el.files.length ? el.files[0].name : '' });
      continue;
    }
    const label = labelOf(el);
    const combo = el.getAttribute('role') === 'combobox' || ['list', 'both'].includes(el.getAttribute('aria-autocomplete')) || el.getAttribute('aria-haspopup') === 'listbox';
    if (tag === 'select') {
      let ok = seen(el), custom = false;
      if (!ok) { const t = opener(el); if (t) { t.setAttribute('data-jt', String(base.n)); ok = custom = true; } }
      fields.push({ ...base, kind: 'select', label, required: need(el, label), seen: ok, custom, options: [...el.options].map((o) => txt(o)), value: el.selectedIndex >= 0 ? txt(el.options[el.selectedIndex]) : '' });
    }
    else {
      let value = el.value || '';
      if (combo && !value && el.parentElement) { const v = [...el.parentElement.querySelectorAll('[class*="value" i]')].find((k) => !k.contains(el) && !/placeholder/i.test(k.getAttribute('class') || '')); if (v) value = (txt(v) + ' ' + [...v.querySelectorAll('img[alt]')].map((k) => k.alt).join(' ')).trim(); }      // what the list shows as chosen
      const date = type === 'text' && !combo && (/\bdate\b|\bdatum\b|\b(dd|mm|jj|tt)[.\/-]/i.test(el.getAttribute('placeholder') || '') || /date-?picker|input-date/i.test((el.getAttribute('class') || '') + ' ' + (el.parentElement.getAttribute('class') || '')));
      fields.push({ ...base, kind: tag === 'textarea' ? 'area' : 'text', label, required: need(el, label), seen: seen(el), value, combo, date });
    }
  }
  for (const el of document.querySelectorAll('button[aria-haspopup="listbox"], [role="combobox"]:not(input):not(select):not(textarea)')) {      // a list the page draws itself, with nothing underneath
    if (el.hasAttribute('data-jt') || el.hasAttribute('data-jf') || el.querySelector('input:not([type="hidden"]), select') || el.disabled) continue;
    el.setAttribute('data-jf', String(n));
    const label = labelOf(el);
    fields.push({ n: n++, name: el.getAttribute('name') || '', id: el.id || '', type: '', autocomplete: '', kind: 'select', combo: true, widget: true, label, required: need(el, label), seen: seen(el), options: [], value: txt(el) });
  }
  for (const key of Object.keys(groups)) {
    const g = groups[key], els = g.map((x) => x[0]), first = g[0][1];
    const vis = els.some((e) => seen(e) || seen(labelEl(e)));
    if (first.type === 'checkbox' && g.length === 1) {
      const label = labelOf(els[0]);
      const top = over(els[0]), about = top && top !== labelEl(els[0]) ? txt(top) : '';
      fields.push({ ...first, kind: 'check', label, about, required: need(els[0], label), seen: vis, value: els[0].checked ? 'on' : '' });
    } else {
      const label = groupQ(els);
      fields.push({ ...first, kind: first.type === 'radio' ? 'radio' : 'checks', label, required: els.some((e) => need(e, label)), seen: vis, ns: g.map((x) => x[1].n),
        options: els.map((e) => txt(labelEl(e)) || e.getAttribute('aria-label') || e.value || ''), value: els.map((e, i) => (e.checked ? i : -1)).filter((i) => i >= 0).join(',') });
    }
  }
  fields.sort((a, b) => a.n - b.n);
  const buttons = [];
  let b = 0;
  for (const el of document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')) {
    const t = txt(el) || el.value || el.getAttribute('aria-label') || '';
    if (!t || t.length > 60 || !seen(el)) continue;
    const leads = el.tagName === 'A' && /\/apply\b|oneclick-ui|\/application\b|\/bewerb|\/postul|\/candidat/i.test(el.getAttribute('href') || '');
    if (el.tagName === 'A' && !leads && !/apply|bewerb|postul|interested|application|reject|decline|ablehnen|refuser|necessary|notwendig|essential|account|sign ?up|sign ?in|log ?in|regist|konto|anmelden|compte|inscri|connexion|new user/i.test(t)) continue;
    el.setAttribute('data-jb', String(b));
    buttons.push({ n: b++, text: t, submit: (el.getAttribute('type') || '').toLowerCase() === 'submit', inform: !!el.closest('form'), off: !!el.disabled || el.getAttribute('aria-disabled') === 'true', leads });
  }
  const human = [...document.querySelectorAll('iframe')].some((f) => {
    const s = f.getAttribute('src') || '';
    if (!seen(f)) return false;
    if (/recaptcha\/(api2|enterprise)\/bframe/.test(s)) return true;                                   // the picture puzzle is up
    if (/recaptcha\/(api2|enterprise)\/anchor/.test(s)) return !/size=invisible/.test(s);               // a box to tick (the corner badge is not one)
    return /hcaptcha\.com\/captcha|challenges\.cloudflare\.com|arkoselabs|funcaptcha|geetest|datadome|perimeterx|px-captcha/.test(s);
  }) || !!document.querySelector('#px-captcha, .g-recaptcha:not([data-size="invisible"]) iframe, #challenge-form, #cf-challenge-running');
  const bad = [...document.querySelectorAll('[role="alert"], [class*="error" i], [class*="invalid" i], [aria-live="assertive"]')].filter((x) => seen(x) && !x.querySelector('input,select,textarea'))
    .map((x) => txt(x)).filter((t) => t.length > 2 && t.length < 200);
  return { fields, buttons, human, password: [...document.querySelectorAll('input[type="password"]')].some(seen), invalid: document.querySelectorAll('[aria-invalid="true"]').length,
    errors: [...new Set(bad)].slice(0, 8), text: txt(document.body).slice(0, 20000), lines: (document.body ? document.body.innerText || '' : '').split(/\n+/).map((l) => l.trim()).filter(Boolean).slice(0, 400) };
}
"""
CHECK_FRAMES = r"recaptcha|hcaptcha|cloudflare|arkoselabs|doubleclick|googletagmanager|about:blank"
REJECT = r"^(reject( all)?( cookies)?|reject non essential( cookies)?|decline( all)?( cookies)?|refuse( all)?|only (necessary|essential)( cookies)?|(use )?necessary( cookies)? only|(functional|essential|required)( cookies)? only|only functional( cookies)?|strictly necessary( cookies)?( only)?|alle ablehnen|ablehnen|nur (notwendige|erforderliche)( cookies)?|tout refuser|refuser( tout)?|continue without accepting|continuer sans accepter)$"


def say(*a):
    print(*a, file=sys.stderr, flush=True)


# A person's speed. Only the tests may go faster: without JOBS_STRICT the setting is ignored, so no real site is ever rushed.
PACE = min(1.0, max(0.0, float(os.environ.get("JOBS_PACE") or 1))) if os.environ.get("JOBS_STRICT") else 1.0


def nap(a, b):
    time.sleep(random.uniform(a, b) * PACE)


class Form:
    """the page as it is now: the frame the form is in, its fields and buttons, and what the whole page says"""

    def __init__(self, page):
        self.page, best, texts, lines = page, None, [], []
        self.human = self.password = self.widget = False
        for fr in page.frames:
            if fr != page.main_frame and re.search(CHECK_FRAMES, fr.url or ""):
                self.widget = self.widget or bool(re.search(r"turnstile|hcaptcha\.com|recaptcha/(api2|enterprise)/(anchor|bframe)|arkoselabs", fr.url or ""))      # a human check sits in the form (it may pass by itself)
                continue
            try:
                d = fr.evaluate(SCAN)
            except Exception:
                continue
            texts.append(d["text"]); lines += d["lines"]
            self.human, self.password = self.human or d["human"], self.password or d["password"]
            n = sum(1 for f in d["fields"] if f["seen"])
            if best is None or n > best[2]:
                best = (fr, d, n)
        self.frame, d, _ = best or (page.main_frame, {"fields": [], "buttons": [], "errors": [], "invalid": 0}, 0)
        self.fields, self.buttons, self.errors, self.invalid = d["fields"], d["buttons"], d["errors"], d["invalid"]
        self.text, self.lines = A.fold(" ".join(texts)), lines
        self.human = self.human or (len(self.text) < 1500 and bool(re.search(A.HUMAN, self.text)))
        self.real = [f for f in self.fields if f["seen"] and f["kind"] in ("text", "area", "file", "select")]

    def loc(self, n):
        return self.frame.locator(f'[data-jf="{n}"]')

    def press(self, kind):
        """the button of this kind, the form's own submit first, the last one on the page (None when there is none)"""
        hits = [b for b in self.buttons if not b.get("off") and (self.leads(b) if kind == "open" else A.button(b["text"]) == kind)]
        hits.sort(key=lambda b: (b["submit"], b["inform"], b["n"]) if kind != "open" else (A.opens(b["text"]), -b["n"]))
        return self.frame.locator(f'[data-jb="{hits[-1]["n"]}"]') if hits else None

    @staticmethod
    def leads(b):
        return A.opens(b["text"]) or (b.get("leads") and not re.search(A.ELSEWHERE, A.fold(b["text"])))

    def send_off(self):
        """a button to send exists but cannot be pressed (yet)"""
        return any(b.get("off") and A.button(b["text"]) == "send" for b in self.buttons)

    def sent_line(self):
        return next((l for l in self.lines if re.search(A.SENT, A.fold(l))), "")


def settle(page, a=1.2, b=2.4):
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        log.caught("formfill settle")
        pass
    nap(a, b)


def no_cookies(page):
    """a cookie banner: the answer that shares least, when it offers one"""
    for fr in page.frames:
        try:
            for b in fr.evaluate(SCAN)["buttons"]:
                if re.search(REJECT, A.fold(b["text"])):
                    fr.locator(f'[data-jb="{b["n"]}"]').click(timeout=3000)
                    nap(0.5, 1.0)
                    return
        except Exception:
            log.caught("formfill no_cookies")
            pass


def digits(s):
    return re.sub(r"\D", "", str(s or ""))


def tick(form, n):
    loc = form.loc(n)
    try:
        loc.check(timeout=2500)
    except Exception:
        form.frame.evaluate("""(n) => { const e = document.querySelector('[data-jf="' + n + '"]'); if (!e || e.checked) return;
            const l = (e.id && document.querySelector('label[for="' + CSS.escape(e.id) + '"]')) || e.closest('label'); (l || e).click(); }""", n)
    return loc.is_checked()


def press(form, n):
    """one of a row of buttons of which one stays pressed"""
    loc = form.loc(n)
    loc.click(timeout=4000)
    nap(0.2, 0.4)
    return loc.evaluate("(e) => e.getAttribute('aria-pressed') === 'true' || e.getAttribute('aria-checked') === 'true'")


def options_shown(form):
    out = []
    for o in form.frame.locator('[role="option"]').all()[:300]:
        try:
            if o.is_visible():
                out.append((o, " ".join(o.inner_text().split())))
        except Exception:
            log.caught("formfill options_shown")
            pass
    return out


def do(form, f, d, p, ctx, files, look=False):
    """carry out one decision. Returns (what happened: 'done' | 'left' | 'ask', a word about it)"""
    act, loc = d["do"], form.loc(f["n"])
    if act in ("leave", "trap"):
        return "left", d.get("why", "")
    if act == "ask":
        return "ask", d["question"]
    try:
        if f["kind"] != "file" and f["kind"] not in ("radio", "checks", "check") and not f.get("custom"):
            loc.scroll_into_view_if_needed(timeout=4000)
        if act == "upload" and d["file"] == "papers":
            loc.set_input_files(d["paths"], timeout=20000)
            nap(1.5, 3.0)
            names = [os.path.basename(x) for x in d["paths"]]
            shown = form.frame.evaluate("() => (document.body.innerText || '').toLowerCase()")
            ok = all(x.lower() in shown for x in names) or loc.evaluate("(e) => (e.files || []).length") == len(names)
            return ("done", ", ".join(names)) if ok else ("ask", A.question(f.get("short") or f["label"])[:120])
        if act == "upload":
            path, takes = files.get(d["file"]), loc.get_attribute("accept") or ""
            if d["file"] == "cv" and files.get("cv_pdf") and takes and not re.search(r"\.docx|wordprocessingml|application/\*|\*/\*", takes, re.I):
                path = files["cv_pdf"]                             # their own file is a Word file, and this form takes none
            if not path or not os.path.isfile(path):
                return "ask", f"the {d['file']} file is missing"
            if f.get("value") and os.path.basename(path).lower() == f["value"].lower():
                return "done", "already there"
            loc.set_input_files(path, timeout=15000)
            nap(1.5, 3.0)
            ok = os.path.basename(path).lower() in form.frame.evaluate("() => (document.body.innerText || '').toLowerCase()") or loc.evaluate("(e) => !!(e.files && e.files.length)")
            return ("done", os.path.basename(path)) if ok else ("ask", f"the {d['file']} file did not attach to: {A.question(f['label'])[:80]}")
        if act == "check":
            return ("done", "ticked") if tick(form, f["n"]) else ("ask", f"could not tick: {A.question(f['label'])[:120]}")
        if act == "pick" and f["kind"] == "select" and f.get("custom"):
            text, chosen = f["options"][d["index"]], "(e, i) => e.selectedIndex === i"
            form.frame.locator(f'[data-jt="{f["n"]}"]').click(timeout=5000)
            nap(0.4, 0.9)
            exact = re.compile(r"^\s*" + re.escape(text) + r"\s*$")
            for opt in (form.frame.get_by_role("option", name=text, exact=True), form.frame.locator("li, [class*='option' i], [class*='item' i]").filter(has_text=exact)):
                hit = next((o for o in opt.all()[:20] if o.is_visible()), None)
                if hit:
                    hit.click(timeout=4000)
                    nap(0.3, 0.6)
                    break
            else:
                form.page.keyboard.press("Escape")
            if not loc.evaluate(chosen, d["index"]):                # the page's list did not take it: set the real one underneath and tell the page
                loc.select_option(index=d["index"], force=True, timeout=4000)
                loc.dispatch_event("change")
            return ("done", text) if loc.evaluate(chosen, d["index"]) else ("ask", A.question(f["label"]))
        if act == "pick" and f["kind"] == "select":
            loc.select_option(index=d["index"], timeout=5000)
            ok = loc.evaluate("(e, i) => e.selectedIndex === i", d["index"])
            return ("done", f["options"][d["index"]]) if ok else ("ask", A.question(f["label"]))
        if act == "pick" and f.get("press"):
            return ("done", f["options"][d["index"]]) if press(form, f["ns"][d["index"]]) else ("ask", A.question(f["label"]))
        if act == "pick":
            return ("done", f["options"][d["index"]]) if tick(form, f["ns"][d["index"]]) else ("ask", A.question(f["label"]))
        if act == "pick_many":
            ok = all(tick(form, f["ns"][i]) for i in d["indexes"])
            return ("done", ", ".join(f["options"][i] for i in d["indexes"])) if ok else ("ask", A.question(f["label"]))
        if act in ("open", "type_pick"):                           # a box that opens a list of its own
            if f.get("widget") and f.get("value") and not A.placeholder(f["value"]) and A.fold(f["value"]) != A.fold(A.question(f["label"])):
                return "done", "already there"
            loc.click(timeout=5000)
            nap(0.4, 0.9)
            if act == "type_pick" and not f.get("widget"):
                loc.press_sequentially(d["value"].split(",")[0][:40], delay=random.randint(45, 95) * PACE)
                nap(1.0, 1.8)
            shown = options_shown(form)
            if not shown and act == "open":                         # no list after all: a plain box
                d2 = A.decide({**f, "combo": False}, p, ctx)
                if look:
                    return {"ask": ("ask", d2.get("question")), "leave": ("left", d2.get("why", ""))}.get(d2["do"], ("done", "would " + d2["do"]))
                return do(form, {**f, "combo": False}, d2, p, ctx, files) if d2["do"] == "fill" else (("ask", d2["question"]) if d2["do"] == "ask" else ("left", d2.get("why", "")))
            texts = [t for _, t in shown]
            f["_options"] = texts[:40]
            if act == "type_pick":
                i = A.choose(texts, d["value"])
                if i is None and d["value"].startswith("+"):        # a country list that searches by name only: read all of it
                    loc.fill("")
                    nap(0.6, 1.0)
                    shown = options_shown(form)
                    texts = [t for _, t in shown]
                    i = A.choose(texts, d["value"])
                if i is None:
                    head = A.fold(d["value"].split(",")[0])
                    i = next((k for k, t in enumerate(texts) if head and A.fold(t).startswith(head)), None)
                d2 = {"do": "pick", "index": i} if i is not None else ({"do": "ask", "question": A.question(f["label"])} if f.get("required") else {"do": "leave", "why": "no suggestion matched"})
            else:
                d2 = A.decide({**f, "kind": "select", "combo": False, "options": texts}, p, ctx)
            if look:                                                # only looking: close the list again, choose nothing
                form.page.keyboard.press("Escape")
                nap(0.2, 0.4)
                return {"ask": ("ask", d2.get("question")), "leave": ("left", d2.get("why", ""))}.get(d2["do"], ("done", "would pick: " + texts[d2["index"]] if d2["do"] == "pick" else "would " + d2["do"]))
            if d2["do"] == "pick":
                shown[d2["index"]][0].click(timeout=4000)
                nap(0.3, 0.7)
                return "done", texts[d2["index"]]
            form.page.keyboard.press("Escape")
            if act == "type_pick":
                loc.fill("")
            return ("ask", d2["question"]) if d2["do"] == "ask" else ("left", d2.get("why", ""))
        if act == "fill":
            v = d["value"]
            if (f.get("value") or "").strip() == v.strip():
                return "done", "already there"
            loc.click(timeout=5000)
            if d.get("date"):                                       # a box with a calendar behind it: a full date, then what the box made of it must be the same day
                loc.fill("")
                loc.press_sequentially(v, delay=random.randint(35, 80) * PACE)
                nap(0.2, 0.4)
                loc.press("Enter") if form.frame.locator('[class*="datepicker" i], [class*="calendar" i], [role="dialog"], [role="grid"]').count() else None
                nap(0.2, 0.4)
                back = loc.input_value()
                if sorted(int(x) for x in re.findall(r"\d+", back)) == sorted(int(x) for x in v.split("-")):
                    return "done", v
                loc.fill("")
                return "ask", A.question(f["label"])
            if len(v) > 120 or f.get("type") in ("date", "number", "month"):
                loc.fill(v)
            else:
                loc.fill("")
                loc.press_sequentially(v, delay=random.randint(35, 80) * PACE)
            back = loc.input_value()
            same = A.fold(back) == A.fold(v) or (f.get("type") == "tel" or digits(v) and len(digits(v)) > 6) and digits(back).endswith(digits(v)[-7:])
            if not same:
                loc.fill(v)
                back = loc.input_value()
                same = A.fold(back) == A.fold(v) or (digits(v) and len(digits(v)) > 6 and digits(back).endswith(digits(v)[-7:]))
            return ("done", v if len(v) < 60 else v[:40] + "…") if same else ("ask", f"the form would not keep the value for: {A.question(f['label'])[:120]}")
    except Exception as ex:
        log.caught("formfill do")
        why = str(ex).split("\n")[0][:160]
        return ("ask", f"{A.question(f['label'])[:120]} (could not be set: {why})") if f.get("required") else ("left", "could not be set: " + why)
    return "left", "nothing to do"


def fill(form, packet, report, dry=False):
    """fill the page as it is now, again while filling brings up new fields. Returns (form as it is now, the questions that stop it)."""
    p, asks, seen = A.profile(packet), [], set()
    for _ in range(4):
        fresh = 0
        for f, d in A.plan(form.fields, packet):
            key = (f["kind"], A.fold(f.get("label")), f.get("name"), f.get("id") if f["kind"] == "file" or not f.get("label") else "")
            if key in seen:
                continue
            seen.add(key)
            fresh += 1
            label = A.question(f.get("label"))[:120] or f.get("name") or f["kind"]
            if d["do"] == "trap":
                report["traps"] += 1
                continue
            if dry and d["do"] == "open":                       # a list that shows its choices only when opened: look, choose nothing
                how, word = do(form, f, d, p, {}, packet["files"], look=True)
            elif dry:
                how, word = {"ask": ("ask", d.get("question")), "leave": ("left", d.get("why"))}.get(d["do"], ("done", "would " + d["do"]))
            else:
                files = [x for x in form.fields if x["kind"] == "file" and x["seen"]]
                ctx = {"has_letter_file": any(re.search(A.LETTER_FILE, A.fold(x["label"])) for x in files), "only_file": len(files) == 1}
                how, word = do(form, f, d, p, ctx, packet["files"])
                if how == "done":
                    nap(0.35, 1.1)
            if how == "ask":
                opts = [o for o in (f.get("_options") or f.get("options") or []) if not A.placeholder(o)][:40]
                if f["kind"] == "file" and d["do"] == "ask":           # one of their own papers: they choose which, by name
                    word, opts = A.question(f.get("short") or f["label"]), [os.path.basename(x) for x in p["papers"]][:40]
                asks.append({"question": word, "theirs": bool(d.get("theirs")), "options": opts,
                             "kind": "file" if f["kind"] == "file" else "date" if f.get("date") or f.get("type") == "date" else "choice" if opts or f["kind"] in ("select", "radio", "checks", "check") else "write" if f["kind"] == "area" or len(word) > 70 else "short"})
            report["filled" if how == "done" else "asked" if how == "ask" else "left"].append({"field": label, "what": word or ""})
        if dry or not fresh:
            break
        nap(0.4, 0.8)
        form = Form(form.page)
    return form, asks


def reach(context, page, packet):
    """get to the form: the address, then at most three buttons that lead to it. Returns (page, form, why not)"""
    url, fam = packet["start_at"], packet.get("family")
    bare = url.split("#")[0].split("?")[0].rstrip("/")
    if fam == "lever" and not bare.endswith("/apply"):
        url = bare + "/apply"
    if fam == "ashby" and not bare.endswith("/application"):
        url = bare + "/application"
    try:
        r = page.goto(url, wait_until="domcontentloaded", timeout=45000)
    except Exception as ex:
        log.caught("formfill reach")
        return page, None, "the page did not open: " + str(ex).split("\n")[0][:120]
    settle(page)
    if r is not None and r.status in (404, 410):
        return page, Form(page), "closed"
    return seek(context, page)


def wall(form):
    """a sign-in or sign-up page stands where the form should be"""
    return form.password and (len(form.real) < 6 or len(K.passwords(form.fields)) >= 2)


def newest(ctx, page):
    return next((p for p in reversed(ctx.pages) if not p.is_closed()), page)


def put(form, f, value):
    loc = form.loc(f["n"])
    loc.click(timeout=5000)
    loc.fill(value)
    return loc.input_value() == value


def click(form, b):
    form.frame.locator(f'[data-jb="{b["n"]}"]').click(timeout=8000)


def by_mail(page, form, job, since, report):
    """the code or the link the site mailed, read from the mailbox the person set up. Returns the page's form afterwards, or None."""
    acc = job.get("accounts") or {}
    if not acc.get("mail"):
        return None
    say("waiting for the site's confirmation mail")
    hit = M.wait(job["home"], acc["mail"], job["packet"].get("host"), job["packet"].get("company"), since, int(acc.get("mail_seconds") or 150))
    try:
        if hit.get("link"):
            page.goto(hit["link"], wait_until="domcontentloaded", timeout=45000)
        elif hit.get("code"):
            f, b = K.code_field(form.fields), K.press(form.buttons, K.VERIFY_BTN)
            if not f:
                return None
            put(form, f, hit["code"])
            nap(0.5, 1.2)
            if b:
                click(form, b)
            else:
                form.loc(f["n"]).press("Enter")
        else:
            return None
    except Exception:
        log.caught("formfill by_mail")
        return None
    settle(page, 1.5, 3.0)
    report.setdefault("acct", {})["verified"] = True
    return Form(page)


def enter(ctx, page, form, job, report):
    """A sign-in or sign-up page, when the person lets the app keep accounts for them: sign in with the kept password,
    or make the account and keep its password. Returns (the form of the page after it, '') or (None, why it stays theirs)."""
    acc, packet, home = job.get("accounts") or {}, job["packet"], job["home"]
    host, login = packet.get("host") or "", acc.get("login") or ""
    if not (acc and host and login and V.where()):
        return None, ""
    since, tried, made, checked = time.time(), False, False, False
    mine = report.setdefault("acct", {"host": host, "login": login})
    for _ in range(7):
        if form.human:
            return None, "the site asks who is there (a human check) on its sign-in page: that step is yours"
        k = K.kind(form.fields, form.buttons, form.text)
        if not k or (k == "verify" and checked):
            return form, ""
        secret = V.get(home, host)
        try:
            if k == "signin":
                if secret and not tried:
                    tried = True
                    lf, pw = K.login_field(form.fields), K.passwords(form.fields)[0]
                    b = K.press(form.buttons, K.SIGNIN_BTN, also=r"sign in|log ?in|anmelden|connexion|^(continue|next|weiter|submit)$")
                    if not lf or not b:
                        return None, "the sign-in page was not understood"
                    put(form, lf, login); nap(0.3, 0.8)
                    put(form, pw, secret); nap(0.4, 1.0)
                    click(form, b)
                    settle(page, 1.5, 3.0)
                    page = newest(ctx, page)
                    form = Form(page)
                    if K.kind(form.fields, form.buttons, form.text) == "signin":
                        return None, "the password the app keeps for this site was refused there: sign in once yourself in the window"
                    mine["signed_in"] = True
                    continue
                if secret or acc.get("theirs"):
                    return None, "your account on this site has its password with you, not with the app: sign in once yourself in the window"
                b = K.to_signup(form.buttons)
                if not b:
                    return None, "the site wants an account and no way to make one was found on its sign-in page"
                click(form, b)
                settle(page, 1.2, 2.5)
                page = newest(ctx, page)
                nxt = Form(page)
                if K.kind(nxt.fields, nxt.buttons, nxt.text) == "signin" and len(nxt.fields) == len(form.fields):
                    return None, "the site wants an account and the way to make one did not open"
                form = nxt
                continue
            if k == "signup":
                if made:
                    word = "; ".join(form.errors)[:200]
                    return None, "the site did not take the new account" + (": " + word if word else "")
                form, asks = fill(form, packet, report)             # their name, their e-mail and what else it asks, from their facts
                report["asked"] = [x for x in report["asked"] if not re.search(r"password|passwort|kennwort|mot de passe", A.fold(x["field"]))]
                asks = [q for q in asks if not K.own_ask(q)]
                if asks:
                    return None, "making the account asks what only you can answer: " + "; ".join(q["question"] for q in asks)[:240]
                secret = secret or V.new_password()
                if not V.put(home, host, secret):
                    return None, "this computer has no keychain to keep a password in"
                lf = K.login_field(form.fields)
                if lf and not (lf.get("value") or "").strip():
                    put(form, lf, login)
                for pw in K.passwords(form.fields):
                    put(form, pw, secret); nap(0.3, 0.8)
                for c in K.consents(form.fields):
                    tick(form, c["n"])
                b = K.press(form.buttons, K.MAKE_BTN, also=K.SIGNUP_WORDS)
                if not b:
                    return None, "the page to make an account has no button that was understood"
                nap(0.5, 1.2)
                click(form, b)
                settle(page, 2.0, 4.0)
                made, mine["made"] = True, True
                page = newest(ctx, page)
                form = Form(page)
                if re.search(K.EXISTS, form.text) and K.kind(form.fields, form.buttons, form.text) in ("signup", "signin"):
                    V.forget(home, host)
                    mine.pop("made", None)
                    return None, "an account with your e-mail already exists on this site and its password is not with the app: sign in once yourself in the window"
                continue
            if k == "verify":
                checked = True
                got = by_mail(page, form, job, since, report)
                if got is None:
                    return None, "the site sent a code or a link to your e-mail and waits for it" + ("" if acc.get("mail") else " (no mailbox is set up for the app to read it)")
                page, form = newest(ctx, page), got
                continue
        except Exception as ex:
            log.caught("formfill enter")
            return None, "the account step broke: " + str(ex).split("\n")[0][:160]
    return None, "the sign-in did not come to an end"


def theirs(page, form, headed, minutes=8):
    """a step only the person may take (a check that asks who is there, a sign-in): in a window, wait while they take it.
    Returns the page as it is afterwards, or None when the step still stands (or there is no window to take it in)."""
    if not (form.human or wall(form)):
        return form
    if not headed:
        return None
    say("waiting: " + ("the site asks who is there" if form.human else "the site wants you to sign in or make your account") + "; that step is yours, in the window")
    end = time.time() + minutes * 60
    while time.time() < end:
        time.sleep(2)
        if page.is_closed():
            return None
        try:
            form = Form(page)
        except Exception:
            log.caught("formfill theirs")
            continue
        if not (form.human or wall(form)):
            settle(page, 1.0, 2.0)
            return Form(page)
    return None


def seek(context, page):
    """from the page as it is: the form, through at most three buttons that lead to it (posting, "Apply", "Apply manually"). Returns (page, form, why not)"""
    no_cookies(page)
    for step in range(4):
        form = Form(page)
        for _ in range(12):                                         # nothing to fill, press or read yet: some sites draw their page long after it came
            if len(form.real) >= 3 or form.human or wall(form) or form.press("open") or re.search(A.CLOSED, form.text):
                break
            page.wait_for_timeout(1000)
            no_cookies(page)
            form = Form(page)
        if form.human or wall(form):
            return page, form, ""
        if len(form.real) >= 3 and any(f["kind"] == "file" or f.get("type") == "email" or re.search(r"e ?mail", A.fold(f["label"])) for f in form.real):
            return page, form, ""
        if re.search(A.CLOSED, form.text) and not form.press("open"):
            return page, form, "closed"
        b = form.press("open")
        if not b or step == 3:
            return page, form, "closed" if re.search(A.CLOSED, form.text) else "no application form was found on the page" if len(form.text) > 300 else "the site's page stayed empty (some do that to programs): open it yourself"
        before = len(context.pages)
        try:
            tab = b.evaluate("(e) => (e.getAttribute('target') || '') === '_blank'")
            b.click(timeout=6000)
            for _ in range(40 if tab else 0):                       # its new tab comes when the other site answers
                if len(context.pages) > before:
                    break
                page.wait_for_timeout(250)
        except Exception:                                           # something lies over it (a notice of the site): a link can be followed without it
            to = b.evaluate("(e) => (e.tagName === 'A' && /^https?:/.test(e.href)) ? e.href : ''") if b.count() else ""
            if not to:
                log.caught("formfill seek")
                return page, form, "the button to the form could not be pressed"
            page.goto(to, wait_until="domcontentloaded", timeout=45000)
        settle(page, 1.5, 3.0)
        if len(context.pages) > before:
            page = context.pages[-1]
            settle(page)
        no_cookies(page)
    return page, Form(page), "no application form was found on the page"


def outcome(page, seconds, before, headed, his_turn=False):
    """watch the page after the last button (or while the person has it): ('sent', its words) | ('human' | 'code' | 'errors' | 'unsure' | 'gone', what)"""
    end, told, waited = time.time() + seconds, False, 0
    while time.time() < end:
        time.sleep(1.5)
        waited += 1.5
        if page.is_closed():
            return "gone", ""
        try:
            f = Form(page)
        except Exception:
            log.caught("formfill outcome")
            continue
        line = f.sent_line()
        if line and line not in before:
            return "sent", line[:300]
        if f.human or re.search(A.CODE, f.text):
            if not headed:
                return ("human", "a check that asks who is there came up") if f.human else ("code", "the site sent a code to your e-mail and waits for it")
            if not told:
                say("waiting: the window needs you (a human check or a code from your mail)")
                told = True
                end = max(end, time.time() + 600)
            continue
        if not his_turn and waited > 6 and (f.invalid or f.errors):
            return "errors", "; ".join(f.errors)[:300] or f"{f.invalid} fields are marked as wrong"
    return "unsure", ""


def launch(pw, home, headless):
    args = dict(user_data_dir=os.path.join(home, "browser"), headless=headless, viewport={"width": 1280, "height": 900}, accept_downloads=False)
    last = None
    for channel in ("chrome", "msedge", None):            # the browser already on this computer; Playwright's own only when it was installed
        try:
            return pw.chromium.launch_persistent_context(**args, **({"channel": channel} if channel else {}))
        except Exception as ex:
            log.caught("formfill launch")
            last = ex
    raise RuntimeError("no browser could be started (Chrome, Edge, or `python -m playwright install chromium`): " + str(last).split("\n")[0][:160])


def shot(page, folder, name):
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        page.screenshot(path=path, full_page=True)
        return path
    except Exception:
        log.caught("formfill shot")
        return ""


def run(job):
    from playwright.sync_api import sync_playwright
    packet, mode, headed = job["packet"], job["mode"], not job.get("headless")
    report = {"filled": [], "left": [], "asked": [], "traps": 0, "steps": 0}
    out = lambda result, **more: {"result": result, "mode": mode, **report, **more}
    with sync_playwright() as pw:
        ctx = launch(pw, job["home"], not headed)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if mode == "open":                                      # a window for the person: to sign in themselves, once
                page.goto(packet["start_at"], wait_until="domcontentloaded", timeout=45000)
                end = time.time() + int(job.get("wait_minutes", 15)) * 60
                while time.time() < end and any(not p.is_closed() for p in ctx.pages):
                    time.sleep(1.5)
                return {"result": "opened", "mode": mode}
            page, form, why = reach(ctx, page, packet)
            if why == "closed":
                return out("closed", why="the posting is no longer open", at=page.url)
            if why:
                return out("failed", why=why, at=page.url, shot=shot(page, job["shots"], "form-not-found.png"))
            for _ in range(3):                                      # a check, then a sign-in: each is theirs, and after each the form is looked for again
                if not (form.human or wall(form)):
                    break
                check, word = form.human, ""
                if not check and job.get("accounts") and mode != "check":
                    got, word = enter(ctx, page, form, job, report)
                    if got is not None:                             # signed in: back to the posting, where the form now opens
                        page = newest(ctx, page)
                        page, form, why = reach(ctx, page, packet)
                        if why:
                            return out("closed" if why == "closed" else "failed", why="the posting is no longer open" if why == "closed" else why, at=page.url)
                        continue
                if not check and job.get("accounts") and mode == "check":
                    return out("checked", questions=[], has_send=True, widget=False, behind_account=True, at=page.url)
                if theirs(page, form, headed and mode != "check") is None:
                    return out("needs_him", why="the site asks who is there (a human check) before the form: that step is yours" if check else word or "the site wants a sign-in or an account before the form", at="" if page.is_closed() else page.url, account=not check, human=bool(check))
                page = newest(ctx, page)
                page, form, why = seek(ctx, page)
                if why:
                    return out("closed" if why == "closed" else "failed", why="the posting is no longer open" if why == "closed" else why, at=page.url)
            before = {l for l in form.lines if re.search(A.SENT, A.fold(l))}

            def hand(why):
                """in a window, what could not be done is theirs to finish there; this watches for the confirming page"""
                if mode != "review" or page.is_closed():
                    return None
                say("left to you in the window: " + why)
                how, word = outcome(page, int(job.get("wait_minutes", 20)) * 60, before, True, his_turn=True)
                return out("sent", by="him", proof=word, at=page.url, shot=shot(page, job["shots"], "form-sent.png")) if how == "sent" else None
            asks = []
            for step in range(8):
                report["steps"] = step + 1
                say(f"step {step + 1}: {len(form.real)} fields")
                form, more = fill(form, packet, report, dry=(mode == "check"))
                asks += more
                if asks or mode == "check":
                    break
                if form.press("send") and not form.press("next"):
                    break
                nxt = form.press("next")
                if not nxt:
                    break
                nap(0.6, 1.4)
                nxt.click(timeout=8000)
                settle(page, 1.0, 2.0)
                new = Form(page)
                if new.human or wall(new):                          # in the middle of the form: theirs too
                    check, word, was = new.human, "", new
                    new = None
                    if not check and job.get("accounts"):
                        new, word = enter(ctx, page, was, job, report)
                        page = newest(ctx, page)
                    if new is None:
                        new = theirs(page, was, headed)
                    if new is None:
                        return out("needs_him", why="a human check came up in the middle of the form" if check else word or "the site wants a sign-in in the middle of the form", at="" if page.is_closed() else page.url, account=not check, human=bool(check))
                if new.invalid or (new.errors and {f["n"] for f in new.fields} == {f["n"] for f in form.fields} and new.text[:400] == form.text[:400]):
                    why = "the form refused a page: " + ("; ".join(new.errors)[:240] or "fields marked as wrong")
                    pic = shot(page, job["shots"], "form-refused.png")
                    return hand(why) or out("failed", why=why, at=page.url, shot=pic)
                form = new
            if mode == "check":
                return out("checked", questions=asks, has_send=bool(form.press("send") or form.press("next") or form.send_off()), widget=form.widget, at=page.url)
            if asks:
                pic = shot(page, job["shots"], "form-stopped.png")
                return hand("the form asks what only you can answer: " + "; ".join(q["question"] for q in asks)[:300]) or out("asks", questions=asks, at="" if page.is_closed() else page.url, shot=pic)
            send = form.press("send")
            pic = shot(page, job["shots"], "form-before-send.png")
            if not send and form.send_off():
                nap(2.5, 4.0)                                       # some forms wake the button a moment after the last field
                form = Form(page)
                send = form.press("send")
            if not send:
                if form.send_off() and form.widget:
                    return out("needs_him", why="the form has a human check that did not pass by itself: that step is yours", at=page.url, shot=pic, human=True)
                why = "the form is filled but " + ("its send button stays switched off: something required is missing" if form.send_off() else "no button to send it was found")
                return hand(why) or out("failed", why=why, at="" if page.is_closed() else page.url, shot=pic)
            if mode == "dry":
                return out("filled", at=page.url, shot=pic)
            if mode == "review":
                say("the form is filled in the window: read it and press the button yourself")
                try:
                    send.scroll_into_view_if_needed(timeout=3000)
                except Exception:
                    log.caught("formfill run")
                    pass
                how, word = outcome(page, int(job.get("wait_minutes", 20)) * 60, before, True, his_turn=True)
                if how == "sent":
                    return out("sent", by="him", proof=word, at=page.url, shot=shot(page, job["shots"], "form-sent.png"))
                return out("filled", why="the form was filled and left to you; no confirming page was seen" + (" (the window was closed)" if how == "gone" else ""), at="" if page.is_closed() else page.url, shot=pic)
            nap(0.8, 2.0)
            pressed, left = time.time(), []                         # left: what went out after the press. A page that does not trust a browser may swallow it without a word.
            ctx.on("request", lambda r: left.append(r.url) if r.resource_type != "ping" and (r.method != "GET" or r.is_navigation_request()) else None)
            send.click(timeout=8000)
            how, word = outcome(page, 45, before, headed)
            if how == "code" and by_mail(page, Form(page), job, pressed, report) is not None:      # the site mailed a code to confirm the application
                how, word = outcome(page, 45, before, headed)
            after = shot(page, job["shots"], "form-sent.png" if how == "sent" else "form-after-send.png")
            if how == "sent":
                return out("sent", by="auto", proof=word, at=page.url, shot=after)
            if how in ("human", "code") or (how in ("unsure", "errors") and form.widget):
                return out("needs_him", why=(word if how in ("human", "code") else "the form has a human check that did not pass by itself") + "; the application is not confirmed as sent", at=page.url, shot=after, human=how != "code")
            if how == "errors":
                return out("failed", why="the form refused to send: " + word, at=page.url, shot=after)
            if how == "unsure" and not left:
                return out("not_sent", why="the send button was pressed and the page sent nothing: this site does not take a form from this browser. Do this one in your own browser", at=page.url, shot=after)
            return out("unsure", why="the last button was pressed but no confirming page came", at="" if page.is_closed() else page.url, shot=after)
        finally:
            try:
                ctx.close()
            except Exception:
                log.caught("formfill run")
                pass


if __name__ == "__main__":
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    try:
        res = run(job)
    except Exception as ex:
        log.caught("formfill")
        res = {"result": "failed", "why": "the browser run broke: " + str(ex).split("\n")[0][:240]}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))
