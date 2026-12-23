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
  fill(el, kids);
  return el;
}
function fill(el, ...kids) {
  el.replaceChildren(...kids.flat(Infinity).filter((kid) => kid !== null && kid !== undefined && kid !== false).map((kid) => (kid instanceof Node ? kid : document.createTextNode(String(kid)))));
}
const $ = (id) => document.getElementById(id);
async function api(path, method = "GET", body) {
  let r;
  try { r = await fetch("/api/" + path, { method, headers: method !== "GET" ? { "Content-Type": "application/json" } : {}, body: method === "GET" ? undefined : JSON.stringify(body || {}) }); }
  catch { const e = new Error("The app is not running."); e.down = true; throw e; }
  const d = await r.json().catch(() => ({ ok: false, error: "the app did not answer properly" }));
  if (r.status === 401) { const e = new Error(d.error); e.nokey = true; throw e; }
  if (!r.ok || d.ok === false) throw new Error(d.error || "something went wrong");
  return d;
}
// a word on what was done goes by itself; what went wrong stays until it is closed. `undo` is the way back from a slip.
let toastT;
function toast(msg, { bad, undo } = {}) {
  const t = $("toast"), close = () => t.classList.remove("on");
  ([...document.querySelectorAll("dialog[open]")].pop() || document.body).append(t);          // over an open dialog, not behind it
  fill(t, h("span", {}, msg), undo ? h("button", { onclick: () => { close(); undo().catch(fail); } }, "Undo") : null, bad ? h("button", { "aria-label": "Close", onclick: close }, "✕") : null);
  t.setAttribute("role", bad ? "alert" : "status");
  t.className = "toast on" + (bad ? " bad" : "");
  clearTimeout(toastT);
  if (!bad) toastT = setTimeout(close, undo ? 9000 : 3600);
}
const fail = (e) => toast(e.message || e, { bad: true });
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
const day = (t) => (t ? new Date(t * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "");
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : "");
const fitClass = (f, min) => (f === null || f === undefined ? "" : f >= min + 8 ? "a" : f >= min ? "b" : "c");
const fitBox = (f) => { const none = f === null || f === undefined; return h("div", { class: "fit " + fitClass(f, S.min_fit), title: none ? "Not scored yet" : "Fit " + Math.round(f) + " of 100" }, none ? "–" : Math.round(f)); };
const ICONS = { autopilot: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM10 8.5v7l6-3.5z", today: "M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10", jobs: "M5 6h14M5 12h14M5 18h9", pipeline: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z", sources: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18", profile: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20c1.2-3.500 4-5 7.5-5s6.3 1.5 7.5 5", spark: "M12 3l1.800 5.2L19 10l-5.2 1.800L12 17l-1.800-5.2L5 10l5.2-1.800z" };
function icon(name) { const el = document.createElement("span"); el.className = "ic"; el.innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICONS[name] || ""}"/></svg>`; return el; }
const STATE = { new: "To score", fit: "A fit", ready: "Documents ready", needs_him: "Needs you", applied: "Applied", skipped: "Passed over", failed: "Failed" };
const stageChip = (p) => h("span", { class: "chip " + ({ replied: "warn", interview: "blue", offer: "good", closed: p.outcome === "accepted" ? "good" : "" }[p.stage] || "") }, p.stage === "closed" ? "Closed" + (p.outcome ? ": " + p.outcome : "") : ((S.stages.find((s) => s.key === p.stage) || {}).name || "Applied"));
const lastMove = (p) => { const hst = p.history || []; return (hst[hst.length - 1] || {}).at || p.applied_on || ""; };
const shortDay = (iso) => { const d = new Date(String(iso).slice(0, 10) + "T12:00:00"); return isNaN(d) ? String(iso || "") : d.toLocaleDateString(undefined, { day: "numeric", month: "short" }); };
const sentLine = (p) => p.stage === "interview" && p.when ? "Interview " + shortDay(p.when) : p.stage === "closed" ? "closed " + shortDay(lastMove(p)) : "sent " + shortDay(p.applied_on) + (p.waiting_days ? " · " + p.waiting_days + (p.waiting_days === 1 ? " day" : " days") + " without news" : "");
const viaChip = (p) => h("span", { class: "chip " + (p.apply_tier === 0 ? "good" : p.apply_tier === 3 ? "warn" : ""), title: p.apply_via }, String(p.apply_via || "").split(" (")[0].split(",")[0]);
const spin = (text) => h("span", { class: "small ink2" }, h("span", { class: "spin" }), text);
const busy = (btn, fn) => async () => { btn.disabled = true; try { await fn(); } catch (e) { fail(e); } btn.disabled = false; };
function button(label, fn, cls) { const b = h("button", { class: "btn " + (cls || "") }, label); b.addEventListener("click", busy(b, fn)); return b; }
const away = (label, url, cls) => h("a", { class: cls, href: url, target: "_blank", rel: "noopener noreferrer" }, label);

const grow = (t) => { t.style.height = "auto"; t.style.height = Math.min(420, t.scrollHeight + 2) + "px"; };
document.addEventListener("input", (e) => { if (e.target.tagName === "TEXTAREA" && $("main").contains(e.target)) grow(e.target); });

// ============================================================== what was typed is never lost
// A field that belongs to no saved thing yet (an answer, a job being added) keeps its words here, whatever is drawn again or closed.
const typed = {};
function keepTyped(key, el) { if (typed[key] !== undefined) el.value = typed[key]; el.addEventListener("input", () => { typed[key] = el.value; }); return el; }
// A part of the profile being edited: {now: as it stands on the page, was: each key as it was read}. Drawn again, the page shows `now`;
// saving sends only the keys that changed, so what an agent wrote meanwhile stays.
const edits = {};
const shot = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, JSON.stringify(v)]));
const changes = (which) => { const e = edits[which]; return e ? Object.fromEntries(Object.entries(e.now).filter(([k, v]) => JSON.stringify(v) !== e.was[k])) : {}; };
const changed = (which) => Object.keys(changes(which)).length > 0;
function editing(which, fresh, draw) {
  const kept = changed(which) && edits[which].now, now = kept || fresh, el = draw(now);
  if (!kept) edits[which] = { now, was: shot(now) };                              // after drawing: an editor puts in the parts that are missing
  return el;
}
async function save(which) {
  const value = changes(which), r = changed(which) ? await api("profile/" + which, "PATCH", { value }) : {};
  edits[which].was = shot(edits[which].now);
  return r;
}
function leave() {
  if (!Object.keys(edits).some(changed)) return true;
  if (!confirm("What you changed on this page is not saved. Leave it all the same?")) return false;
  for (const k of Object.keys(edits)) delete edits[k];
  return true;
}
window.addEventListener("beforeunload", (e) => { if (Object.keys(edits).some(changed) || Object.values(typed).some((t) => t.trim())) e.preventDefault(); });

// ============================================================== state of the page
let S = null;                                   // /api/summary
const VIEWS = [["today", "Today"], ["jobs", "Jobs"], ["pipeline", "Applications"], ["autopilot", "Autopilot"], ["sources", "Sources"], ["profile", "Profile"]];
const HOME_OF = { passed: "jobs", judge: "jobs" };          // pages that belong under one of the six
const OLD = { shortlist: "jobs" };                          // what a page was called before, in a bookmark or an agent's answer
// the address is #VIEW, #profile/TAB, or #VIEW/ID with that posting open
const where = () => { const [v, x] = location.hash.slice(1).split("/"); return [OLD[v] || (DRAW[v] ? v : "today"), x || ""]; };
let view = "today", opened = "";                // the page shown, and the posting open on it
const ui = { sort: "fit", q: "", passedQ: "", places: [], stage: "", tab: "about" };
const areaOpen = (a) => S.setup_to_do.some((t) => t.area === a);
const address = () => "#" + view + (view === "profile" ? "/" + ui.tab : opened ? "/" + opened : "");

function nav() {
  const at = [...$("nav").children].indexOf(document.activeElement), c = S.counts, n = { jobs: c.fit + c.ready + c.needs_him, pipeline: S.in_progress || undefined };
  fill($("nav"), VIEWS.map(([k, name]) => h("button", { class: (HOME_OF[view] || view) === k ? "on" : "", "aria-current": (HOME_OF[view] || view) === k ? "page" : null, onclick: () => go(k) }, icon(k), h("span", { class: "lbl" }, name), n[k] !== undefined ? h("span", { class: "n" }, n[k]) : null,
    k === "profile" && (S.setup_to_do.length || S.proposals.length) ? h("span", { class: "dot", title: "Something to settle here" }) : null)));
  $("nav").querySelector(".on").scrollIntoView({ block: "nearest", inline: "nearest" });
  if (at >= 0) $("nav").children[at].focus();
}
function go(v, x) { const to = "#" + v + (x ? "/" + x : v === "profile" ? "/" + ui.tab : ""); if (to === location.hash) render(); else location.hash = to; }
function arrive() {
  const [v, x] = where();
  if (v === view && (v !== "profile" || x === ui.tab)) { if (x !== opened && v !== "profile") show(x); return; }
  if (!leave()) { location.hash = address(); return; }
  view = v; opened = v === "profile" ? "" : x; if (v === "profile" && x) ui.tab = x;
  document.querySelectorAll("dialog[open]").forEach(shut); window.scrollTo(0, 0);
  render();
}
window.addEventListener("hashchange", arrive);

async function refresh() {
  const was = S; S = await api("summary"); nav();
  if (was && S.auto.done && S.auto.done !== was.auto.done) { const r = S.auto.last || {}; if (r.error) fail(r.error); else if (r.say) toast(r.say); }         // what the autopilot was doing has ended
  if (S.update) $("theme").title = `Light or dark · version ${S.update.version}`;
}
const DRAW = { today: () => vToday(), jobs: () => vJobs(), passed: () => vPassed(), judge: () => vJudge(), autopilot: () => vAutopilot(), pipeline: () => vPipeline(), sources: () => vSources(), profile: () => vProfile() };      // called later: the views are in the scripts after this one
let drawing = 0, downT;
async function render() {
  const mine = ++drawing, main = $("main");
  main.setAttribute("aria-busy", "true");
  clearTimeout(downT);
  try {
    await refresh();
    if (mine !== drawing) return;
    const body = await DRAW[view]();
    if (mine !== drawing) return;                                    // something else was asked for meanwhile
    const at = (document.activeElement.closest("[data-id]") || { dataset: {} }).dataset.id, bench = $("bench");
    if (bench && body.id === "bench") { const list = () => bench.querySelector(".list"), top = list().scrollTop; bench.firstChild.replaceWith(body.firstChild); list().scrollTop = top; }         // the posting beside the list stays as it is
    else fill(main, chooseAI(), body);
    if (at && document.activeElement === document.body) (main.querySelector(`a[data-id="${at}"], [data-id="${at}"] a`) || main).focus({ preventScroll: true });
    wide = view === "jobs" ? beside() : undefined;
    requestAnimationFrame(() => main.querySelectorAll("textarea").forEach(grow));
    if (view === "jobs" && !opened && beside() && main.querySelector(".job")) step(main.querySelector(".job").dataset.id);
    else if (opened) await openPosting(opened);
    chat.sync();
  } catch (e) {
    if (mine !== drawing) return;
    fill(main, h("div", { class: "card", style: "margin-top:40px;max-width:640px" }, e.nokey ? [h("h2", {}, "Open the app from its start"),
      h("p", { class: "ink2" }, "This window has no key to your job search yet. Double-click start.bat in the app's folder (or run python jobs.py app): it opens the app here with its key.")]
      : [h("h2", {}, e.down ? "The app is not running" : "This page could not be shown"), h("p", { class: "ink2" }, e.down ? "Double-click start.bat in the app's folder (or run python jobs.py app). This page comes back by itself." : e.message),
        h("button", { class: "btn", onclick: render }, "Try again")]));
    if (e.down) downT = setTimeout(render, 3000);
  } finally { if (mine === drawing) main.setAttribute("aria-busy", "false"); }
}
