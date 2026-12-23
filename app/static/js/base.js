"use strict";
// small tools, and the state of the page. The page's scripts share one scope and load in the order of index.html; main.js starts it.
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
  const r = await fetch("/api/" + path, { method, headers: method !== "GET" ? { "Content-Type": "application/json" } : {}, body: method === "GET" ? undefined : JSON.stringify(body || {}) });
  const d = await r.json().catch(() => ({ ok: false, error: "the app did not answer properly" }));
  if (r.status === 401) { const e = new Error(d.error); e.nokey = true; throw e; }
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
const AUTO_WORD = { sent: "sent", filled: "filled, not sent", asks: "stopped at a question", needs_him: "needs you", failed: "could not be filled", unsure: "pressed send, no confirmation seen", not_sent: "pressed send, the page sent nothing", checked: "looked at" };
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

const grow = (t) => { t.style.height = "auto"; t.style.height = Math.min(420, t.scrollHeight + 2) + "px"; };
document.addEventListener("input", (e) => { if (e.target.tagName === "TEXTAREA" && $("main").contains(e.target)) grow(e.target); });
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
const DRAW = { autopilot: () => vAutopilot(), today: () => vToday(), shortlist: () => vShortlist(), pipeline: () => vPipeline(), judge: () => vJudge(), passed: () => vPassed(), sources: () => vSources(), profile: () => vProfile() };      // called later: the views are in the scripts after this one
async function render() {
  try {
    await refresh();
    const body = await (DRAW[view] || vToday)();
    $("main").replaceChildren(...[assistant(), body].flat().filter(Boolean));
    requestAnimationFrame(() => $("main").querySelectorAll("textarea").forEach(grow));
    chat.sync();
  } catch (e) {
    $("main").replaceChildren(e.nokey ? h("div", { class: "card", style: "margin-top:40px" }, h("h2", {}, "Open the app from its start"),
      h("p", { class: "ink2" }, "This window has no key to your job search yet. Double-click start.bat in the app's folder (or run python jobs.py app): it opens the app here with its key."))
      : h("div", { class: "empty" }, "The app is not answering: " + e.message));
  }
}
