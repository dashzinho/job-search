"use strict";
// keeping up with work under way, and the start. The page's scripts share one scope and load in the order of index.html; main.js starts it.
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
