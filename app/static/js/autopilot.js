"use strict";
// one posting, and the autopilot. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== one posting
let writeT;
const closePanel = () => { $("panel").classList.remove("on"); $("shade").classList.remove("on"); $("panel").dataset.id = ""; };
// ============================================================== autopilot: applications filled and sent for you
let apT, apWas = "";
const AP_STAGES = [["go", "Ready to go", "Their form can be filled and sent.", "good"], ["questions", "Waiting for an answer", "The form asks something only you can answer. Answered once, it is used on every later form.", "warn"],
  ["needs_you", "Needs you", "A step that is yours: a human check, a sign-in, a code from your mail.", "warn"], ["to_check", "Not looked at yet", "Prepare reads these forms.", ""],
  ["documents", "Need a CV and a letter", "Write them from the posting (open it), then prepare.", ""], ["by_hand", "Yours to apply to", "A job board or a network: a program must not apply there. Prepare looks for the same opening on the employer's own page. Or a system that drops what a program sends: open the posting, its answers are there to copy.", ""]];
function apQuestion(p, q, after) {
  const say = async (value, everywhere) => { await api(`postings/${p.id}/answer`, "POST", { question: q.question, value, everywhere }); toast("Saved"); after(); };
  if (q.theirs) return h("div", { class: "field" }, h("label", {}, q.question), h("div", { class: "small ink2" }, "Only you may type this, on the site itself."));
  if (q.kind === "write") {
    const box = h("textarea", { rows: 5, placeholder: "Your answer, in your words", value: q.draft || "" });
    return h("div", { class: "field" }, h("label", {}, q.question), h("div", {}, box,
      (q.problems || []).length ? h("div", { class: "hint", style: "color:var(--bad)" }, "The draft " + q.problems.join("; ") + ". Correct it before you use it.") : q.draft ? h("div", { class: "hint" }, "Drafted from your facts and checked against them. Read it; it is sent only once you accept it.") : null,
      h("div", { class: "flex", style: "margin-top:8px" }, button(q.draft ? "Use this answer" : "Save my answer", () => { if (!box.value.trim()) throw new Error("Nothing written yet"); return say(box.value.trim(), false); }, "primary sm"),
        S.writer ? button(q.draft ? "Draft again" : "Draft it from my facts", async () => { await api(`postings/${p.id}/draft`, "POST", {}); apWas = "draft"; render(); }, "sm") : null)));
  }
  const inp = (q.options || []).length ? h("select", {}, h("option", { value: "" }, "Choose…"), q.options.map((o) => h("option", { value: o }, o))) : h("input", { type: q.kind === "date" ? "date" : "text", placeholder: "Your answer" });
  if (q.kind === "file" && !(q.options || []).length) return h("div", { class: "field" }, h("label", {}, q.question), h("div", { class: "small ink2" }, "The form wants a paper of yours. Put it in the folder for your own papers (Applying, \"Where things are kept\"), then press Prepare."));
  return h("div", { class: "field" }, h("label", {}, q.question), h("div", {}, h("div", { class: "flex" }, inp, button("Save", () => { if (!inp.value.trim()) throw new Error("Choose or write an answer"); return say(inp.value.trim(), true); }, "sm")),
    q.kind === "file" ? h("div", { class: "hint" }, "The form wants a paper of yours: choose which one. Not in the list? Put it in the folder for your own papers and press Prepare.") : null));
}
async function vAutopilot() {
  const d = await api("autopilot"), c = d.counts, run = d.run, busyNow = !!run.running;
  clearTimeout(apT);
  if (busyNow) { apWas = run.running; apT = setTimeout(() => { if (view === "autopilot") render(); }, 2500); }
  else if (apWas) { apWas = ""; const r = run.last || {}; if (r.say || r.error) toast(r.say || r.error); }
  const tile = (n, label, cls) => h("div", { class: "tile " + (n ? cls || "" : ""), style: "cursor:default" }, h("b", {}, n), h("span", {}, label));
  const start = (what, body, word) => async () => { await api("autopilot/" + what, "POST", body || {}); toast(word); render(); };
  const canGo = d.postings.filter((p) => p.stage === "go" && p.state === "ready").length;
  const who = d.rule ? `A standing rule holds: up to ${d.rule.a_day} a day are sent without asking, until ${d.rule.until} (${d.rule.left_today} left today).`
    : "Each form opens in a window, filled in. You read it and press the last button; nothing is sent without you." + (S.hosted ? " Tell your assistant aloud to send them for you, and they go by themselves." : "");
  const head = h("div", { class: "card" }, h("div", { class: "flex", style: "gap:12px;flex-wrap:wrap" },
      busyNow ? spin(({ prepare: "Preparing", session: "Applying", run: "A whole round", signin: "A window is open for you to sign in" }[run.running] || (String(run.running).startsWith("draft") ? "Drafting answers" : "Filling a form")) + (run.step ? ": " + run.step : "") + "…") : [
        button("Prepare everything", start("prepare", {}, "Looking for the employers' own forms, reading them, drafting answers. A few minutes."), canGo ? "" : "primary"),
        canGo ? button(d.rule ? `Apply to ${canGo} now` : `Open ${canGo} for me to send`, start("session", {}, d.rule ? "Applying, one after the other." : "A window opens for each form: read it and press send."), d.rule ? "primary" : "") : null,
        canGo && !d.rule ? button(`Apply to all ${canGo} for me`, async () => { if (!confirm(`Fill in and send ${canGo} application${canGo > 1 ? "s" : ""} for you now, one after the other? Each accepts that employer's applicant privacy notice in your name.`)) return; await start("session", { send: true }, "Applying for you, one after the other. You can leave this page.")(); }, "primary") : null,
        button("Do a whole round now", start("run", {}, d.rule ? "Looking, scoring, writing, preparing, and sending what your rule covers. This takes a while." : "Looking, scoring, writing and preparing. Nothing is sent. This takes a while."), "")],
      h("div", { class: "spacer" }), h("span", { class: "small ink2" }, `${d.sent_today} sent today · at most ${d.limits.a_day} a day, ${d.limits.per_site_a_day} at one employer`)),
    h("p", { class: "small ink2", style: "margin:12px 0 0" }, who),
    d.stopped.map((x) => h("div", { class: "flex small", style: "gap:10px;margin-top:10px" }, h("span", { style: "flex:1;min-width:0" }, `Nothing is sent alone through ${x.system} since ${x.day}: a form there was ${x.result === "not_sent" ? "not taken" : x.result === "unsure" ? "sent without a confirmation" : "stopped by a human check"}. "Open it for me" still works.`),
      button("Allow it again", async () => { if (!confirm(`Let the app send through ${x.system} again without you at the window?`)) return; const r = await api("autopilot/trust", "POST", { system: x.system }); toast(r.say); render(); }, "sm"))));
  const section = ([key, name, note]) => {
    const ps = d.postings.filter((p) => p.stage === key);
    if (!ps.length) return null;
    const many = key === "documents" && ps.length > 5 && !ui.allDocs, shown = many ? ps.slice(0, 5) : ps;
    const acts = (p) => [p.picture ? h("a", { class: "btn sm quiet", href: `/api/file/${p.id}/${encodeURIComponent(p.picture)}`, target: "_blank", rel: "noopener" }, "Picture of the form") : null,
      key === "go" && p.state === "ready" && !busyNow ? button("Apply for me", () => autoFill(p.id, true), "primary sm") : null,
      key === "go" && p.state === "ready" && !busyNow ? button("Let me read it first", () => autoFill(p.id), "sm quiet") : null,
      key === "needs_you" && p.state !== "fit" && !busyNow ? button("Open it for me", () => autoFill(p.id), "sm") : null,
      key === "documents" && S.writer ? writeBtn(p) : null].filter(Boolean);
    const one = (p) => h("div", { class: "item" }, h("div", { class: "row", onclick: () => openPosting(p.id) }, avatar(p.company),
        h("div", { class: "who" }, h("div", { class: "t1" }, p.title), h("div", { class: "t2" }, p.company + (p.found_own_form ? " · found on the employer's own page" : ""))),
        h("div", { class: "why c3" }, key === "documents" ? "" : p.word || ""), h("div", { class: "tags c3" }),
        h("div", { class: "c4 flex", style: "gap:6px;flex-wrap:nowrap", onclick: (e) => e.stopPropagation() }, ...acts(p)), fitBox(p.fit)),
      p.questions.length ? h("div", { class: "qs" }, p.questions.map((q) => apQuestion(p, q, render))) : null);
    const todo = key === "documents" && S.writer ? ps.filter((p) => !(S.writing || {})[p.id]) : [];
    return [h("div", { class: "flex", style: "margin-top:26px" }, h("h2", { style: "margin:0" }, name + " · " + ps.length), h("div", { class: "spacer" }),
        todo.length > 1 ? button(`Write all ${todo.length}`, async () => { if (!confirm(`Write a CV and a letter for all ${todo.length}? Each takes a minute or two; they are written one after the other.`)) return; for (const p of todo) await api(`postings/${p.id}/write`, "POST").catch((e) => toast(e.message)); toast("Writing them, one after the other."); await render(); pollSoon(); }, "sm") : null),
      h("p", { class: "small ink2", style: "margin:4px 0 10px" }, key === "documents" ? "Write them here; once written, Prepare reads their forms." : note),
      h("div", { class: "list" }, shown.map(one)),
      many ? h("button", { class: "btn quiet sm", style: "margin-top:8px", onclick: () => { ui.allDocs = true; render(); } }, `Show all ${ps.length}`) : null];
  };
  const al = d.alone || {}, set = (what, value, word) => async () => { await api("autopilot/alone", "POST", { what, value }); toast(word); render(); };
  const sw = (on, label, note, flip) => h("div", { class: "flex", style: "gap:12px;align-items:flex-start;flex-wrap:nowrap;margin:14px 0" }, button(on ? "On" : "Off", flip, on ? "primary sm" : "sm"), h("div", { style: "flex:1;min-width:0" }, h("b", {}, label), h("div", { class: "small ink2" }, note)));
  const days = h("select", {}, [7, 14, 30, 45].map((n) => h("option", { value: n, selected: n === 14 }, n + " days"))), aday = h("select", {}, [1, 2, 3, 4, 6, 8, 10].map((n) => h("option", { value: n, selected: n === 3 }, n + " a day")));
  const dailyAt = h("input", { type: "time", value: "07:30", style: "width:auto" });
  const mh = h("input", { type: "text", placeholder: "imap.gmail.com", value: (al.mail || {}).host || "" }), mu = h("input", { type: "text", placeholder: "you@example.org", value: (al.mail || {}).user || "" }), mp = h("input", { type: "password", placeholder: "an app password, not your normal one", autocomplete: "off" });
  const how = h("details", { class: "card", style: "margin-top:14px" }, h("summary", { style: "cursor:pointer;font-weight:650" }, "How much it does alone"),
    sw(!!d.daily, "A round every day", d.daily ? `At ${d.daily.at}: new jobs searched and scored, up to ${d.documents} CVs and letters written, forms got ready, and what you allow below sent. It runs while the app is running; if the computer was off, when the app starts next.` : h("span", {}, "It looks, scores, writes and gets forms ready by itself, at ", dailyAt, ". It uses your Claude or Codex plan. Nothing is sent unless \"Send without asking\" is on."),
      async () => { const r = await api("autopilot/daily", "POST", { at: d.daily ? "off" : dailyAt.value }); toast(r.say); render(); }),
    sw(d.autostart, "Start with the computer", "Without a window, so that the daily round has something to run in.", async () => { const r = await api("autopilot/autostart", "POST", { on: !d.autostart }); toast(r.say); render(); }),
    sw(!!d.rule, "Send without asking", d.rule ? `Up to ${d.rule.a_day} a day until ${d.rule.until}, for your good fits, with the CV and the letter the app wrote. Without it, every form waits for you to press send.` : h("span", {}, "Good fits are sent by themselves, with the CV and the letter the app wrote, which you may not have read: ", aday, " for ", days, ". It ends by itself and you renew it."),
      d.rule ? async () => { await api("rule/stop", "POST", {}); toast("Stopped. Nothing more is sent without you."); render(); }
        : async () => { if (!confirm("Send applications for you without asking each time? They go with the CV and the letter the app wrote from your facts, whether or not you have read them. Each one accepts that employer's applicant privacy notice in your name.")) return; const r = await api("autopilot/rule", "POST", { a_day: +aday.value, days: +days.value }); toast(r.say); render(); }),
    sw(al.accounts, "Make accounts for me", al.keychain ? `Where a career site wants an account, the app makes it with your e-mail and a password of its own, kept in ${al.keychain}, and signs in from then on. Making one accepts that site's terms in your name.` : "This computer has no keychain to keep passwords in (pip install keyring gives it one).",
      async () => { if (!al.accounts && !confirm("Let the app make accounts on employers' career sites in your name? Each one accepts that site's terms for you.")) return; await set("accounts", !al.accounts, al.accounts ? "The app makes no more accounts." : "Accounts are made for you from now on.")(); }),
    sw(al.answers === "checked", "Send drafted answers unread", "What a form asks in writing is drafted from your facts and checked against them. On: a draft that passes goes into the form. Off: you read and accept each one first.",
      set("answers", al.answers === "checked" ? "ask" : "checked", al.answers === "checked" ? "You read each drafted answer first." : "Checked drafts go unread.")),
    h("div", { style: "margin:14px 0 4px" }, h("b", {}, "Confirmation mail"), h("div", { class: "small ink2" }, (al.mail || {}).ready ? `Codes and confirmation links are read from ${al.mail.user}, read-only, and only mail from the site a form is on.` : "Some sites mail a code or a link to confirm. Give the app a mailbox to read them from (read-only), or those steps stay yours. Gmail and Outlook want an app password for this.")),
    h("div", { class: "flex", style: "gap:8px;flex-wrap:wrap" }, mh, mu, mp, button((al.mail || {}).host ? "Save and test" : "Connect", async () => { const r = await api("autopilot/mail", "POST", { host: mh.value.trim(), user: mu.value.trim(), password: mp.value }); mp.value = ""; toast(r.say); render(); }, "sm"),
      (al.mail || {}).host ? button("Forget it", async () => { const r = await api("autopilot/mail", "POST", { host: "" }); toast(r.say); render(); }, "sm quiet") : null),
    h("p", { class: "small ink2", style: "margin:12px 0 0" }, "A check that asks who is there (a CAPTCHA) is always yours: the app stops there and tells you."));
  return [h("h1", {}, "Autopilot"), h("p", { class: "ink2" }, "Your applications, filled in from your profile and sent for you where an employer's own form allows it."),
    head, how,
    ...(d.postings.length ? AP_STAGES.map(section).flat(3).filter(Boolean) : [h("div", { class: "empty" }, "No open posting yet. Find jobs first.")]),
    h("details", { style: "margin-top:18px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "How it behaves on an employer's site"),
      h("ul", { class: "small ink2" }, ["It is an ordinary browser with nothing disguised, typing at a person's pace.", "It fills only what a person can see. A field hidden from people is a trap for programs and is left alone.",
        "A check that asks who is there (a CAPTCHA) is always yours: it stops and tells you. A sign-in or a code from your mail is yours too, unless you let the app do those above.", "Few forms, far apart. Never LinkedIn or a job board's own apply button: your account there matters more than one application.",
        "Nothing is guessed: what is typed comes from your profile, your answers, or an answer you accepted."].map((t) => h("li", {}, t))))];
}

// what the CV says in other words than their facts, each beside their own words, and what it leaves out
function besideFacts(b) {
  if (!b || !(b.reworded.length || b.not_printed.length)) return null;
  return h("details", { style: "margin-top:10px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, `The CV beside your facts: ${b.reworded.length} reworded, ${b.not_printed.length} left out`),
    b.reworded.map((x) => h("div", { class: "block small" }, h("div", { class: "muted" }, x.role), h("div", {}, x.now), h("div", { class: "ink2", style: "margin-top:4px" }, "Yours: " + x.was))),
    b.not_printed.length ? h("ul", { class: "small ink2", style: "padding-left:18px" }, b.not_printed.map((x) => h("li", {}, x))) : null);
}

async function openPosting(id, again) {
  const panel = $("panel"), scroll = again && panel.querySelector(".body") ? panel.querySelector(".body").scrollTop : 0;
  let p;
  try { p = await api("postings/" + id); } catch (e) { toast(e.message); return; }
  const act = (label, fn, cls) => button(label, async () => { await fn(); closePanel(); render(); }, cls);
  const applyUrl = safeUrl((p.apply || {}).url) || safeUrl(p.url), byHand = (p.next || {}).key === "by_hand";
  const word = (p.files || []).some((f) => /\.docx$/i.test(f)), docs = (p.files || []).filter((f) => /\.(pdf|docx)$/i.test(f)).map((f) => h("a", { class: "btn", href: `/api/file/${p.id}/${encodeURIComponent(f)}`, target: "_blank", rel: "noopener" }, /_CV\.docx$/i.test(f) ? "CV (your file)" : /_CV\.pdf$/i.test(f) ? (word ? "CV as a PDF, drawn" : "CV") : "Letter"));
  const w = p.writing || {}, canWrite = ["fit", "ready", "needs_him"].includes(p.state);
  const writeBox = canWrite ? h("div", { class: "card", style: "margin-bottom:14px" }, h("div", { class: "flex", style: "gap:12px" },
      docs.length ? [h("b", {}, "Your documents"), docs, p.folder ? button("Folder", () => api(`postings/${p.id}/open-folder`, "POST"), "quiet") : null, h("div", { class: "spacer" })] : null,
      w.running ? spin((w.step || "working") + (w.try > 1 ? ` (try ${w.try})` : "") + "… a minute or two")
        : S.writer ? button(docs.length ? "Write them again" : "Write the CV and the letter", async () => { await api(`postings/${p.id}/write`, "POST"); openPosting(p.id); pollSoon(); }, docs.length ? "" : "primary")
        : h("span", { class: "small muted" }, "Needs an AI: choose one under Profile, The AI."),
      !docs.length && !w.running && S.writer ? h("span", { class: "small muted" }, "From your facts only, checked word by word.") : null),
    !w.running && w.error ? h("p", { class: "small", style: "color:var(--bad);margin:10px 0 0" }, w.error) : null,
    !w.running && (w.refused || []).length ? h("ul", { class: "small muted", style: "margin:6px 0 0;padding-left:18px" }, w.refused.slice(0, 6).map((x) => h("li", {}, x))) : null,
    !w.running && docs.length ? besideFacts(p.cv_beside_facts) : null) : null;
  if (w.running) { clearTimeout(writeT); writeT = setTimeout(() => { if (panel.classList.contains("on") && panel.dataset.id === p.id) openPosting(p.id, true); }, 2500); }
  panel.dataset.id = p.id;
  const facts = h("dl", { class: "kv" }, h("dt", {}, "Status"), h("dd", {}, p.state === "applied" ? stageChip(p) : stateChip(p.state)), h("dt", {}, "How to apply"), h("dd", {}, viaChip(p)),
    p.why ? [h("dt", {}, "Why"), h("dd", {}, p.why)] : null, p.judged_by ? [h("dt", {}, "Scored by"), h("dd", {}, p.judged_by)] : null, p.written_by ? [h("dt", {}, "Written by"), h("dd", {}, p.written_by)] : null, p.needs ? [h("dt", {}, "Needs you"), h("dd", {}, p.needs)] : null,
    p.auto ? [h("dt", {}, "The form"), h("dd", {}, AUTO_WORD[p.auto.result] || p.auto.result, p.auto.why ? " · " + p.auto.why : "", (p.auto.questions || []).length ? " · asks: " + p.auto.questions.join("; ") : "", " (" + p.auto.at + ")")] : null,
    p.applied_on ? [h("dt", {}, "Applied"), h("dd", {}, p.applied_on + (p.by ? " · " + p.by : ""))] : null, p.proof ? [h("dt", {}, "Proof"), h("dd", {}, p.proof)] : null,
    h("dt", {}, "Found"), h("dd", {}, day(p.found) + " on " + (p.source || "?") + (p.published ? " · posted " + p.published : "")));
  const note = h("textarea", { placeholder: "A note of your own", value: p.note || "", rows: 2 });
  note.addEventListener("change", async () => { await api(`postings/${p.id}/note`, "POST", { note: note.value }); toast("Note saved"); });
  panel.replaceChildren(
    h("div", { class: "head" }, fitBox(p.fit, true), h("div", { style: "flex:1;min-width:0" }, h("div", { style: "font-weight:650;font-size:17px" }, p.title), h("div", { class: "t2" }, p.company + (p.location ? " · " + p.location : ""))), h("button", { class: "btn quiet", onclick: closePanel, "aria-label": "Close" }, "✕")),
    h("div", { class: "body" }, trackBox(p), writeBox, scoreBars(p) ? h("div", { class: "card", style: "margin:0 0 14px" }, scoreBars(p)) : null, facts, h("h3", {}, "Your note"), note,
      S.rubric.length ? h("details", { style: "margin-top:14px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "Score it yourself"), h("div", { style: "margin-top:10px" }, judgeForm(p.id, p.scores, () => { closePanel(); render(); }))) : null,
      (p.to_copy || []).length ? h("details", { style: "margin-top:10px", open: byHand }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "Your answers, to copy into a form"),
        byHand ? h("p", { class: "small ink2" }, p.next.word + ".") : null,
        p.to_copy.map((x) => h("div", { class: "flex small", style: "gap:10px;margin-top:6px;flex-wrap:nowrap" }, h("span", { class: "muted", style: "width:34%" }, x.what), h("span", { style: "flex:1;min-width:0;overflow-wrap:anywhere" }, x.say), button("Copy", async () => { await navigator.clipboard.writeText(x.say); toast("Copied"); }, "sm quiet")))) : null,
      p.site_notes ? h("details", { style: "margin-top:10px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "What is known about this careers site"), h("div", { class: "posting small" }, p.site_notes.replace(/<!--.*?-->\s*/s, ""))) : null,
      h("h3", {}, "The posting"), h("div", { class: "posting" }, p.text || "(no text was kept)")),
    h("div", { class: "foot" }, applyUrl ? h("a", { class: "btn " + (p.state === "ready" ? "primary" : ""), href: applyUrl, target: "_blank", rel: "noopener noreferrer" }, p.state === "ready" ? "Apply on their site" : "Open the posting") : null,
      p.state === "ready" && !byHand ? button("Fill in the form for me", () => autoFill(p.id)) : null,
      p.state !== "applied" ? act("I applied", async () => { await api(`postings/${p.id}/applied`, "POST", {}); toast("Marked as applied"); }) : null, h("div", { class: "spacer" }),
      p.state === "applied" ? null : p.state !== "skipped" ? act("Not for me", async () => { const why = prompt("Why not? (helps with the next ones)", ""); if (why === null) throw new Error("Left as it was"); await api(`postings/${p.id}/decline`, "POST", { why }); toast("Passed over"); }, "quiet danger") : act("Restore", async () => { await api(`postings/${p.id}/restore`, "POST"); toast("Back to be scored"); })));
  panel.classList.add("on"); $("shade").classList.add("on"); $("shade").onclick = closePanel;
  if (scroll) panel.querySelector(".body").scrollTop = scroll;
  if (again && !w.running) { toast(w.error ? "It could not be written" : "The CV and the letter are written"); render(); }
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closePanel(); });

function addPosting() {
  const panel = $("panel");
  const f = { title: h("input", { type: "text" }), company: h("input", { type: "text" }), location: h("input", { type: "text" }), url: h("input", { type: "url" }), text: h("textarea", { style: "min-height:260px", placeholder: "Paste the whole posting here" }) };
  panel.replaceChildren(h("div", { class: "head" }, h("div", { style: "flex:1;font-weight:650;font-size:17px" }, "A posting you found"), h("button", { class: "btn quiet", onclick: closePanel }, "✕")),
    h("div", { class: "body" }, ["title", "company", "location", "url"].map((k) => field({ title: "Role", company: "Company", location: "Where", url: "Its address" }[k], f[k])), h("h3", {}, "Its text"), f.text),
    h("div", { class: "foot" }, button("Add", async () => { const r = await api("postings", "POST", Object.fromEntries(Object.entries(f).map(([k, el]) => [k, el.value.trim()])));
      toast(r.already ? "That one is already here" : r.state === "skipped" ? "Passed over at once: " + r.why : "Added"); closePanel(); if (r.state === "new" && S.writer) await api("judge", "POST").catch(() => {}); render(); pollSoon(); }, "primary")));
  panel.classList.add("on"); $("shade").classList.add("on"); $("shade").onclick = closePanel; f.title.focus();
}
async function startSearch(region) { await api("search", "POST", { region, judge: true }); toast("Searching… this takes a few minutes"); await render(); pollSoon(); }
