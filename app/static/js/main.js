"use strict";
// keeping up with work under way, and the start. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== keeping up with work under way
let pollT, behind = false;
// drawing a page again would take a field out from under the hand that types in it
const typing = () => document.activeElement.matches("#main textarea, #main select, #main input:not([type=checkbox])");
function pollSoon() { clearTimeout(pollT); pollT = setTimeout(tick, 2000); }
const underWay = () => JSON.stringify([S.search.running, S.judging, S.sourcing, S.writing, S.drafts, S.counts, S.auto]);
async function tick() {
  const was = underWay();
  try { await refresh(); } catch { return pollSoon(); }
  chat.sync();
  behind = behind || was !== underWay();
  if (behind && !typing() && view !== "judge") { behind = false; await render(); }
  if (anythingRunning() || (behind && view !== "judge")) pollSoon();
}
setInterval(() => { if (S && !document.hidden && !anythingRunning() && !document.querySelector("dialog[open]") && ["today", "jobs", "pipeline"].includes(view) && !typing() && !chat.busy && !S.proposals.length) render(); }, 30000);   // an agent may be working on the same data

$("theme").onclick = () => { const r = document.documentElement; const dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; r.dataset.theme = dark ? "light" : "dark"; localStorage.setItem("jobs-theme", r.dataset.theme); };
if (localStorage.getItem("jobs-theme")) document.documentElement.dataset.theme = localStorage.getItem("jobs-theme");
[view, opened] = where(); if (view === "profile") { ui.tab = opened || ui.tab; opened = ""; }
render().then(() => { if (S && anythingRunning()) pollSoon(); });
