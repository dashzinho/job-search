"use strict";
// ============================================================== small tools
// Everything from a posting or a document is text from outside: it only ever goes in as text, never as markup.
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (k === "checked" || k === "disabled" || k === "selected") el[k] = !!v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
const $ = (id) => document.getElementById(id);
async function api(path, method = "GET", body) {
  const r = await fetch("/api/" + path, { method, headers: method !== "GET" ? { "Content-Type": "application/json", "X-Jobs": "1" } : {}, body: method === "GET" ? undefined : JSON.stringify(body || {}) });
  const d = await r.json().catch(() => ({ ok: false, error: "the app did not answer properly" }));
  if (!r.ok || d.ok === false) throw new Error(d.error || "something went wrong");
  return d;
}
let toastT;
function toast(msg) { const t = $("toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("on"), 3600); }
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
const day = (t) => (t ? new Date(t * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "");
const fitClass = (f, min) => (f === null || f === undefined ? "" : f >= min + 8 ? "a" : f >= min ? "b" : "c");
const fitBox = (f, big) => { const none = f === null || f === undefined; return h("div", { class: "ring " + fitClass(f, S.min_fit) + (big ? " big" : ""), style: `--v:${none ? 0 : Math.round(f)}`, title: none ? "Not scored yet" : "Fit " + Math.round(f) + " of 100" }, h("span", {}, none ? "–" : Math.round(f))); };
const avatar = (name) => { let x = 0; for (const ch of String(name || "?")) x = (x * 31 + ch.charCodeAt(0)) % 360; return h("div", { class: "av", style: `--h:${x}`, "aria-hidden": "true" }, (String(name || "").replace(/[^A-Za-z\u00c0-\u024f0-9]/g, "")[0] || "?").toUpperCase()); };
const ICONS = { autopilot: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM10 8.5v7l6-3.5z", today: "M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10", shortlist: "M5 6h14M5 12h14M5 18h9", pipeline: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z", passed: "M5 5l14 14M19 5 5 19", sources: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18", profile: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20c1.2-3.500 4-5 7.5-5s6.3 1.5 7.5 5", spark: "M12 3l1.800 5.2L19 10l-5.2 1.800L12 17l-1.800-5.2L5 10l5.2-1.800z" };
function icon(name) { const el = document.createElement("span"); el.className = "ic"; el.innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICONS[name] || ""}"/></svg>`; return el; }
const STATE = { new: "To score", fit: "A fit", ready: "Documents ready", needs_him: "Needs you", applied: "Applied", skipped: "Passed over", failed: "Failed" };
const stageChip = (p) => h("span", { class: "chip " + ({ replied: "warn", interview: "blue", offer: "good", closed: p.outcome === "accepted" ? "good" : "" }[p.stage] || "") }, p.stage === "closed" ? "Closed" + (p.outcome ? ": " + p.outcome : "") : ((S.stages.find((s) => s.key === p.stage) || {}).name || "Applied"));
const lastMove = (p) => { const hst = p.history || []; return (hst[hst.length - 1] || {}).at || p.applied_on || ""; };
const shortDay = (iso) => { const d = new Date(String(iso).slice(0, 10) + "T12:00:00"); return isNaN(d) ? String(iso || "") : d.toLocaleDateString(undefined, { day: "numeric", month: "short" }); };
const sentLine = (p) => p.stage === "interview" && p.when ? "Interview " + shortDay(p.when) : p.stage === "closed" ? "closed " + shortDay(lastMove(p)) : "sent " + shortDay(p.applied_on) + (p.waiting_days ? " · " + p.waiting_days + (p.waiting_days === 1 ? " day" : " days") + " without news" : "");
const AUTO_WORD = { sent: "sent", filled: "filled, not sent", asks: "stopped at a question", needs_him: "needs you", failed: "could not be filled", unsure: "pressed send, no confirmation seen", checked: "looked at" };
let autoT;
async function autoFill(id, send) {
  if (send && !confirm("Fill in and send this application for you now? It accepts the employer's applicant privacy notice in your name.")) return;
  try { await api(`postings/${id}/auto`, "POST", send ? { send: true } : {}); } catch (e) { toast(e.message); return; }
  toast(send ? "Applying for you. It takes a minute or two; you can leave this page." : "A browser window opens with the form filled in. Read it, then press the last button yourself.");
  clearInterval(autoT);
  autoT = setInterval(async () => {
    const a = await api("auto").catch(() => null);
    if (!a || a.running) return;
    clearInterval(autoT);
    const r = a.last || {};
    toast(r.say || r.error || "Done");
    await refresh(); render();
    if (view === "autopilot") return;
    if ($("panel").classList.contains("on") && $("panel").dataset.id === id) openPosting(id, true);
  }, 3000);
}
const stateChip = (s) => h("span", { class: "chip " + ({ applied: "good", ready: "blue", needs_him: "warn", failed: "bad" }[s] || "") }, STATE[s] || s);
const viaChip = (p) => h("span", { class: "chip " + (p.apply_tier === 0 ? "good" : p.apply_tier === 3 ? "warn" : ""), title: p.apply_via }, String(p.apply_via || "").split(" (")[0].split(",")[0]);
const spin = (text) => h("span", { class: "small ink2" }, h("span", { class: "spin" }), text);
const busy = (btn, fn) => async () => { btn.disabled = true; try { await fn(); } catch (e) { toast(e.message); } btn.disabled = false; };
function button(label, fn, cls) { const b = h("button", { class: "btn " + (cls || "") }, label); b.addEventListener("click", busy(b, fn)); return b; }

// ============================================================== state of the page
let S = null;                                   // /api/summary
let view = location.hash.slice(1).split("/")[0] || "today";
const ui = { sort: "fit", q: "", passedQ: "", places: [], tab: location.hash.split("/")[1] || "about", said: null, asking: false };
const VIEWS = [["today", "Today"], ["shortlist", "Jobs"], ["autopilot", "Autopilot"], ["pipeline", "Applications"], ["sources", "Sources"], ["profile", "Profile"]];
const HOME_OF = { passed: "shortlist", judge: "shortlist" };          // pages that belong under one of the five
const setupLeft = () => S.setup_to_do.filter((t) => t.area !== "sources" || true);
const areaOpen = (a) => S.setup_to_do.some((t) => t.area === a);

function nav() {
  const c = S.counts, n = { shortlist: c.fit + c.ready + c.needs_him, pipeline: S.in_progress || undefined };
  $("nav").replaceChildren(...VIEWS.map(([k, name]) => h("button", { class: (HOME_OF[view] || view) === k ? "on" : "", onclick: () => go(k) }, icon(k), h("span", { class: "lbl" }, name), n[k] !== undefined ? h("span", { class: "n" }, n[k]) : null,
    k === "profile" && (S.setup_to_do.length || S.proposals.length) ? h("span", { class: "dot" }) : null)));
}
function go(v, tab) { view = v; if (tab) ui.tab = tab; location.hash = v === "profile" ? v + "/" + ui.tab : v; window.scrollTo(0, 0); render(); }
window.addEventListener("hashchange", () => { const [v, t] = location.hash.slice(1).split("/"); if (v && (v !== view || (t && t !== ui.tab))) { view = v; if (t) ui.tab = t; render(); } });

async function refresh() { S = await api("summary"); nav(); if (S.update) $("theme").title = `Light or dark · version ${S.update.version}`; }
const DRAW = { autopilot: vAutopilot, today: vToday, shortlist: vShortlist, pipeline: vPipeline, judge: vJudge, passed: vPassed, sources: vSources, profile: vProfile };
async function render() {
  try {
    await refresh();
    const body = await (DRAW[view] || vToday)();
    $("main").replaceChildren(...[assistant(), body].flat().filter(Boolean));
    chat.sync();
  } catch (e) { $("main").replaceChildren(h("div", { class: "empty" }, "The app is not answering: " + e.message)); }
}

// ============================================================== the assistant: say what you want
function working() {
  const out = [];
  if (S.search.running) out.push(spin(`Searching: ${S.search.step || "…"} · ${S.search.found} new`));
  if ((S.judging || {}).running) out.push(spin("Scoring: " + (S.judging.step || "…")));
  if ((S.sourcing || {}).running) out.push(spin("Looking for places that fit you: " + (S.sourcing.step || "…")));
  const w = Object.keys(S.writing || {}).length; if (w) out.push(spin(`Writing ${w === 1 ? "a CV and a letter" : w + " CVs and letters"}…`));
  for (const k of ["profile", "criteria"]) if ((S.drafts[k] || {}).running) out.push(spin(k === "profile" ? "Reading your documents…" : "Working out your search…"));
  return out;
}
const anythingRunning = () => S && (S.search.running || (S.sourcing || {}).running || (S.judging || {}).running || Object.keys(S.writing || {}).length || ["profile", "criteria"].some((k) => (S.drafts[k] || {}).running));
function assistant() {
  if (!S.writer) return view === "today" ? h("div", { class: "card flex", style: "gap:12px;margin-bottom:16px;flex-wrap:wrap" }, h("div", { style: "flex:1;min-width:220px" }, h("b", {}, "Choose the AI it works with"), h("div", { class: "small ink2" }, "It scores jobs, writes your letters and talks with you. Your Claude or ChatGPT plan, a key, or a free model on this computer. Until then everything works by hand.")),
    h("button", { class: "btn primary", onclick: () => go("profile", "ai") }, "Choose")) : null;
  return null;
}

function profileProposal(prop, after) {
  const pf = JSON.parse(JSON.stringify(prop.facts || {})), pp = JSON.parse(JSON.stringify(prop.projects || {})); const st = { style: prop.style || "" };
  return h("div", { class: "card proposal" }, h("h3", { style: "margin-top:0" }, "A draft of your profile"), h("p", { class: "small ink2" }, "Nothing is kept until you accept. Correct what is wrong: after this, only what stands here may be said about you."),
    (prop.questions || []).length ? h("div", { class: "block" }, h("b", { class: "small" }, "Worth checking"), h("ul", { class: "small ink2", style: "margin:4px 0 0;padding-left:18px" }, prop.questions.map((q) => h("li", {}, q)))) : null,
    factsEditor(pf, pp), h("h3", {}, "How you write (seen in your documents)"), bindArea(st, "style", { rows: 5 }),
    h("div", { class: "flex", style: "margin-top:14px" }, button("Accept as my profile", async () => { if (!pf.name) throw new Error("Your name is missing."); await api("accept/profile", "POST", { facts: pf, projects: pp, style: st.style, layout: prop.layout || {} }); toast("Your profile is set"); await after(); }, "primary")));
}
function criteriaProposal(prop, after) {
  const pc = JSON.parse(JSON.stringify(prop));
  return h("div", { class: "card proposal" }, h("h3", { style: "margin-top:0" }, "A draft of your search and scoring"), h("p", { class: "small ink2" }, "From what you said. Nothing is kept until you accept; change anything that is not you."),
    (prop.questions || []).length ? h("div", { class: "block" }, h("b", { class: "small" }, "It was not sure about"), h("ul", { class: "small ink2", style: "margin:4px 0 0;padding-left:18px" }, prop.questions.map((q) => h("li", {}, q))), h("div", { class: "hint" }, "Just correct the draft where the answer matters.")) : null,
    criteriaEditor(pc), h("div", { class: "flex", style: "margin-top:14px" }, button("Accept", async () => { delete pc.questions; delete pc.made; await api("accept/criteria", "POST", pc); toast("Your search is set"); await refresh();
      if (S.counts.fit + S.counts.skipped > 0 && confirm("Score the postings you already have again under this?")) { await api("rejudge", "POST", {}); await api("judge", "POST").catch(() => {}); } await after(); }, "primary")));
}

// ============================================================== the conversation: a column on the right of every page
// While you are being set up, and on Profile, what you say is about you (it comes back as drafts to accept).
// Everywhere else it is an order or a question about your jobs.
const chat = { el: null, input: null, busy: false, said: "", T: null, I: null, local: [], sig: "", props: null };
const talkMode = () => (view === "profile" || S.setup_to_do.length || S.proposals.length ? "about" : "do");
const STARTERS = ["What needs me?", "Find new jobs", "Write the CV for the top three"];
function dockOpen(on) { document.body.classList.toggle("dock-open", on); localStorage.setItem("jobs-dock", on ? "1" : "0"); if (on) { chat.load(); setTimeout(() => chat.input && chat.input.focus(), 0); } }
function buildDock() {
  const AREAS = [["about", "About you"], ["want", "What you want"], ["applying", "Forms"], ["sources", "Where to look"]];
  const steps = h("div", { class: "steps" }), talk = h("div", { class: "chat", "aria-live": "polite" }), chips = h("div", { class: "chips" }), work = h("div", { class: "working" }), hint = h("div", { class: "small muted" });
  chat.input = h("textarea", { rows: 1, "aria-label": "Your message" });
  chat.input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); chat.send(); } });
  chat.input.addEventListener("input", () => { chat.input.style.height = "auto"; chat.input.style.height = Math.min(160, chat.input.scrollHeight) + "px"; });
  const pick = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.txt,.md", style: "display:none" });
  const bubble = (t) => h("div", { class: "turn " + (t.who === "app" ? "app" : "you") + (t.event ? " event" : "") }, t.text, (t.did || []).length ? h("div", { class: "did" }, t.did.join(" · ")) : null);
  chat.paint = (force) => {
    const I = chat.I; if (!I) return;
    const mode = talkMode(), setup = S.setup_to_do.length > 0;
    const drafting = I.drafting.profile ? "Drafting your profile…" : I.drafting.criteria ? "Working out your search…" : I.drafting.sources ? "Looking for places that fit you: " + I.drafting.sources + "…" : "";
    const all = []; I.turns.forEach((t, i) => { chat.local.filter((l) => l.after === i).forEach((l) => all.push(l)); all.push(t); }); chat.local.filter((l) => l.after >= I.turns.length).forEach((l) => all.push(l));
    const last = all[all.length - 1] || {};
    const sig = JSON.stringify([all.length, last.text, chat.busy, chat.said, drafting, mode, setup, I.open, working().map((w) => w.textContent)]);
    if (sig === chat.sig && !force) return; chat.sig = sig;
    hint.textContent = setup ? "Setting you up" : mode === "about" ? "About you: changes come back as a draft" : "Ask, or say what to do";
    chat.input.placeholder = mode === "about" ? "Write here, or drop a file…" : "Ask or tell me what to do…";
    steps.replaceChildren(...(setup ? AREAS.map(([a, name]) => { const open = I.open.includes(a), now = I.open[0] === a; return h("span", { class: "st " + (open ? (now ? "now" : "") : "done") }, h("i", {}, open ? "" : "✓"), name); }) : []));
    const near = talk.scrollHeight - talk.scrollTop - talk.clientHeight < 140 || force;
    talk.replaceChildren(...[...all.map(bubble), chat.busy && chat.said ? h("div", { class: "turn you" }, chat.said) : null,
      chat.busy ? h("div", { class: "turn app dots" }, h("i"), h("i"), h("i")) : drafting ? h("div", { class: "turn app" }, spin(drafting)) : null].filter(Boolean));
    if (near || chat.busy) { talk.scrollTop = talk.scrollHeight; requestAnimationFrame(() => { talk.scrollTop = talk.scrollHeight; }); }
    const offered = chat.busy || drafting ? [] : mode === "about" ? (last.who === "app" ? last.chips || [] : []) : STARTERS;
    chips.replaceChildren(...offered.map((c) => h("button", { onclick: () => { chat.input.value = c; chat.send(); } }, c)));
    work.replaceChildren(...working());
    const props = JSON.stringify([(I.proposals.profile || {}).made, (I.proposals.criteria || {}).made]);       // a draft arrived or went: the page shows it
    if (chat.props !== null && props !== chat.props && (view === "today" || view === "profile") && !typing()) { chat.props = props; render(); } else chat.props = props;
    clearTimeout(chat.T); if (drafting) chat.T = setTimeout(chat.load, 2500);
  };
  chat.load = async () => { if (!S || !S.writer) return; try { chat.I = await api("interview"); chat.paint(); } catch (e) { /* the next look will do */ } };
  chat.send = async () => {
    const text = chat.input.value.trim(); if (!text || chat.busy || !chat.I) return;
    chat.input.value = ""; chat.input.style.height = "auto"; chat.busy = true;
    if (talkMode() === "about") {
      chat.said = text; chat.paint(true);
      try { chat.I = await api("interview", "POST", { text }); chat.busy = false; chat.said = ""; await refresh(); chat.paint(true); if (view === "today" || view === "profile" || view === "sources") { if (!typing()) await render(); } pollSoon(); }
      catch (e) { chat.busy = false; chat.said = ""; chat.input.value = text; toast(e.message); chat.paint(true); }
    } else {
      const after = chat.I.turns.length; chat.local.push({ who: "you", text, after }); chat.paint(true);
      try { const r = await api("ask", "POST", { text }); chat.local.push({ who: "app", text: r.say || "Done.", did: r.did || [], after }); chat.busy = false; if (r.q) ui.q = r.q;
        if (r.view && r.view !== view) go(r.view); else await render(); pollSoon(); }
      catch (e) { chat.local.push({ who: "app", text: "That did not work: " + e.message, after }); chat.busy = false; }
      chat.paint(true);
    }
    chat.input.focus();
  };
  const upload = async (files) => { if (!files.length || chat.busy) return; const names = []; chat.busy = true; chat.said = "Reading " + files.map((f) => f.name).join(", ") + "…"; chat.paint(true);
    for (const f of files) { try { const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.onerror = no; r.readAsDataURL(f); }); await api("materials", "POST", { name: f.name, data }); names.push(f.name); } catch (e) { toast(f.name + ": " + e.message); } }
    if (names.length) { try { chat.I = await api("interview/files", "POST", { names }); } catch (e) { toast(e.message); } }
    chat.busy = false; chat.said = ""; pick.value = ""; await refresh(); chat.paint(true); if ((view === "today" || view === "profile") && !typing()) await render(); pollSoon(); };
  pick.addEventListener("change", () => upload([...pick.files]));
  const el = $("dock");
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("over"); });
  el.addEventListener("dragleave", (e) => { if (!el.contains(e.relatedTarget)) el.classList.remove("over"); });
  el.addEventListener("drop", (e) => { e.preventDefault(); el.classList.remove("over"); upload([...e.dataTransfer.files]); });
  el.replaceChildren(
    h("div", { class: "dockhead" }, h("span", { class: "logo sm" }, icon("spark")), h("div", {}, h("b", {}, "Assistant"), hint), h("div", { class: "spacer" }),
      h("button", { class: "btn quiet sm", title: "Hide the conversation", "aria-label": "Hide the conversation", onclick: () => dockOpen(false) }, "✕")),
    steps, talk, work, chips,
    h("div", { class: "say" }, h("button", { class: "clip", title: "Add a file: your CV, letters, notes (PDF, Word, text)", "aria-label": "Add a file", onclick: () => pick.click() }, "+"), pick, chat.input, h("button", { class: "send", "aria-label": "Send", onclick: () => chat.send() }, "↑")),
    h("div", { class: "dockfoot" }, "Everything stays on this computer."),
    h("div", { class: "dropnote" }, "Drop your files here"));
  $("dockfab").onclick = () => dockOpen(true);
  $("dockfab").replaceChildren(icon("spark"));
  chat.el = el;
}
chat.sync = () => {                       // after every look at the app: is there a conversation to show, and is it up to date
  document.body.classList.toggle("has-dock", !!S.writer);
  if (!S.writer) return;
  if (!chat.el) { buildDock(); const saved = localStorage.getItem("jobs-dock"); document.body.classList.toggle("dock-open", saved === null ? innerWidth >= 1100 : saved === "1" && innerWidth >= 1100); }
  for (const [k, name] of [["search", "The search"], ["judging", "The scoring"]]) {             // work that just ended says how it went, in the conversation
    const w = S[k] || {}, was = chat["was-" + k];
    chat["was-" + k] = !!w.running;
    if (was && !w.running && chat.I) { chat.local.push({ who: "app", text: name + " is finished. " + (w.error ? "It failed: " + w.error : w.say || ""), after: chat.I.turns.length }); chat.sig = ""; }
  }
  if (!chat.busy) chat.load();
};

// ============================================================== today: what is next
function hello() { const hr = new Date().getHours(); return (hr < 5 ? "Good evening" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening") + (S.name ? ", " + S.name : "") + "."; }
function row(p, extra) {
  return h("div", { class: "row", onclick: () => openPosting(p.id) }, avatar(p.company),
    h("div", { class: "who" }, h("div", { class: "t1" }, p.title), h("div", { class: "t2" }, p.company + (p.location ? " · " + p.location : ""))),
    h("div", { class: "why c3" }, p.state === "applied" ? sentLine(p) : p.state === "needs_him" && p.needs ? "Needs you: " + p.needs : p.why || ""),
    h("div", { class: "tags c3" }, p.state === "applied" ? stageChip(p) : [p.state !== "fit" ? stateChip(p.state) : null, viaChip(p)]),
    h("div", { class: "c4", onclick: (e) => extra && e.stopPropagation() }, extra || null),
    fitBox(p.fit));
}
function scoreBars(p) {
  if (!p.scores) return null;
  return h("div", { class: "bars" }, S.rubric.filter((d) => d.key in p.scores).map((d) => h("div", { class: "barline" }, h("span", {}, d.name || d.key), h("div", { class: "track" }, h("i", { style: `width:${p.scores[d.key] * 10}%` })), h("span", {}, p.scores[d.key]))));
}
const writeBtn = (p, label) => { const w = (S.writing || {})[p.id]; return w ? spin("writing…") : button(label || "Write CV and letter", async () => { await api(`postings/${p.id}/write`, "POST"); toast("Writing: a minute or two"); await render(); pollSoon(); }, "sm"); };

async function vToday() {
  const c = S.counts, out = [h("h1", {}, hello())];
  if (S.update && S.update.new) out.push(h("div", { class: "card flex", style: "gap:12px;margin-bottom:16px;flex-wrap:wrap" }, h("div", { style: "flex:1;min-width:220px" }, h("b", {}, "A new version is out"), h("div", { class: "small ink2" }, S.update.say + " Your data stays as it is.")),
    S.update.how === "git" ? button("Update now", async () => { const r = await api("update", "POST"); toast(r.say); setTimeout(() => location.reload(), 6000); }, "primary")
      : h("a", { class: "btn primary", href: S.update.download, target: "_blank", rel: "noopener" }, "Download it")));
  const left = S.setup_to_do;
  if (left.length || S.proposals.length) {
    const steps = [["about", "About you", "Give it your CV, letters you wrote, or a few notes. It drafts your profile; you correct it."],
      ["want", "What you are looking for", "Say it in your own words. It works out the searches and how each posting is scored."],
      ["applying", "What application forms ask", "Work permit, notice period, salary: asked once, used on every form."],
      ["sources", "Where to look", "The built-in job boards, and any site you already search on."]];
    const firstOpen = steps.find(([a]) => areaOpen(a));
    out.push(h("p", { class: "ink2" }, S.writer ? "A few things to settle before it can look for you. Answer the questions on the right in your own words, or drop your CV there; or open a step and fill it in yourself." : "A few things to settle before it can look for you. About ten minutes."),
      h("div", { class: "card" }, steps.map(([a, name, what], i) => { const open = areaOpen(a), now = firstOpen && firstOpen[0] === a;
        return h("div", { class: "step " + (open ? (now ? "now" : "") : "done"), style: i ? "margin-top:16px" : "" }, h("div", { class: "num" }, open ? i + 1 : "✓"),
          h("div", { class: "body" }, h("h3", {}, name), h("div", { class: "small ink2" }, what)),
          h("button", { class: "btn " + (now ? "primary" : ""), onclick: () => (a === "sources" ? go("sources") : go("profile", a)) }, open ? (now ? "Start" : "Open") : "Change")); })));
    if (S.writer && S.proposals.length) { const I = await api("interview"), after = async () => { await refresh(); await chat.load(); window.scrollTo(0, 0); await render(); };
      if (I.proposals.profile) out.push(profileProposal(I.proposals.profile, after)); else if (I.proposals.criteria) out.push(criteriaProposal(I.proposals.criteria, after)); }
    if (left.length > 3) return out;
  }
  const R = S.round || {}, auto = (what, body) => async () => { const r = await api("autopilot/" + what, "POST", body || {}); toast(r.say || "Started. You can leave this page."); await render(); };
  if (R.running) out.push(h("div", { class: "card", style: "margin-bottom:16px" }, spin("A round is under way: looking, scoring, writing, applying…")));
  else if (R.at) out.push(h("div", { class: "card", style: "margin-bottom:16px" }, h("div", { class: "flex", style: "gap:12px" }, h("b", { style: "flex:1" }, "The last round"), h("span", { class: "small muted" }, R.at)),
    h("p", { class: "ink2", style: "margin:6px 0 0" }, R.say), (R.needs_you || []).length ? h("div", { class: "flex", style: "gap:8px;flex-wrap:wrap;margin-top:10px" }, button("See what needs you", () => go("autopilot"), "sm")) : null));
  else if (S.writer) out.push(h("div", { class: "card flex", style: "gap:12px;margin-bottom:16px" }, h("div", { style: "flex:1;min-width:220px" }, h("b", {}, "Let it work every day"), h("div", { class: "small ink2" }, "Once a day it looks for new jobs, scores them, writes the CV and the letter for the best ones and gets their forms ready. Nothing is sent unless you allow that separately.")),
    button("Every day at 07:30", auto("daily", { at: "07:30" }), "primary sm"), button("Once, now", auto("run"), "sm")));
  const d = await api("postings?state=fit,ready,needs_him&sort=fit&limit=400");
  const needs = d.postings.filter((p) => p.state === "needs_him"), ready = d.postings.filter((p) => p.state === "ready"), fits = d.postings.filter((p) => p.state === "fit");
  const tile = (n, label, to, cls) => h("button", { class: "tile " + (cls || ""), onclick: to }, h("b", {}, n), h("span", {}, label));
  out.push(h("p", { class: "ink2" }, d.total ? "Here is where your search stands." : "Nothing on your shortlist yet."),
    h("div", { class: "tiles" }, tile(fits.length + ready.length + needs.length, "open fits", () => go("shortlist")), tile(ready.length, "ready to send", () => go("shortlist"), ready.length ? "blue" : ""),
      tile(needs.length, "waiting for you", () => go("shortlist"), needs.length ? "warn" : ""), tile(S.in_progress, S.in_progress === 1 ? "application under way" : "applications under way", () => go("pipeline"), S.in_progress ? "good" : "")));

  if (c.applied) { const sent = (await api("postings?state=applied&limit=1000")).postings;
    const soon = sent.filter((p) => p.stage === "interview" && p.when && p.when >= new Date().toISOString().slice(0, 10)).sort((a, b) => (a.when < b.when ? -1 : 1));
    const due = sent.filter((p) => p.follow_up_due);
    if (soon.length) out.push(h("h2", {}, "Coming up"), h("div", { class: "list" }, soon.map((p) => row(p))));
    if (due.length) out.push(h("h2", {}, "Worth a follow-up"), h("p", { class: "small ink2" }, `No news for ${S.follow_up_days} days or more. A short message often gets an answer.`),
      h("div", { class: "list" }, due.map((p) => row(p, h("div", { class: "flex" }, button("I followed up", async () => { await api(`postings/${p.id}/stage`, "POST", { event: "followed up" }); toast("Noted"); render(); }, "sm"),
        button("No answer", async () => { await api(`postings/${p.id}/stage`, "POST", { stage: "closed", outcome: "no answer" }); toast("Closed"); render(); }, "sm quiet")))))); }

  if (needs.length) out.push(h("h2", {}, "Waiting for you"), h("div", { class: "list" }, needs.map((p) => row(p, safeUrl(p.needs_at) ? h("a", { class: "btn sm", href: p.needs_at, target: "_blank", rel: "noopener noreferrer" }, "Open the page") : null))));
  if (S.questions_open.length) out.push(h("div", { class: "card" }, h("b", {}, "A form asked something only you can answer: "), S.questions_open[0], " ", h("button", { class: "btn sm", onclick: () => go("profile", "applying") }, "Answer")));

  if (c.new) { const j = S.judging || {};
    out.push(h("h2", {}, "New postings"), h("div", { class: "card flex" }, h("div", {}, h("b", {}, `${c.new} posting${c.new === 1 ? "" : "s"} wait to be scored`), h("div", { class: "small ink2" }, "Each is read and scored on your dimensions; the fits go to your shortlist.")), h("div", { class: "spacer" }),
      j.running ? spin(j.step) : S.writer ? button("Score them", async () => { await api("judge", "POST"); await render(); pollSoon(); }, "primary") : null, h("button", { class: "btn quiet", onclick: () => go("judge") }, "By hand"),
      !j.running && j.error ? h("div", { class: "small", style: "color:var(--bad);flex-basis:100%" }, j.error) : null)); }

  if (ready.length) out.push(h("h2", {}, "Ready to send"), h("p", { class: "small ink2" }, "The CV and the letter are written. Read them, apply, then say so."),
    h("div", { class: "list" }, ready.map((p) => row(p, h("div", { class: "flex" }, safeUrl((p.apply || {}).url || p.url) ? h("a", { class: "btn sm", href: (p.apply || {}).url || p.url, target: "_blank", rel: "noopener noreferrer", onclick: (ev) => ev.stopPropagation() }, "Open their site") : null,
      h("span", { onclick: (ev) => ev.stopPropagation() }, button("Fill in the form for me", () => autoFill(p.id), "sm primary")),
      button("I applied", async () => { await api(`postings/${p.id}/applied`, "POST", {}); toast("Marked as applied"); render(); }, "sm"))))));

  if (fits.length) { const top = fits.slice(0, 5);
    out.push(h("div", { class: "flex", style: "margin-top:26px" }, h("h2", { style: "margin:0" }, "Best fits without documents"), h("div", { class: "spacer" }),
      S.writer && top.length > 1 ? button("Write for the top three", async () => { for (const p of fits.slice(0, 3)) if (!(S.writing || {})[p.id]) await api(`postings/${p.id}/write`, "POST").catch((e) => toast(e.message)); await render(); pollSoon(); }) : null,
      h("button", { class: "btn quiet", onclick: () => go("shortlist") }, `All ${fits.length}`)),
      h("div", { class: "list", style: "margin-top:10px" }, top.map((p) => row(p, S.writer ? writeBtn(p) : null)))); }

  const p = S.search;
  out.push(h("h2", {}, "Look for more"), h("div", { class: "card flex" }, h("div", {}, h("b", {}, "Search the job boards"), h("div", { class: "small ink2" }, p.running ? p.step + " · " + p.found + " new" : (p.say || "Reads the boards and your own sites, then scores what is new. Several minutes.") + (p.done ? " · last run " + new Date(p.done * 1000).toLocaleString([], { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short" }) : ""))),
    h("div", { class: "spacer" }), p.running ? spin("searching") : button("Find new jobs", () => startSearch(""), "primary"), h("button", { class: "btn quiet", onclick: addPosting }, "Add one I found"),
    p.error ? h("div", { class: "small", style: "color:var(--bad);flex-basis:100%" }, "The last search stopped: " + p.error) : null));
  return out;
}

// ============================================================== shortlist, pipeline, passed over
const jobsTabs = () => h("div", { class: "seg" }, [["shortlist", "Open"], ["passed", "Passed over"]].map(([k, name]) => h("button", { class: view === k ? "on" : "", onclick: () => go(k) }, name)));
// The open fits. The map is the filter by place: click one town or several; the order and the words filter the same list.
async function vShortlist() {
  const [d, m] = await Promise.all([api("postings?" + new URLSearchParams({ state: "fit,ready,needs_him", sort: ui.sort, q: ui.q, limit: 400 })), api("map")]);
  const sort = h("div", { class: "seg" }, [["fit", "Best fit"], ["easy", "Easiest to apply"], ["new", "Newest"]].map(([k, name]) => h("button", { class: ui.sort === k ? "on" : "", onclick: () => { ui.sort = k; render(); } }, name)));
  const find = h("input", { type: "text", placeholder: "Filter…", value: ui.q, style: "width:190px", onchange: (e) => { ui.q = e.target.value; render(); } });
  const count = h("span", { class: "muted small" });
  const head = h("div", { class: "tools" }, h("h1", { style: "margin:0 10px 0 0" }, "Jobs"), jobsTabs(), sort, h("div", { class: "spacer" }), find, count);
  const none = () => h("div", { class: "empty" }, S.counts.new && !d.total ? `Nothing scored a fit yet. ${S.counts.new} postings wait to be scored.` : "Nothing here.");
  const placeOf = {}; for (const pt of m.points) for (const x of pt.postings) placeOf[x.id] = pt.place;
  const NOWHERE = "\u0000nowhere", lost = d.postings.filter((p) => !placeOf[p.id]).length;
  ui.places = (ui.places || []).filter((x) => x === NOWHERE ? lost : m.points.some((pt) => pt.place === x));
  const chosen = h("div", { class: "chosen" }), list = h("div", { class: "list" });
  const show = () => { const here = new Set(ui.places);
    const rows = here.size ? d.postings.filter((p) => here.has(placeOf[p.id] || NOWHERE)) : d.postings;
    count.textContent = here.size ? `${rows.length} of ${d.total} open` : `${d.total} open`;
    const chip = (label, off, on) => h("button", { class: "pick" + (on === false ? "" : " on"), onclick: off }, label, on === false ? null : h("span", { "aria-hidden": "true" }, "✕"));
    chosen.replaceChildren(...[...ui.places.filter((x) => x !== NOWHERE).map((x) => chip(x.split(",")[0], () => { ui.places = ui.places.filter((y) => y !== x); map.pick(ui.places); show(); })),
      lost ? chip(`No place · ${lost}`, () => { ui.places = here.has(NOWHERE) ? ui.places.filter((y) => y !== NOWHERE) : [...ui.places, NOWHERE]; show(); }, here.has(NOWHERE)) : null,
      here.size ? h("button", { class: "btn quiet sm", onclick: () => { ui.places = []; map.pick([]); show(); } }, "Everywhere") : m.points.length ? h("span", { class: "small muted" }, "Click a town to see its jobs; click several to combine them.") : null,
      m.looking ? h("span", { class: "small muted" }, "Still placing some jobs on the map…") : null].filter(Boolean));
    list.replaceChildren(...(rows.length ? rows.map((p) => row(p)) : [none()])); };
  const map = tileMap(m.points, (places) => { ui.places = [...places, ...(ui.places.includes(NOWHERE) ? [NOWHERE] : [])]; show(); }, m.outlines);
  map.pick(ui.places); show();
  if (m.looking) setTimeout(() => { if (view === "shortlist" && !typing() && !$("panel").classList.contains("on")) render(); }, 6000);
  return [head, m.points.length ? map.el : null, chosen, list];
}

// a small map of its own, drawn here: the outline of each country the jobs are in, a bubble for each town. No map
// service, no roads. Towns too close to tell apart share a bubble. Any number of bubbles can be chosen.
function tileMap(points, onPick, outlines) {
  const NS = "http://www.w3.org/2000/svg", H = 380, el = h("div", { class: "map", style: `height:${H}px` });
  const svg = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v); if (text !== undefined) n.textContent = text; return n; };
  const merc = (lon, lat) => { const s = Math.sin((Math.max(-85, Math.min(85, lat)) * Math.PI) / 180); return [lon / 360, -Math.log((1 + s) / (1 - s)) / (4 * Math.PI)]; };
  let picked = new Set();
  const draw = () => { const w = el.clientWidth; if (!w) return;
    const pts = points.map((p) => merc(p.lon, p.lat)), rings = Object.values(outlines || {}).flat().map((r) => r.map(([x, y]) => merc(x, y)));
    const frame = [...rings.flat(), ...pts]; if (!frame.length) return;                 // the countries and the towns set the frame
    const x0 = Math.min(...frame.map((a) => a[0])), x1 = Math.max(...frame.map((a) => a[0])), y0 = Math.min(...frame.map((a) => a[1])), y1 = Math.max(...frame.map((a) => a[1]));
    const pad = 40, k = Math.min((w - 2 * pad) / Math.max(1e-9, x1 - x0), (H - 2 * pad) / Math.max(1e-9, y1 - y0), 60000);
    const ox = (w - (x1 - x0) * k) / 2 - x0 * k, oy = (H - (y1 - y0) * k) / 2 - y0 * k, at = ([x, y]) => [x * k + ox, y * k + oy];
    const spots = [];
    points.map((p, i) => ({ p, xy: at(pts[i]) })).sort((a, b) => b.p.postings.length - a.p.postings.length).forEach(({ p, xy }) => {
      const s = spots.find((s) => Math.hypot(s.xy[0] - xy[0], s.xy[1] - xy[1]) < 30);
      if (s) { s.places.push(p.place); s.n += p.postings.length; } else spots.push({ xy, places: [p.place], n: p.postings.length }); });
    const g = svg("svg", { width: w, height: H, viewBox: `0 0 ${w} ${H}`, role: "group", "aria-label": "Where your jobs are" });
    for (const r of rings) g.append(svg("path", { class: "land", d: "M" + r.map((a) => at(a).map((v) => v.toFixed(1)).join(",")).join("L") + "Z" }));
    for (const s of spots) { const r = Math.round(13 + Math.min(13, Math.sqrt(s.n) * 4)), on = s.places.every((x) => picked.has(x)), some = !on && s.places.some((x) => picked.has(x));
      const b = svg("g", { class: "pin" + (on ? " on" : some ? " some" : "") + (picked.size && !on && !some ? " dim" : ""), tabindex: 0, role: "button", "aria-pressed": on ? "true" : "false", "aria-label": `${s.places.join(", ")}: ${s.n} ${s.n === 1 ? "job" : "jobs"}` });
      b.append(svg("circle", { cx: s.xy[0].toFixed(1), cy: s.xy[1].toFixed(1), r }), svg("text", { class: "n", x: s.xy[0].toFixed(1), y: (s.xy[1] + 4.5).toFixed(1), "text-anchor": "middle" }, s.n),
        svg("text", { class: "name", x: (s.xy[0] + r + 7).toFixed(1), y: (s.xy[1] + 4.5).toFixed(1) }, s.places[0].split(",")[0] + (s.places.length > 1 ? " +" + (s.places.length - 1) : "")));
      const go = () => { for (const x of s.places) on ? picked.delete(x) : picked.add(x); draw(); onPick([...picked]); };
      b.addEventListener("click", go); b.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
      g.append(b); }
    el.replaceChildren(g); };
  new ResizeObserver(draw).observe(el);
  requestAnimationFrame(draw);
  return { el, pick: (places) => { picked = new Set((places || []).filter((x) => points.some((p) => p.place === x))); draw(); } };
}

// ============================================================== applications: everything that was sent, and where it stands
async function vPipeline() {
  const [d, acc] = await Promise.all([api("postings?state=applied&limit=1000"), api("accounts")]);
  const open = d.postings.filter((p) => p.stage !== "closed"), closed = d.postings.filter((p) => p.stage === "closed");
  const head = h("div", { class: "tools" }, h("h1", { style: "margin:0" }, "Applications"), h("div", { class: "spacer" }), d.postings.length ? button("Export to Excel", async () => { const r = await api("export", "POST"); toast("Written: " + r.book); }, "quiet") : null);
  const kard = (p) => h("div", { class: "kard" + (p.follow_up_due ? " due" : ""), onclick: () => openPosting(p.id) }, h("div", { class: "t1" }, p.title), h("div", { class: "t2" }, p.company),
    h("div", { class: "small muted", style: "margin-top:4px" }, sentLine(p)), p.follow_up_due ? h("div", { class: "small", style: "color:var(--warn);margin-top:2px" }, "Worth a follow-up") : null);
  const board = h("div", { class: "cols" }, S.stages.filter((s) => s.key !== "closed").map((s) => { const items = open.filter((p) => p.stage === s.key);
    return h("div", { class: "col" }, h("h3", {}, s.name, h("span", { class: "muted" }, items.length)), items.length ? items.map(kard) : h("div", { class: "small muted", style: "padding:6px" }, "—")); }));
  const out = [head];
  if (!d.postings.length) out.push(h("div", { class: "card empty" }, h("div", {}, "Nothing sent yet."), h("div", { class: "small", style: "margin-top:6px" }, "When you have applied to a job, press “I applied” on it. From then on it is followed here: an answer, an interview, an offer."),
    h("div", { style: "margin-top:14px" }, h("button", { class: "btn", onclick: () => go("shortlist") }, "See your jobs"))));
  else out.push(h("p", { class: "ink2", style: "margin:-8px 0 16px" }, "Open one to say what happened: an answer, an interview, an offer. Or just tell the assistant."), board);
  if (closed.length) out.push(h("details", { class: "fold" }, h("summary", {}, `Closed · ${closed.length}`), h("div", { class: "list", style: "margin-top:10px" }, closed.map((p) => row(p)))));
  if (acc.accounts.length) out.push(h("details", { class: "fold" }, h("summary", {}, `Accounts on careers sites · ${acc.accounts.length}`), h("p", { class: "muted small" }, "Site and login only. A password is never kept here."),
    h("div", { class: "card flush" }, h("table", {}, h("tr", {}, ["Site", "Company", "Login", "Password", "Made"].map((x) => h("th", {}, x))),
      acc.accounts.map((a) => h("tr", {}, h("td", {}, a.host), h("td", {}, a.company), h("td", {}, a.login), h("td", { class: "muted" }, a.password), h("td", {}, a.made)))))));
  return out;
}
// where one application stands: a click moves it on, with what happened
function trackBox(p) {
  if (p.state !== "applied") return null;
  const box = h("div", { class: "card", style: "margin-bottom:14px" });
  let pick = "";
  const draw = () => { const note = h("input", { type: "text", placeholder: pick === "closed" ? "A word on it (optional)" : "What happened (optional)", style: "flex:1;min-width:160px" });
    const when = pick === "interview" ? h("input", { type: "date", title: "The day of the interview" }) : null;
    const outcome = pick === "closed" ? h("select", {}, S.outcomes.map((o) => h("option", { value: o }, o[0].toUpperCase() + o.slice(1)))) : null;
    const save = async (body) => { await api(`postings/${p.id}/stage`, "POST", body); toast("Saved"); await openPosting(p.id); render(); };
    box.replaceChildren(...[h("div", { class: "flex" }, h("b", {}, "Where it stands"), h("div", { class: "spacer" }), p.stage !== "closed" ? button("I followed up", () => save({ event: "followed up" }), "sm quiet") : null),
      h("div", { class: "stagebar" }, S.stages.map((s) => h("button", { class: (p.stage === s.key ? "on " : "") + (pick === s.key ? "pick" : ""), onclick: () => { pick = pick === s.key || p.stage === s.key ? "" : s.key; draw(); } }, s.name))),
      pick ? h("div", { class: "flex", style: "margin-top:10px" }, outcome, when, note, button("Save", () => save({ stage: pick, note: note.value, when: when ? when.value : "", outcome: outcome ? outcome.value : "" }), "primary sm")) : null,
      h("ul", { class: "timeline" }, [...(p.history || [])].reverse().map((x) => h("li", {}, h("span", { class: "muted" }, shortDay(x.at)), h("span", {}, ((S.stages.find((s) => s.key === x.what) || {}).name || (x.what ? x.what[0].toUpperCase() + x.what.slice(1) : "")) + (x.outcome ? ": " + x.outcome : "") + (x.when ? " · on " + shortDay(x.when) : "")),
        x.note ? h("span", { class: "ink2" }, x.note) : null)))].filter(Boolean)); };
  draw();
  return box;
}
async function vPassed() {
  const d = await api("postings?" + new URLSearchParams({ state: "skipped", sort: "new", q: ui.passedQ, limit: 300 }));
  const find = h("input", { type: "text", placeholder: "Search title, company, reason…", value: ui.passedQ, style: "width:300px", onchange: (e) => { ui.passedQ = e.target.value; render(); } });
  return [h("div", { class: "tools" }, h("h1", { style: "margin:0 10px 0 0" }, "Jobs"), jobsTabs(), find, h("div", { class: "spacer" }), h("span", { class: "muted small" }, `showing ${d.postings.length} of ${d.total}`)),
    h("div", { class: "card flush" }, h("table", {}, h("tr", {}, ["Found", "Role", "Company", "Fit", "Why", ""].map((x) => h("th", {}, x))),
      d.postings.map((p) => h("tr", {}, h("td", { class: "muted small", style: "white-space:nowrap" }, day(p.found)), h("td", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); openPosting(p.id); } }, p.title)), h("td", {}, p.company),
        h("td", {}, p.fit === null || p.fit === undefined ? "" : Math.round(p.fit)), h("td", { class: "small ink2" }, p.why || ""), h("td", {}, button("Restore", async () => { await api(`postings/${p.id}/restore`, "POST"); toast("Back to be scored"); render(); }, "quiet sm"))))))];
}

// ============================================================== scoring by hand
async function vJudge() {
  const n = await api("next");
  if (n.none) return [h("h1", {}, "To score"), h("div", { class: "card empty" }, "Nothing waits to be scored.")];
  return [h("div", { class: "tools" }, h("h1", { style: "margin:0" }, "To score"), h("span", { class: "muted" }, n.waiting + " waiting")),
    h("div", { style: "display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:14px" },
      h("div", { class: "card" }, h("div", { style: "font-weight:650;font-size:17px" }, n.title), h("div", { class: "t2" }, n.company + (n.location ? " · " + n.location : "")),
        safeUrl(n.url) ? h("p", {}, h("a", { href: n.url, target: "_blank", rel: "noopener noreferrer" }, "Open the posting")) : null, h("div", { class: "posting" }, n.text || "(no text was kept for this posting)")),
      h("div", { class: "card", style: "margin-top:0" }, judgeForm(n.id, null, () => render())))];
}
function judgeForm(id, before, done) {
  const vals = Object.fromEntries(S.rubric.map((d) => [d.key, before && before[d.key] !== undefined ? before[d.key] : 5]));
  const total = S.rubric.reduce((a, d) => a + (+d.weight || 1), 0) || 1;
  const fitOut = h("div", { class: "fit", style: "width:56px;height:56px;font-size:20px" });
  const why = h("textarea", { placeholder: "One sentence: what the work is, and what speaks against it" });
  const out = h("select", { style: "width:100%" }, h("option", { value: "" }, "No, none of these"), S.exclude.map((x) => h("option", { value: x }, x.length > 90 ? x.slice(0, 90) + "…" : x)));
  const calc = () => { const f = Math.round((10 * S.rubric.reduce((a, d) => a + (+d.weight || 1) * vals[d.key], 0)) / total); const shown = out.value ? Math.min(f, 40) : f; fitOut.textContent = shown; fitOut.className = "fit " + fitClass(shown, S.min_fit); };
  out.addEventListener("change", calc);
  const sliders = S.rubric.map((d) => { const o = h("output", {}, vals[d.key]);
    return [h("div", { class: "slider" }, h("label", {}, d.name || d.key), h("input", { type: "range", min: 0, max: 10, step: 1, value: vals[d.key], "aria-label": d.name || d.key, oninput: (e) => { vals[d.key] = +e.target.value; o.textContent = vals[d.key]; calc(); } }), o), h("div", { class: "guide" }, d.guide || "")]; });
  const node = h("div", {}, h("div", { class: "flex", style: "gap:14px" }, fitOut, h("div", {}, h("b", {}, "Fit"), h("div", { class: "muted small" }, `From your weights. ${S.min_fit} or more is a fit.`))), sliders,
    h("h3", {}, "Does one of your exclusions apply?"), out, h("h3", {}, "Why"), why,
    h("div", { style: "margin-top:12px" }, button("Save", async () => { if (why.value.trim().length < 8) { why.focus(); throw new Error("Say in a sentence why."); } const r = await api(`postings/${id}/judge`, "POST", { scores: vals, why: why.value, out: out.value }); toast(r.state === "fit" ? "A fit, " + r.fit : "Passed over, " + r.fit); done(); }, "primary")));
  calc();
  return node;
}

// ============================================================== sources
async function vSources() {
  const [d, P] = await Promise.all([api("sites"), api("profile")]);
  const c = P.criteria; c.sources = c.sources || {};
  const save = async (msg) => { await api("profile/criteria", "PUT", { value: c }); toast(msg || "Saved"); await refresh(); };
  const land = (d.country || {}).name || "", mine = d.boards.filter((x) => x.covers), elsewhere = d.boards.filter((x) => !x.covers);
  const board = (x) => {
    const box = h("input", { type: "checkbox", checked: x.on, disabled: x.takes_key && !x.has_key, onchange: (e) => { c.sources[x.name] = e.target.checked; save(e.target.checked ? `${x.label} is read on every search` : `${x.label} is left out`).then(render); } });
    const parts = (x.parts || []).map((p) => h("input", { type: "password", autocomplete: "off", placeholder: x.has_key ? `${p} (kept)` : p, style: "width:180px" }));
    const key = x.takes_key ? h("div", { class: "flex small", style: "margin-top:6px;flex-wrap:wrap;gap:6px" }, x.has_key ? h("span", { class: "chip good" }, "key kept") : h("a", { href: x.get, target: "_blank", rel: "noopener" }, "Get a free key"), parts,
      button(x.has_key ? "Replace" : "Keep the key", async () => { if (parts.some((i) => !i.value.trim())) throw new Error("Fill in " + x.parts.join(" and ")); await api("sources/key", "POST", { name: x.name, key: parts.map((i) => i.value.trim()) }); parts.forEach((i) => { i.value = ""; }); c.sources[x.name] = true; await save(`${x.label} is read on every search`); render(); }, "sm"),
      x.has_key ? button("Forget it", async () => { await api("sources/key", "POST", { name: x.name, forget: true }); toast("Forgotten"); render(); }, "quiet danger sm") : null) : null;
    return h("label", { class: "flex", style: "align-items:flex-start;margin:10px 0;cursor:pointer;flex-wrap:nowrap" }, box, h("div", {}, h("b", {}, x.label), h("div", { class: "small ink2" }, x.what), key));
  };
  const builtIn = [mine.length ? mine.map(board) : h("p", { class: "small ink2" }, land ? `No built-in board covers ${land} yet: your own sites and the places found for you below are what is read.` : "Say which country you look in (Profile, What you want) to see the boards for it."),
    h("div", { class: "flex", style: "align-items:flex-start;margin:10px 0;flex-wrap:nowrap" }, h("span", { style: "width:13px" }), h("div", {}, h("b", {}, "LinkedIn"), h("div", { class: "small ink2" }, "Not read by the app. Only an agent that can drive your browser reads it, with your own sign-in."))),
    elsewhere.length ? h("p", { class: "small muted" }, "For other countries: " + elsewhere.map((x) => `${x.label} (${x.countries.join(", ")})`).join(", ") + ".") : null];
  const name = h("input", { type: "text", placeholder: "A name, e.g. Acme careers", style: "flex:1;min-width:170px" });
  const url = h("input", { type: "url", placeholder: "The address of your search there, filters included (a bookmark)", style: "flex:2;min-width:250px" });
  const BROWSER = "This site only shows its jobs in a real browser, so a search skips it. It is read only when an agent that can drive your browser does it (Claude Code with its Chrome extension: ask it to read my job sites). Codex by itself cannot.";
  const how = (s) => s.how === "fetch" ? h("span", { class: "chip good", title: s.ats ? "Read from the employer's own job board on every search." : "Read on every search." }, "Works: read on every search")
    : s.how === "browser" ? h("div", {}, h("span", { class: "chip warn" }, "Skipped: needs a browser"), h("div", { class: "small ink2", style: "max-width:420px;margin-top:4px" }, BROWSER))
    : h("span", { class: "chip", title: "The app could not find any job there. Check the address, or press Read now." }, "Nothing found there yet");
  const works = d.sites.filter((s) => s.how === "fetch").length, skipped = d.sites.filter((s) => s.how === "browser").length;
  const tally = d.sites.length ? h("p", { class: "ink2 small" }, `${works} of ${d.sites.length} are read by the app on every search.` + (skipped ? ` ${skipped} only open in a browser and are skipped; you can remove them or keep them as bookmarks.` : "")) : null;
  const sites = d.sites.length ? h("table", {}, h("tr", {}, ["Site", "How it is read", "Last read", ""].map((x) => h("th", {}, x))), d.sites.map((s) => h("tr", {},
    h("td", {}, h("b", {}, s.name), h("div", { class: "small" }, safeUrl(s.url) ? h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.url.length > 64 ? s.url.slice(0, 64) + "…" : s.url) : s.url)),
    h("td", {}, how(s)), h("td", { class: "muted small" }, s.read || ""),
    h("td", { style: "white-space:nowrap" }, s.how === "browser" ? null : button("Read now", async () => { const r = await api(`sites/${s.key}/read`, "POST"); toast(r.how === "fetch" ? `${r.found} new postings` : "This one has to be read in your browser by your agent"); render(); }, "sm"), " ",
      button("Remove", async () => { if (confirm("Remove " + s.name + "?")) { await api("sites/" + s.key, "DELETE"); render(); } }, "quiet danger sm"))))) : h("div", { class: "empty" }, "No site of your own yet.");
  const none = h("label", { class: "flex small ink2", style: "margin-top:10px;cursor:pointer" }, h("input", { type: "checkbox", checked: !!c.no_own_sites, onchange: (e) => { c.no_own_sites = e.target.checked; save().then(render); } }), "I have no sites of my own to add");
  return [h("h1", {}, "Where it looks"),
    h("h2", {}, "Job boards built in" + (land ? ` for ${land}` : "")), h("div", { class: "card" }, builtIn),
    h("h2", {}, "Places that fit you"), h("div", { class: "card flex" }, h("div", { style: "flex:1;min-width:240px" }, h("b", {}, "Find job boards and employers for me"), h("div", { class: "small ink2" }, (d.looking || {}).running ? d.looking.step + "…" : d.suggested ? d.suggested.say : "From what you are looking for, it names the boards and the employers that fit, tries each one, and keeps those it can read by itself. A minute or two."),
        !(d.looking || {}).running && (d.looking || {}).error ? h("div", { class: "small", style: "color:var(--bad)" }, d.looking.error) : null),
      (d.looking || {}).running ? spin("looking") : S.writer ? button(d.suggested ? "Look again" : "Find them", async () => { await api("sources/suggest", "POST"); await render(); pollSoon(); }, d.suggested ? "" : "primary") : null),
    h("h2", {}, "Sites of your own"), h("p", { class: "ink2 small" }, "Any site you already search on: a niche board, a recruiter, an employer's careers page. Paste the address of your search there with its filters in it, or the address of an employer's jobs page."),
    h("div", { class: "card" }, h("div", { class: "flex" }, name, url, button("Add", async () => { await api("sites", "POST", { name: name.value, url: url.value }); toast("Saved"); render(); }, "primary")), d.sites.length ? null : none),
    tally, h("div", { class: "card flush" }, sites)].filter(Boolean);
}

// ============================================================== profile: small form tools
const field = (label, input, hint) => h("div", { class: "field" }, h("label", {}, label), h("div", {}, input, hint ? h("div", { class: "hint" }, hint) : null));
const bind = (o, k, attrs) => h("input", { type: "text", value: o[k] ?? "", ...(attrs || {}), oninput: (e) => { o[k] = e.target.value; } });
const bindArea = (o, k, attrs) => h("textarea", { value: o[k] ?? "", ...(attrs || {}), oninput: (e) => { o[k] = e.target.value; } });
// a list shown one entry a line (or comma separated); a word in "quotes" matches only as a whole word (kept with a space after it)
function bindList(o, k, { commas, whole, rows, placeholder } = {}) {
  const show = (x) => (whole && /\s$/.test(x) ? `"${x.trim()}"` : x);
  const read = (x) => { x = x.trim(); const m = whole && x.match(/^"(.*)"$/); return m ? m[1].trim() + " " : x; };
  return h("textarea", { rows: rows || (commas ? 2 : 4), placeholder: placeholder || "", value: (o[k] || []).map(show).join(commas ? ", " : "\n"), oninput: (e) => { o[k] = e.target.value.split(commas ? /[,\n]/ : /\n/).map(read).filter((x) => x.trim()); } });
}
function repeat(list, draw, blank, addLabel) {
  const box = h("div", {});
  const paint = () => box.replaceChildren(...list.map((item, i) => draw(item, () => { list.splice(i, 1); paint(); }, i)), h("button", { class: "btn sm", onclick: () => { list.push(blank()); paint(); } }, addLabel));
  paint();
  return box;
}
const pairs = (obj, addLabel, ph) => { const list = Object.entries(obj).map(([k, v]) => ({ k, v: Array.isArray(v) ? v.join(", ") : v })); const isList = Object.values(obj).some(Array.isArray) || ph === "list";
  const sync = () => { for (const k of Object.keys(obj)) delete obj[k]; for (const x of list) if (x.k.trim()) obj[x.k.trim()] = isList ? x.v.split(",").map((s) => s.trim()).filter(Boolean) : x.v; };
  const box = repeat(list, (x, del) => h("div", { class: "line" }, h("input", { type: "text", value: x.k, placeholder: "Name", style: "flex:0 0 170px", oninput: (e) => { x.k = e.target.value; sync(); } }),
    h("textarea", { rows: 2, value: x.v, placeholder: isList ? "comma separated" : "a sentence or two", style: "min-height:40px", oninput: (e) => { x.v = e.target.value; sync(); } }), h("button", { class: "btn quiet danger sm", onclick: () => { del(); sync(); } }, "✕")), () => ({ k: "", v: "" }), addLabel);
  return box; };

function factsEditor(f, pr) {
  f.experience = f.experience || []; f.education = f.education || []; f.skills = f.skills || {}; if (Array.isArray(f.interests) || !f.interests) f.interests = {};
  pr.projects = pr.projects || {}; pr.interests = pr.interests || {};
  const bullets = (o) => h("textarea", { rows: Math.max(2, (o.bullets || []).length + 1), placeholder: "What you did, one line each", value: (o.bullets || []).join("\n"), oninput: (e) => { o.bullets = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean); } });
  return h("div", {},
    h("h3", { style: "margin-top:0" }, "You"), field("Name", bind(f, "name")), field("Where you live", bind(f, "location", { placeholder: "City, Country" })), field("E-mail for applications", bind(f, "email")), field("Phone", bind(f, "phone")),
    field("LinkedIn", bind(f, "linkedin", { placeholder: "linkedin.com/in/…" })), field("GitHub or site", bind(f, "github")),
    h("h3", {}, "Experience"), repeat(f.experience, (x, del) => { x.roles = x.roles || [];
      return h("div", { class: "block" }, h("div", { class: "line" }, bind(x, "employer", { placeholder: "Employer" }), bind(x, "place", { placeholder: "City, Country", style: "flex:0 0 170px" }), bind(x, "period", { placeholder: "2022 - Present", style: "flex:0 0 130px" }), h("button", { class: "btn quiet danger sm", onclick: del }, "✕")),
        repeat(x.roles, (r, delR) => h("div", { style: "margin:8px 0 8px 14px" }, h("div", { class: "line" }, bind(r, "title", { placeholder: "Your title" }), bind(r, "period", { placeholder: "Jan 2023 – Present", style: "flex:0 0 170px" }), h("button", { class: "btn quiet danger sm", onclick: delR }, "✕")), bullets(r)), () => ({ title: "", period: "", bullets: [] }), "Add a role there")); },
      () => ({ employer: "", place: "", period: "", roles: [{ title: "", period: "", bullets: [] }] }), "Add an employer"),
    h("h3", {}, "Education"), repeat(f.education, (x, del) => h("div", { class: "block" }, h("div", { class: "line" }, bind(x, "title", { placeholder: "School – Degree" }), bind(x, "period", { placeholder: "2018 – 2021", style: "flex:0 0 130px" }), h("button", { class: "btn quiet danger sm", onclick: del }, "✕")), bullets(x)), () => ({ title: "", period: "", bullets: [] }), "Add a degree"),
    h("h3", {}, "Skills"), h("div", { class: "hint" }, "Groups as your CV has them: Tools, Languages, …"), pairs(f.skills, "Add a group", "list"),
    h("h3", {}, "Interests on your CV"), pairs(f.interests, "Add an interest"),
    h("h3", {}, "Your own projects"), h("div", { class: "hint" }, "What a letter can draw on besides your jobs: side projects, a thesis, things you built. A sentence or two each, in your words."), pairs(pr.projects, "Add a project"),
    h("h3", {}, "What you like and follow"), pairs(pr.interests, "Add one"));
}

function criteriaEditor(c) {
  c.rubric = c.rubric || []; c.country = c.country || { name: "", code: "" }; c.regions = c.regions || [];
  const dims = repeat(c.rubric, (d, del) => h("div", { class: "dim" }, h("input", { type: "text", value: d.name || d.key, oninput: (e) => { d.name = e.target.value; } }), h("input", { type: "number", min: 0, max: 100, value: d.weight, oninput: (e) => { d.weight = +e.target.value || 0; } }),
    h("textarea", { value: d.guide || "", oninput: (e) => { d.guide = e.target.value; } }), h("button", { class: "btn quiet danger sm", title: "Remove", onclick: del }, "✕")), () => ({ key: "d" + Date.now().toString(36), name: "New dimension", weight: 10, guide: "10: … 5: … 0: …" }), "Add a dimension");
  return h("div", {},
    h("h3", { style: "margin-top:0" }, "How a posting is scored"), h("p", { class: "small ink2" }, "Each posting gets 0 to 10 on every line; the fit is the weighted average, out of 100. The guide says what earns which score."),
    h("div", { class: "dim small muted" }, h("span", {}, "What is scored"), h("span", {}, "Weight"), h("span", {}, "How to score it"), h("span", {})), dims,
    field("Lowest fit worth applying to", h("input", { type: "number", min: 0, max: 100, value: c.min_fit ?? 70, style: "width:90px", oninput: (e) => { c.min_fit = +e.target.value; } })),
    h("h3", {}, "Never, whatever the score"), bindList(c, "exclude", { placeholder: "A kind of role or employer you do not want, one a line" }),
    h("h3", {}, "Experience and place"), field("Your level", bindArea(c, "experience", { rows: 2 })), field("Where the job must be", bindArea(c, "location_rule", { rows: 2 })),
    field("Country", h("div", { class: "line" }, bind(c.country, "name", { placeholder: "Switzerland" }), bind(c.country, "code", { placeholder: "CH", style: "flex:0 0 70px" }))),
    field("Places a posting may name", bindList(c, "places", { commas: true }), "Cities and regions, also as written locally."),
    field("Split the shortlist by region", repeat(c.regions, (r, del) => h("div", { class: "line" }, bind(r, "name", { placeholder: "Name", style: "flex:0 0 170px" }), h("input", { type: "text", placeholder: "its cities, comma separated (leave empty for “everything else”)", value: (r.words || []).join(", "), oninput: (e) => { r.words = e.target.value.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean); if (!r.key) r.key = "r" + Date.now().toString(36); } }), h("button", { class: "btn quiet danger sm", onclick: del }, "✕")), () => ({ key: "r" + Date.now().toString(36), name: "", words: [] }), "Add a region")),
    h("h3", {}, "What is searched for"), field("Typed into job boards", bindList(c, "searches", { commas: true, rows: 3 })), field("On LinkedIn", bindList(c, "linkedin_searches", { commas: true }), "The five to eight best."), field("LinkedIn places", bindList(c, "linkedin_places", { rows: 2 }), "One a line: City, Country."),
    h("h3", {}, "Titles"), field("A title needs one of these", bindList(c, "title_any", { commas: true, whole: true, rows: 3 }), "Matched from the start of a word. A word in \"quotes\", or of three letters or fewer, only as a whole word."),
    field("These rule a title out", bindList(c, "not", { commas: true, whole: true, rows: 3 })), field("Employers ruled out", bindList(c, "not_companies", { commas: true })),
    field("Languages for letters", bindList(c, "languages", { commas: true, rows: 1 }), "en, fr, … A posting in another language gets an English letter."));
}

// ============================================================== profile
async function vProfile() {
  const [P, M] = await Promise.all([api("profile"), api("materials")]);
  const tabs = [["about", "About you"], ["want", "What you want"], ["look", "Your CV and letter"], ["applying", "Applying"], ["ai", "The AI"]];
  if (!tabs.some(([k]) => k === ui.tab)) ui.tab = "about";
  const side = h("div", { class: "side" }, tabs.map(([k, name]) => h("button", { class: ui.tab === k ? "on" : "", onclick: () => go("profile", k) }, name, areaOpen(k) || (k === "about" && M.proposals.profile) || (k === "want" && M.proposals.criteria) ? h("span", { class: "dot", title: "Something to settle here" }) : null)));
  const body = await { about: pAbout, want: pWant, look: pLook, applying: pApplying, ai: pAI }[ui.tab](P, M);
  return h("div", { class: "two" }, side, h("div", {}, body));
}
// ============================================================== whose words it writes with
async function pAI() {
  const A = await api("ai"), now = A.providers.find((p) => p.id === A.use);
  const pick = ui.ai && A.providers.some((p) => p.id === ui.ai) ? ui.ai : A.use || "", p = A.providers.find((x) => x.id === pick);
  const status = h("div", { class: "card" }, h("div", { class: "flex", style: "gap:12px;flex-wrap:wrap" }, h("div", { style: "flex:1;min-width:220px" },
    h("b", {}, A.ready ? `It works with ${now.name}` + (now.model ? `, ${now.model}` : "") : "No AI yet"),
    h("div", { class: "small ink2" }, A.ready ? (now.kind === "local" ? "What it reads and writes stays on this computer or your own server." : `To write, it sends ${now.name} your facts, your earlier letters and the postings.`) : "Choose one below. Until then everything works by hand."),
    A.used[A.use] ? h("div", { class: "small muted" }, `This month: asked ${A.used[A.use].asked} times` + (A.used[A.use].out ? `, ${Math.round((A.used[A.use].in + A.used[A.use].out) / 1000)} thousand tokens` : "")) : null),
    A.ready ? button("Try it", async () => { toast("Asking it one small question"); toast((await api("ai/test", "POST")).say); }) : null));
  const row = (x) => h("button", { class: "aipick " + (x.id === pick ? "on" : ""), "aria-pressed": String(x.id === pick), onclick: () => { ui.ai = x.id; render(); } },
    h("span", { class: "flex" }, h("b", {}, x.name), x.id === A.use && A.ready ? h("span", { class: "chip good" }, "in use") : x.kind === "plan" && x.installed ? h("span", { class: "chip" }, "on this computer") : x.has_key ? h("span", { class: "chip" }, "key kept") : null), h("span", { class: "small ink2" }, x.what));
  const groups = [["plan", "A plan you already have"], ["key", "A key, paid by use"], ["local", "On your own computer"]];
  const list = h("div", { class: "card" }, groups.map(([k, title]) => [h("h3", { style: k === "plan" ? "margin-top:0" : "" }, title), h("div", { class: "aipicks" }, A.providers.filter((x) => x.kind === k).map(row))]));
  return [h("h1", {}, "The AI"), h("p", { class: "ink2" }, "It scores postings, writes your CV and letters, and understands what you ask. Whichever you choose, what it writes is checked against your facts."), status, list, p ? pAIone(p, A) : null];
}
function pAIone(p, A) {
  const use = async (more) => { const s = await api("ai", "POST", { use: p.id, ...more }); await refresh(); toast(s.ready && s.use === p.id ? `It works with ${p.name} now` : more && more.forget ? "Forgotten" : "Kept. Now choose a model."); await render(); };
  const kids = [h("h3", { style: "margin-top:0" }, p.name)];
  if (p.kind === "plan") {
    if (!p.installed) kids.push(h("p", {}, `${p.name} is not on this computer. Install it, sign in once, then come back to this page.`), h("a", { class: "btn", href: p.id === "claude" ? "https://claude.com/claude-code" : "https://developers.openai.com/codex/cli", target: "_blank", rel: "noopener" }, `Get ${p.name}`));
    else if (p.id !== A.use || !A.chosen) kids.push(button(`Use ${p.name}`, () => use(), "primary"));
    return h("div", { class: "card" }, kids);
  }
  const key = h("input", { type: "password", autocomplete: "off", style: "width:100%", placeholder: p.has_key ? "A key is kept. Paste another to replace it" : "Paste your key" });
  const address = p.id === "other" ? h("input", { type: "text", value: A.address, placeholder: "http://127.0.0.1:1234/v1" }) : null;
  const given = () => ({ ...(key.value.trim() ? { key: key.value.trim() } : {}), ...(address ? { address: address.value.trim() } : {}) });
  if (address) kids.push(field("Its address", address));
  if (p.takes_key) kids.push(field(p.id === "other" ? "Key, if it wants one" : "Your key", key, A.keeps ? `Kept in ${A.keeps}, sent only to ${p.name === "Another server" ? "that address" : p.name}, never shown again.` : "This computer has no safe place for a key: install the keyring package first."));
  if (p.get) kids.push(h("p", { class: "small" }, h("a", { href: p.get, target: "_blank", rel: "noopener" }, p.kind === "key" ? `Where to get a key from ${p.name}` : `Get ${p.name}`)));
  const list = h("div", {}, p.kind === "key" && !p.has_key && p.id !== "openrouter" ? h("div", { class: "hint" }, p.model ? "Save your key to see the others." : "Save your key first, then choose.") : h("div", { class: "hint" }, "Looking for its models…")), choice = h("input", { type: "text", value: p.model || "", list: "ai-models", placeholder: "Choose or type a model" });
  const show = async (quiet) => {
    try {
      const M = (await api("ai/models?of=" + p.id)).models;
      list.replaceChildren(h("datalist", { id: "ai-models" }, M.map((m) => h("option", { value: m.id }, m.name + (m.free && p.kind === "key" ? " (free)" : "")))),
        h("div", { class: "hint" }, M.length ? `${M.length} to choose from` + (p.id === "openrouter" ? `, ${M.filter((m) => m.free).length} of them free (their names end in :free).` : ".") : p.kind === "local" ? "It is running but has no model yet: download one there first." : "It offers no model to this key."));
      if (!choice.value && M.length && p.kind === "local") choice.value = M[0].id;
    } catch (e) { if (!quiet) throw e; list.replaceChildren(h("div", { class: "hint" }, e.message)); }
  };
  kids.push(field("Model", h("div", {}, choice, list)));
  if (p.kind === "local" || p.has_key || p.id === "openrouter") show(true);
  kids.push(h("div", { class: "flex", style: "margin-top:12px;flex-wrap:wrap" }, button(p.id === A.use ? "Save" : `Use ${p.name}`, async () => {
    if (p.kind === "key" && !p.has_key && !key.value.trim()) throw new Error("Paste your key first");
    const g = given(); key.value = "";
    await use({ ...g, model: choice.value.trim() });
  }, "primary"), p.has_key ? button("Forget the key", () => use({ forget: true }), "quiet danger") : null));
  return h("div", { class: "card" }, kids);
}
const nextStep = () => { const order = ["about", "want", "applying"]; const n = order.find((a) => areaOpen(a)); if (n) go("profile", n); else if (areaOpen("sources")) go("sources"); else go("today"); };
const draftState = (M, k) => { const d = M.drafts[k] || {}; return d.running ? spin((d.step || "working") + "… about half a minute") : d.error ? h("span", { class: "small", style: "color:var(--bad)" }, d.error) : null; };

async function pAbout(P, M) {
  const out = [h("h1", {}, "About you"), h("p", { class: "ink2" }, "Everything a CV or a letter says about you comes from here, and from nowhere else.")];
  // their documents
  const pick = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.txt,.md", style: "display:none" });
  const upload = async (files) => { for (const f of files) { try { const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.onerror = no; r.readAsDataURL(f); }); await api("materials", "POST", { name: f.name, data }); } catch (e) { toast(f.name + ": " + e.message); } } render(); };
  pick.addEventListener("change", () => upload([...pick.files]));
  const drop = h("div", { class: "drop", onclick: () => pick.click(), ondragover: (e) => { e.preventDefault(); drop.classList.add("over"); }, ondragleave: () => drop.classList.remove("over"), ondrop: (e) => { e.preventDefault(); drop.classList.remove("over"); upload([...e.dataTransfer.files]); } },
    h("b", {}, "Drop your CV and letters you wrote here"), h("div", { class: "small" }, "PDF, Word or text. They stay on this computer."), pick);
  const notes = h("textarea", { rows: 3, placeholder: "Or tell it about yourself: projects you built, what you like doing, links (GitHub, portfolio)…" });
  const kinds = { cv: "CV", letter: "Letter", note: "Notes", other: "Other" };
  out.push(h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Your documents"), drop,
    M.materials.length ? h("div", { style: "margin-top:10px" }, M.materials.map((m) => h("div", { class: "line", style: "align-items:center" }, h("span", { style: "flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" }, m.name), h("span", { class: "small muted" }, Math.round(m.chars / 100) / 10 + "k characters"),
      h("select", { onchange: async (e) => { await api(`materials/${encodeURIComponent(m.name)}/kind`, "POST", { kind: e.target.value }); } }, Object.entries(kinds).map(([k, n]) => h("option", { value: k, selected: m.kind === k }, n))),
      button("✕", async () => { await api("materials/" + encodeURIComponent(m.name), "DELETE"); render(); }, "quiet danger sm")))) : null,
    h("div", { style: "margin-top:10px" }, notes), h("div", { class: "flex", style: "margin-top:8px" }, button("Add these notes", async () => { if (notes.value.trim().length < 20) throw new Error("Write a few sentences first."); await api("materials", "POST", { name: "notes " + new Date().toISOString().slice(0, 16).replace(/[T:]/g, "-"), text: notes.value, kind: "note" }); render(); }),
      h("div", { class: "spacer" }), draftState(M, "profile"), M.writer && !(M.drafts.profile || {}).running ? button(P.facts.name ? "Draft my profile again from these" : "Draft my profile from these", async () => { await api("draft/profile", "POST"); await render(); pollSoon(); }, M.materials.length && !P.facts.name && !M.proposals.profile ? "primary" : "") : null),
    M.writer ? null : h("p", { class: "small muted" }, "Without an AI (Profile, The AI) the profile below is filled in by hand.")));
  // a draft to review
  const prop = M.proposals.profile;
  if (prop) { out.push(profileProposal(prop, async () => { await refresh(); nextStep(); }));
    return out; }
  // what is there now
  const f = P.facts, pr = P.projects;
  out.push(h("div", { class: "card" }, factsEditor(f, pr), h("div", { class: "flex", style: "margin-top:14px" },
    button("Save", async () => { await api("profile/facts", "PUT", { value: f }); await api("profile/projects", "PUT", { value: pr }); toast("Saved"); await refresh(); if (S.setup_to_do.length) nextStep(); else render(); }, "primary"))));
  return out;
}

async function pWant(P, M) {
  const c = P.criteria, out = [h("h1", {}, "What you are looking for")];
  const goal = h("textarea", { rows: 6, value: c.goal || "", placeholder: "In your own words: the kind of work, the sectors, where, your level, what you do not want, and what you want it to lead to." });
  out.push(h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "In your own words"), goal,
    h("div", { class: "flex", style: "margin-top:8px" }, h("span", { class: "small muted" }, "Every posting is judged against this."), h("div", { class: "spacer" }), draftState(M, "criteria"),
      M.writer && !(M.drafts.criteria || {}).running ? button(c.rubric && c.goal ? "Work out the search again from this" : "Work out my search from this", async () => { if (goal.value.trim().length < 30) throw new Error("Say a little more: the work, the sectors, where."); await api("draft/criteria", "POST", { goal: goal.value }); await render(); pollSoon(); }, c.goal ? "" : "primary") : null)));
  const prop = M.proposals.criteria;
  if (prop) { out.push(criteriaProposal(prop, nextStep));
    return out; }
  if (!c.goal && M.writer) return out;
  goal.addEventListener("input", () => { c.goal = goal.value; });
  out.push(h("div", { class: "card" }, criteriaEditor(c), h("div", { class: "flex", style: "margin-top:14px" },
    button("Save", async () => { const r = await api("profile/criteria", "PUT", { value: c }); toast(r.passed_over ? `Saved. ${r.passed_over} postings are passed over by it.` : "Saved"); await refresh(); if (areaOpen("applying") || areaOpen("about")) nextStep(); }, "primary"),
    button("Save and score everything again", async () => { await api("profile/criteria", "PUT", { value: c }); const r = await api("rejudge", "POST", {}); if (S.writer) await api("judge", "POST").catch(() => {}); toast(r.say); go("today"); pollSoon(); }))));
  return out;
}

async function pLook(P) {
  const L = P.layout || {}; L.design = L.design || "timeline"; L.accent = L.accent || "#005599"; L.letter = L.letter || {};
  const ALL = ["experience", "education", "skills", "interests"]; L.sections = (L.sections && L.sections.length ? L.sections : ALL).filter((s) => ALL.includes(s)); L.titles = L.titles || {};
  const frame = h("iframe", { class: "preview", title: "Preview" });
  let which = "cv";
  const show = () => { frame.src = `/api/preview/${which}.pdf?` + new URLSearchParams({ design: L.design, accent: L.accent, t: Date.now() }) + "#toolbar=0&view=FitH"; };
  const saveAndShow = async () => { await api("profile/layout", "PUT", { value: L }); show(); };
  const minis = { timeline: ["38%", "100%", "92%", "70%"], classic: ["44%", "100%", "100%", "80%"], compact: ["30%", "100%", "86%", "94%"] };
  const names = { timeline: ["Timeline", "Shaded section bands, a line down your roles."], classic: ["Classic", "Serif, centred name, ruled sections, dates on the right."], compact: ["Compact", "Sans, coloured headings, dates on the right."] };
  const designs = h("div", { class: "designs" });
  const paintDesigns = () => designs.replaceChildren(...Object.keys(names).map((k) => h("div", { class: "design " + (L.design === k ? "on" : ""), onclick: () => { L.design = k; paintDesigns(); saveAndShow(); } },
    h("div", { class: "mini", style: k === "classic" ? "justify-items:center" : "" }, minis[k].map((w, i) => h("i", { style: `width:${w};` + (i === 0 ? "height:5px;background:" + (k === "classic" ? "#222" : L.accent) : i === 1 ? "background:" + L.accent + ";height:1.5px" : "") }))), h("b", {}, names[k][0]), h("div", { class: "small ink2" }, names[k][1]))));
  paintDesigns();
  const order = h("div", {});
  const paintOrder = () => order.replaceChildren(...ALL.slice().sort((a, b) => (L.sections.indexOf(a) + 99) % 99 - (L.sections.indexOf(b) + 99) % 99 || 0).sort((a, b) => (L.sections.includes(a) ? L.sections.indexOf(a) : 9) - (L.sections.includes(b) ? L.sections.indexOf(b) : 9)).map((s) => { const on = L.sections.includes(s), i = L.sections.indexOf(s);
    return h("div", { class: "line", style: "align-items:center" }, h("input", { type: "checkbox", checked: on, "aria-label": "Show " + s, onchange: (e) => { if (e.target.checked) L.sections.push(s); else L.sections = L.sections.filter((x) => x !== s); paintOrder(); saveAndShow(); } }),
      h("input", { type: "text", value: L.titles[s] || s.toUpperCase(), style: "flex:1", onchange: (e) => { L.titles[s] = e.target.value; saveAndShow(); } }),
      h("button", { class: "btn sm", disabled: !on || i === 0, "aria-label": "Move up", onclick: () => { [L.sections[i - 1], L.sections[i]] = [L.sections[i], L.sections[i - 1]]; paintOrder(); saveAndShow(); } }, "↑"),
      h("button", { class: "btn sm", disabled: !on || i === L.sections.length - 1, "aria-label": "Move down", onclick: () => { [L.sections[i + 1], L.sections[i]] = [L.sections[i], L.sections[i + 1]]; paintOrder(); saveAndShow(); } }, "↓")); }));
  paintOrder();
  const check = (o, k, label) => h("label", { class: "flex", style: "cursor:pointer;margin:5px 0" }, h("input", { type: "checkbox", checked: o[k] !== false, onchange: (e) => { o[k] = e.target.checked; saveAndShow(); } }), label);
  const tabs = h("div", { class: "seg" }); const paintTabs = () => tabs.replaceChildren(...[["cv", "CV"], ["letter", "Letter"]].map(([k, n]) => h("button", { class: which === k ? "on" : "", onclick: () => { which = k; paintTabs(); show(); } }, n)));
  paintTabs();
  const ready = P.facts.name && (P.facts.experience || []).length;
  if (ready) show();
  return [h("h1", {}, "Your CV and letter"), h("p", { class: "ink2" }, "How every CV and letter written for you looks and is built. If you gave it a CV of yours, its sections and their order were taken from it; change anything."),
    h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Design"), designs,
      field("Accent colour", h("input", { type: "color", value: L.accent, onchange: (e) => { L.accent = e.target.value; paintDesigns(); saveAndShow(); } })),
      h("h3", {}, "Sections of the CV"), h("div", { class: "hint" }, "Tick, rename and order them as you want them."), order,
      check(L, "headline", "Open the CV with two sentences written for each posting"),
      h("h3", {}, "The letter"), check(L.letter, "subject", "A subject line"), check(L.letter, "date", "Place and date"),
      field("How your letters are built", h("textarea", { rows: 5, value: L.letter.structure || "", placeholder: "Paragraph by paragraph, e.g.\n1. Why this company and this role.\n2. One paragraph on my work.\n3. A project of mine that answers what they ask.\n4. A short close.", onchange: (e) => { L.letter.structure = e.target.value; saveAndShow(); } }), "Every letter follows this. Empty: three to five paragraphs, at most one about your jobs, the rest about your own projects.")),
    h("div", { class: "card" }, h("div", { class: "flex", style: "margin-bottom:10px" }, h("h3", { style: "margin:0" }, "Preview, from your facts"), h("div", { class: "spacer" }), h("a", { class: "small", href: "#", onclick: (e) => { e.preventDefault(); window.open(frame.src.split("#")[0], "_blank", "noopener"); } }, "Open in a new tab"), tabs),
      ready ? frame : h("div", { class: "empty" }, "A preview appears once your profile has your name and your experience.")),
    h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Your own rules for the words"), h("p", { class: "small ink2" }, "Habits and wishes that every CV and letter must follow, in plain sentences."),
      (() => { const st = { text: P.style || "" }; return h("div", {}, bindArea(st, "text", { rows: 7 }), h("div", { style: "margin-top:8px" }, button("Save", async () => { await api("profile/style", "PUT", { text: st.text }); toast("Saved"); }))); })())];
}

async function pApplying(P) {
  const A = P.answers, c = P.criteria, rows = h("div", {});
  const set = async (body) => { await api("answers", "POST", body); toast("Saved"); refresh(); };
  Object.keys(A).filter((k) => !k.startsWith("_")).forEach((k) => rows.append(field(k.replace(/_/g, " ").replace(/^./, (x) => x.toUpperCase()), h("input", { type: "text", value: A[k] ?? "", onchange: (e) => set({ key: k, value: e.target.value }).catch((x) => toast(x.message)) }))));
  Object.entries(A._questions || {}).forEach(([q, v]) => rows.append(field(q, h("input", { type: "text", value: v ?? "", placeholder: "A form asked this", onchange: (e) => set({ question: q, value: e.target.value }) }))));
  const rule = S.rule ? h("div", { class: "block" }, `A standing rule holds: up to ${S.rule.a_day} applications a day until ${S.rule.until} may be sent without asking (${S.rule.left_today} left today). `, button("Stop it", async () => { await api("rule/stop", "POST"); toast("Stopped"); render(); }, "danger sm"))
    : h("p", { class: "ink2" }, "Every application waits for your yes. \"Fill in the form for me\" on a posting opens the employer's form in a window of its own with everything filled in from your profile; you read it and press the last button yourself. A question it cannot answer from what you gave is asked here, once.");
  return [h("h1", {}, "Applying"), h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "What application forms ask"), h("p", { class: "small ink2" }, "Asked once, used on every form. Leave nothing to be guessed."), rows.children.length ? rows : h("p", { class: "muted" }, "Nothing here yet."),
      areaOpen("applying") || areaOpen("sources") ? h("div", { style: "margin-top:10px" }, h("button", { class: "btn primary", onclick: async () => { await refresh(); nextStep(); } }, "Done")) : null),
    h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Who sends"), rule),
    h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Where things are kept"), field("CVs and letters go to", bind(c, "folder", { placeholder: S.folder || "" })), field("Your own papers", bind(c, "documents_folder"), "A folder inside it with your permit, diplomas, ID: upload fields take files from there."),
      field("Accounts on careers sites", bind(c, "accounts_allowed"), "With which e-mail address an account may be made for you where a site demands one. Empty: never. The password is always yours to set."),
      h("div", { class: "flex", style: "margin-top:8px" }, button("Save", async () => { await api("profile/criteria", "PUT", { value: c }); toast("Saved"); })), h("p", { class: "small muted", style: "margin-top:10px" }, "Everything of yours is in " + S.home + "."))];
}

// ============================================================== one posting
let writeT;
const closePanel = () => { $("panel").classList.remove("on"); $("shade").classList.remove("on"); $("panel").dataset.id = ""; };
// ============================================================== autopilot: applications filled and sent for you
let apT, apWas = "";
const AP_STAGES = [["go", "Ready to go", "Their form can be filled and sent.", "good"], ["questions", "Waiting for an answer", "The form asks something only you can answer. Answered once, it is used on every later form.", "warn"],
  ["needs_you", "Needs you", "A step that is yours: a human check, a sign-in, a code from your mail.", "warn"], ["to_check", "Not looked at yet", "Prepare reads these forms.", ""],
  ["documents", "Need a CV and a letter", "Write them from the posting (open it), then prepare.", ""], ["by_hand", "Yours to apply to", "A job board or a network: a program must not apply there. Prepare looks for the same opening on the employer's own page.", ""]];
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
    h("p", { class: "small ink2", style: "margin:12px 0 0" }, who));
  const section = ([key, name, note]) => {
    const ps = d.postings.filter((p) => p.stage === key);
    if (!ps.length) return null;
    return [h("h2", {}, name + " · " + ps.length), h("p", { class: "small ink2" }, note), ps.map((p) => h("div", { class: "card", style: "margin-bottom:10px" },
      h("div", { class: "flex", style: "gap:12px" }, fitBox(p.fit), h("div", { style: "flex:1;min-width:0;cursor:pointer", onclick: () => openPosting(p.id) }, h("div", { style: "font-weight:650" }, p.title), h("div", { class: "t2" }, p.company + (p.found_own_form ? " · found on the employer's own page" : ""))),
        p.picture ? h("a", { class: "btn sm quiet", href: `/api/file/${p.id}/${encodeURIComponent(p.picture)}`, target: "_blank", rel: "noopener" }, "Picture of the form") : null,
        key === "go" && p.state === "ready" && !busyNow ? button("Apply for me", () => autoFill(p.id, true), "primary sm") : null,
        key === "go" && p.state === "ready" && !busyNow ? button("Let me read it first", () => autoFill(p.id), "sm quiet") : null,
        key === "needs_you" && p.state !== "fit" && !busyNow ? button("Open it for me", () => autoFill(p.id), "sm") : null,
        key === "documents" ? button("Open", async () => openPosting(p.id), "sm") : null),
      key !== "go" ? h("p", { class: "small ink2", style: "margin:8px 0 0" }, p.word) : null,
      p.questions.length ? h("div", { style: "margin-top:10px" }, p.questions.map((q) => apQuestion(p, q, render))) : null))];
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
    h("div", { class: "tiles" }, tile(c.go, "ready to go", "good"), tile(c.questions, "wait for an answer", "warn"), tile(c.needs_you, "need you", "warn"), tile(c.by_hand, "yours to apply to")), head, how,
    ...(d.postings.length ? AP_STAGES.map(section).flat(3).filter(Boolean) : [h("div", { class: "empty" }, "No open posting yet. Find jobs first.")]),
    h("details", { style: "margin-top:18px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "How it behaves on an employer's site"),
      h("ul", { class: "small ink2" }, ["It is an ordinary browser with nothing disguised, typing at a person's pace.", "It fills only what a person can see. A field hidden from people is a trap for programs and is left alone.",
        "A check that asks who is there (a CAPTCHA) is always yours: it stops and tells you. A sign-in or a code from your mail is yours too, unless you let the app do those above.", "Few forms, far apart. Never LinkedIn or a job board's own apply button: your account there matters more than one application.",
        "Nothing is guessed: what is typed comes from your profile, your answers, or an answer you accepted."].map((t) => h("li", {}, t))))];
}

async function openPosting(id, again) {
  const panel = $("panel"), scroll = again && panel.querySelector(".body") ? panel.querySelector(".body").scrollTop : 0;
  let p;
  try { p = await api("postings/" + id); } catch (e) { toast(e.message); return; }
  const act = (label, fn, cls) => button(label, async () => { await fn(); closePanel(); render(); }, cls);
  const applyUrl = safeUrl((p.apply || {}).url) || safeUrl(p.url);
  const docs = (p.files || []).filter((f) => /\.pdf$/i.test(f)).map((f) => h("a", { class: "btn", href: `/api/file/${p.id}/${encodeURIComponent(f)}`, target: "_blank", rel: "noopener" }, /letter/i.test(f) ? "Letter" : "CV"));
  const w = p.writing || {}, canWrite = ["fit", "ready", "needs_him"].includes(p.state);
  const writeBox = canWrite ? h("div", { class: "card", style: "margin-bottom:14px" }, h("div", { class: "flex", style: "gap:12px" },
      docs.length ? [h("b", {}, "Your documents"), docs, p.folder ? button("Folder", () => api(`postings/${p.id}/open-folder`, "POST"), "quiet") : null, h("div", { class: "spacer" })] : null,
      w.running ? spin((w.step || "working") + (w.try > 1 ? ` (try ${w.try})` : "") + "… a minute or two")
        : S.writer ? button(docs.length ? "Write them again" : "Write the CV and the letter", async () => { await api(`postings/${p.id}/write`, "POST"); openPosting(p.id); pollSoon(); }, docs.length ? "" : "primary")
        : h("span", { class: "small muted" }, "Needs an AI: choose one under Profile, The AI."),
      !docs.length && !w.running && S.writer ? h("span", { class: "small muted" }, "From your facts only, checked word by word.") : null),
    !w.running && w.error ? h("p", { class: "small", style: "color:var(--bad);margin:10px 0 0" }, w.error) : null,
    !w.running && (w.refused || []).length ? h("ul", { class: "small muted", style: "margin:6px 0 0;padding-left:18px" }, w.refused.slice(0, 6).map((x) => h("li", {}, x))) : null) : null;
  if (w.running) { clearTimeout(writeT); writeT = setTimeout(() => { if (panel.classList.contains("on") && panel.dataset.id === p.id) openPosting(p.id, true); }, 2500); }
  panel.dataset.id = p.id;
  const facts = h("dl", { class: "kv" }, h("dt", {}, "Status"), h("dd", {}, p.state === "applied" ? stageChip(p) : stateChip(p.state)), h("dt", {}, "How to apply"), h("dd", {}, viaChip(p)),
    p.why ? [h("dt", {}, "Why"), h("dd", {}, p.why)] : null, p.needs ? [h("dt", {}, "Needs you"), h("dd", {}, p.needs)] : null,
    p.auto ? [h("dt", {}, "The form"), h("dd", {}, AUTO_WORD[p.auto.result] || p.auto.result, p.auto.why ? " · " + p.auto.why : "", (p.auto.questions || []).length ? " · asks: " + p.auto.questions.join("; ") : "", " (" + p.auto.at + ")")] : null,
    p.applied_on ? [h("dt", {}, "Applied"), h("dd", {}, p.applied_on + (p.by ? " · " + p.by : ""))] : null, p.proof ? [h("dt", {}, "Proof"), h("dd", {}, p.proof)] : null,
    h("dt", {}, "Found"), h("dd", {}, day(p.found) + " on " + (p.source || "?") + (p.published ? " · posted " + p.published : "")));
  const note = h("textarea", { placeholder: "A note of your own", value: p.note || "", rows: 2 });
  note.addEventListener("change", async () => { await api(`postings/${p.id}/note`, "POST", { note: note.value }); toast("Note saved"); });
  panel.replaceChildren(
    h("div", { class: "head" }, fitBox(p.fit, true), h("div", { style: "flex:1;min-width:0" }, h("div", { style: "font-weight:650;font-size:17px" }, p.title), h("div", { class: "t2" }, p.company + (p.location ? " · " + p.location : ""))), h("button", { class: "btn quiet", onclick: closePanel, "aria-label": "Close" }, "✕")),
    h("div", { class: "body" }, trackBox(p), writeBox, scoreBars(p) ? h("div", { class: "card", style: "margin:0 0 14px" }, scoreBars(p)) : null, facts, h("h3", {}, "Your note"), note,
      S.rubric.length ? h("details", { style: "margin-top:14px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "Score it yourself"), h("div", { style: "margin-top:10px" }, judgeForm(p.id, p.scores, () => { closePanel(); render(); }))) : null,
      p.site_notes ? h("details", { style: "margin-top:10px" }, h("summary", { class: "small ink2", style: "cursor:pointer" }, "What is known about this careers site"), h("div", { class: "posting small" }, p.site_notes.replace(/<!--.*?-->\s*/s, ""))) : null,
      h("h3", {}, "The posting"), h("div", { class: "posting" }, p.text || "(no text was kept)")),
    h("div", { class: "foot" }, applyUrl ? h("a", { class: "btn " + (p.state === "ready" ? "primary" : ""), href: applyUrl, target: "_blank", rel: "noopener noreferrer" }, p.state === "ready" ? "Apply on their site" : "Open the posting") : null,
      p.state === "ready" ? button("Fill in the form for me", () => autoFill(p.id)) : null,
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

// ============================================================== keeping up with work under way
let pollT;
const typing = () => document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && $("main").contains(document.activeElement) && true;
function pollSoon() { clearTimeout(pollT); pollT = setTimeout(tick, 2000); }
async function tick() {
  const was = JSON.stringify([S.search.running, (S.judging || {}).running, Object.keys(S.writing || {}), S.drafts, S.counts]);
  const looked = (S.sourcing || {}).running;
  try { await refresh(); } catch (e) { return pollSoon(); }
  if (looked && !(S.sourcing || {}).running && view === "sources" && !typing()) await render();
  const now = JSON.stringify([S.search.running, (S.judging || {}).running, Object.keys(S.writing || {}), S.drafts, S.counts]);
  const editing = (view === "profile" || view === "sources" || view === "judge") && !["profile", "criteria"].some((k) => JSON.parse(was)[3][k] && JSON.parse(was)[3][k].running && !(S.drafts[k] || {}).running);
  chat.sync();
  if (was !== now && !$("panel").classList.contains("on") && !(editing && typing()) && !(editing && was.slice(0, 20) === now.slice(0, 20) && view !== "profile")) { if (!(view === "profile" && typing())) await render(); }
  if (anythingRunning()) pollSoon();
}
setInterval(() => { if (!document.hidden && !anythingRunning() && !$("panel").classList.contains("on") && ["today", "shortlist", "pipeline"].includes(view) && !typing() && !chat.busy && !S.proposals.length) render(); }, 30000);   // an agent may be working on the same data

$("theme").onclick = () => { const r = document.documentElement; const dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; r.dataset.theme = dark ? "light" : "dark"; localStorage.setItem("jobs-theme", r.dataset.theme); };
if (localStorage.getItem("jobs-theme")) document.documentElement.dataset.theme = localStorage.getItem("jobs-theme");
render().then(() => { if (anythingRunning()) pollSoon(); });
