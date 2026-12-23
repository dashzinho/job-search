"use strict";
// the jobs: the open ones, applications, passed over, scoring by hand. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== the open jobs: the list, and beside it the posting that is open
const jobsTabs = () => h("div", { class: "seg" }, [["jobs", "Open", S.counts.fit + S.counts.ready + S.counts.needs_him], ["judge", "To score", S.counts.new], ["passed", "Passed over"]].map(([k, name, n]) => h("button", { class: view === k ? "on" : "", "aria-current": view === k ? "page" : null, onclick: () => go(k) }, name, n ? h("span", { class: "muted" }, " " + n) : null)));
// Stage, place, words and order narrow the same list; a filter that would show nothing is not offered.
async function vJobs() {
  const [d, m] = await Promise.all([api("postings?" + new URLSearchParams({ state: "fit,ready,needs_him", sort: ui.sort, q: ui.q, limit: 1000 })), api("map")]);
  const NOWHERE = "\u0000nowhere", placeOf = {}; for (const pt of m.points) for (const x of pt.postings) placeOf[x.id] = pt.place;
  const place = (p) => placeOf[p.id] || NOWHERE, there = new Set(d.postings.map(place)), town = (x) => (x === NOWHERE ? "No place" : x.split(",")[0]);
  ui.places = ui.places.filter((x) => there.has(x));
  if (!d.postings.some((p) => p.next.key === ui.stage)) ui.stage = "";
  const stages = h("div", { class: "picks", id: "stages" }), places = h("div", { class: "picks", id: "places" }), about = h("div", {}), mapBox = h("div", {}), list = h("div", { class: "list" });
  const pick = (label, n, on, fn) => h("button", { class: "pick" + (on ? " on" : ""), "aria-pressed": String(!!on), onclick: fn }, label, n === undefined ? null : h("span", {}, n));
  const inPlace = (p) => !ui.places.length || ui.places.includes(place(p)), inStage = (p) => !ui.stage || p.next.key === ui.stage;
  const first = () => { const rows = [...list.querySelectorAll(".job")]; if (beside() && rows.length && !rows.some((row) => row.dataset.id === opened)) step(rows[0].dataset.id); };      // the open posting is one of those listed
  let map = null;
  const flip = (x) => { ui.places = ui.places.includes(x) ? ui.places.filter((y) => y !== x) : [...ui.places, x]; if (map) map.pick(ui.places); paint(); first(); };
  const toStage = (key) => { ui.stage = key; drawMap(); paint(); first(); };
  const drawMap = () => { const at = new Set(d.postings.filter(inStage).map((p) => p.id));
    map = ui.map ? tileMap(m.points.map((pt) => ({ ...pt, postings: pt.postings.filter((x) => at.has(x.id)) })).filter((pt) => pt.postings.length), (chosen) => { ui.places = [...chosen, ...ui.places.filter((x) => x === NOWHERE)]; paint(); first(); }, m.outlines) : null;
    fill(mapBox, map && map.el); if (map) map.pick(ui.places); };
  const paint = () => {
    const near = d.postings.filter(inPlace), same = d.postings.filter(inStage), rows = same.filter(inPlace), stage = STAGES.find(([k]) => k === ui.stage);
    fill(stages, pick("All", near.length, !ui.stage, () => toStage("")), STAGES.map(([k, name]) => { const n = near.filter((p) => p.next.key === k).length; return n || ui.stage === k ? pick(name, n, ui.stage === k, () => toStage(k)) : null; }));
    const count = {}; for (const p of same) count[place(p)] = (count[place(p)] || 0) + 1; for (const x of ui.places) count[x] = count[x] || 0;
    const towns = Object.keys(count).sort((a, b) => (a === NOWHERE) - (b === NOWHERE) || count[b] - count[a]), few = ui.allPlaces ? towns : towns.filter((x, i) => i < 5 || ui.places.includes(x));
    fill(places, pick("Everywhere", undefined, !ui.places.length, () => { ui.places = []; if (map) map.pick([]); paint(); first(); }), few.map((x) => pick(town(x), count[x], ui.places.includes(x), () => flip(x))),
      towns.length > few.length || (ui.allPlaces && towns.length > 5) ? h("button", { class: "btn quiet sm", onclick: () => { ui.allPlaces = !ui.allPlaces; paint(); } }, ui.allPlaces ? "Fewer" : `${towns.length - few.length} more`) : null,
      m.points.length ? h("button", { class: "btn quiet sm", "aria-expanded": String(!!ui.map), onclick: () => { ui.map = !ui.map; drawMap(); paint(); } }, "Map") : null, m.looking ? h("span", { class: "small muted" }, "Still placing some jobs…") : null);
    fill(about, stage ? h("div", { class: "about" }, h("p", { class: "small ink2" }, stage[2]), h("div", { class: "flex" }, stageSteps(ui.stage, rows))) : null);
    fill(list, rows.length ? rows.map(jobRow) : h("div", { class: "empty" }, S.counts.new && !d.total && !ui.q ? `Nothing scored a fit yet. ${S.counts.new} postings wait to be scored.` : ui.q ? `Nothing here with “${ui.q}”.` : "Nothing here yet."));
  };
  const words = h("input", { type: "search", "aria-label": "Filter", placeholder: "Title, company, reason…", value: ui.q, onchange: (e) => { ui.q = e.target.value; render(); } });
  drawMap(); paint();
  if (m.looking) setTimeout(() => { if (view === "jobs" && !typing()) render(); }, 6000);
  return h("div", { id: "bench" }, h("section", { id: "jobs", "aria-label": "Jobs", onkeydown: arrows }, h("div", { class: "tools" }, h("h1", {}, "Jobs"), jobsTabs()), stages, places, mapBox,
    h("div", { class: "tools" }, h("div", { class: "seg" }, [["fit", "Best fit"], ["easy", "Easiest"], ["new", "Newest"]].map(([k, name]) => h("button", { class: ui.sort === k ? "on" : "", "aria-pressed": String(ui.sort === k), title: k === "easy" ? "Easiest to apply to first" : null, onclick: () => { ui.sort = k; render(); } }, name))), words), about, list),
    h("section", { id: "pane", class: "detail", "aria-label": "The posting" }));
}
const jobRow = (p) => h("a", { class: "job", "data-id": p.id, href: "#jobs/" + p.id, "aria-current": p.id === opened ? "true" : null }, fitBox(p.fit),
  h("span", { class: "who" }, h("span", { class: "t1" }, p.title), h("span", { class: "t2" }, [p.company, (p.location || "").split(",")[0]].filter(Boolean).join(" · "))),
  S.writing[p.id] ? spin("Writing") : h("span", { class: "chip " + ({ go: "good", questions: "warn", needs_you: "warn" }[p.next.key] || "") }, STAGES.find(([k]) => k === p.next.key)[1]));
// up and down in the list with the arrows, and with j and k from anywhere on the page
function arrows(e) {
  const way = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1 }[e.key], rows = [...document.querySelectorAll("#jobs .job")];
  if (!way || e.ctrlKey || e.metaKey || e.altKey || view !== "jobs" || !beside() || document.querySelector("dialog[open]") || !rows.length) return;
  if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || (e.key.length > 1 && !e.target.closest(".job"))) return;
  const to = rows[Math.max(0, Math.min(rows.length - 1, rows.findIndex((r) => r.dataset.id === opened) + way))];
  e.preventDefault(); e.stopPropagation();
  to.focus({ preventScroll: true });
  if (to.dataset.id !== opened) step(to.dataset.id);
}
document.addEventListener("keydown", arrows);

// a small map of its own, drawn here: the outline of each country the jobs are in, a bubble for each town. No map
// service, no roads. Towns too close to tell apart share a bubble. Any number of bubbles can be chosen.
function tileMap(points, onPick, outlines) {
  const NS = "http://www.w3.org/2000/svg", H = 260, el = h("div", { class: "map", style: `height:${H}px` });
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
  const kard = (p) => h("a", { class: "kard" + (p.follow_up_due ? " due" : ""), "data-id": p.id, href: "#pipeline/" + p.id }, h("div", { class: "t1" }, p.title), h("div", { class: "t2" }, p.company),
    h("div", { class: "small muted", style: "margin-top:4px" }, sentLine(p)), p.follow_up_due ? h("div", { class: "small warn", style: "margin-top:2px" }, "Worth a follow-up") : null);
  const board = h("div", { class: "cols" }, S.stages.filter((s) => s.key !== "closed").map((s) => { const items = open.filter((p) => p.stage === s.key);
    return h("div", { class: "col" }, h("h3", {}, s.name, h("span", { class: "muted" }, items.length)), items.length ? items.map(kard) : h("div", { class: "small muted", style: "padding:6px" }, "—")); }));
  const out = [head];
  if (!d.postings.length) out.push(h("div", { class: "card empty" }, h("div", {}, "Nothing sent yet."), h("div", { class: "small", style: "margin-top:6px" }, "When you have applied to a job, press “I applied” on it. From then on it is followed here: an answer, an interview, an offer."),
    h("div", { style: "margin-top:14px" }, h("button", { class: "btn", onclick: () => go("jobs") }, "See your jobs"))));
  else out.push(h("p", { class: "ink2", style: "margin:0 0 16px" }, "Open one to say what happened: an answer, an interview, an offer. Or just tell the assistant."), board);
  if (closed.length) out.push(h("details", { class: "fold" }, h("summary", {}, `Closed · ${closed.length}`), h("div", { class: "list", style: "margin-top:10px" }, closed.map((p) => row(p, null, "pipeline")))));
  if (acc.accounts.length) out.push(h("details", { class: "fold" }, h("summary", {}, `Accounts on careers sites · ${acc.accounts.length}`), h("p", { class: "muted small" }, "Site and login only. A password is never kept here."),
    h("div", { class: "card flush" }, h("table", {}, h("tr", {}, ["Site", "Company", "Login", "Password", "Made"].map((x) => h("th", {}, x))),
      acc.accounts.map((a) => h("tr", {}, h("td", {}, a.host), h("td", {}, a.company), h("td", {}, a.login), h("td", { class: "muted" }, a.password), h("td", {}, a.made)))))));
  return out;
}
// where one application stands: a click moves it on, with what happened
function trackBox(p) {
  if (p.state !== "applied") return null;
  const box = h("section", { class: "block" });
  let pick = "";
  const draw = () => { const note = h("input", { type: "text", "aria-label": "What happened", placeholder: pick === "closed" ? "A word on it (optional)" : "What happened (optional)", style: "flex:1;min-width:160px" });
    const when = pick === "interview" ? h("input", { type: "date", "aria-label": "The day of the interview" }) : null;
    const outcome = pick === "closed" ? h("select", { "aria-label": "How it ended" }, S.outcomes.map((o) => h("option", { value: o }, cap(o)))) : null;
    const save = async (body) => { await api(`postings/${p.id}/stage`, "POST", body); toast("Saved"); await render(); };
    fill(box, h("div", { class: "flex" }, h("b", {}, "Where it stands"), h("div", { class: "spacer" }), p.stage !== "closed" ? button("I followed up", () => save({ event: "followed up" }), "sm quiet") : null),
      h("div", { class: "stagebar" }, S.stages.map((s) => h("button", { class: (p.stage === s.key ? "on " : "") + (pick === s.key ? "pick" : ""), "aria-pressed": String(p.stage === s.key || pick === s.key), onclick: () => { pick = pick === s.key || p.stage === s.key ? "" : s.key; draw(); } }, s.name))),
      pick ? h("div", { class: "flex", style: "margin-top:10px" }, outcome, when, note, button("Save", () => save({ stage: pick, note: note.value, when: when ? when.value : "", outcome: outcome ? outcome.value : "" }), "primary sm")) : null,
      h("ul", { class: "timeline" }, [...(p.history || [])].reverse().map((x) => h("li", {}, h("span", { class: "muted" }, shortDay(x.at)), h("span", {}, ((S.stages.find((s) => s.key === x.what) || {}).name || cap(x.what)) + (x.outcome ? ": " + x.outcome : "") + (x.when ? " · on " + shortDay(x.when) : "")),
        x.note ? h("span", { class: "ink2" }, x.note) : null)))); };
  draw();
  return box;
}
async function vPassed() {
  const d = await api("postings?" + new URLSearchParams({ state: "skipped", sort: "new", q: ui.passedQ, limit: 300 }));
  const find = h("input", { type: "text", "aria-label": "Search", placeholder: "Search title, company, reason…", value: ui.passedQ, style: "width:300px", onchange: (e) => { ui.passedQ = e.target.value; render(); } });
  return [h("div", { class: "tools" }, h("h1", {}, "Jobs"), jobsTabs(), find, h("div", { class: "spacer" }), h("span", { class: "muted small" }, `showing ${d.postings.length} of ${d.total}`)),
    h("div", { class: "card flush" }, h("table", {}, h("tr", {}, ["Found", "Role", "Company", "Fit", "Why", ""].map((x) => h("th", {}, x))),
      d.postings.map((p) => h("tr", {}, h("td", { class: "muted small", style: "white-space:nowrap" }, day(p.found)), h("td", {}, h("a", { href: "#passed/" + p.id }, p.title)), h("td", {}, p.company),
        h("td", {}, p.fit === null || p.fit === undefined ? "" : Math.round(p.fit)), h("td", { class: "small ink2" }, p.why || ""), h("td", {}, button("Restore", async () => { await api(`postings/${p.id}/restore`, "POST"); toast("Back to be scored"); render(); }, "quiet sm"))))))];
}

// ============================================================== scoring by hand
const scoreAll = () => { const j = S.judging || {}; return j.running ? spin(j.step) : S.writer ? button("Score them", async () => { await api("judge", "POST"); await render(); pollSoon(); }, "primary") : null; };
async function vJudge() {
  const n = await api("next");
  const head = h("div", { class: "tools" }, h("h1", {}, "Jobs"), jobsTabs(), n.none ? null : [h("div", { class: "spacer" }), scoreAll()]);
  if (n.none) return [head, h("div", { class: "card empty" }, "Nothing waits to be scored.")];
  return [head, h("div", { class: "halves" },
      h("div", { class: "card" }, h("h2", {}, n.title), h("div", { class: "ink2" }, n.company + (n.location ? " · " + n.location : ""), safeUrl(n.url) ? [" · ", away("Open the posting", n.url)] : null), h("div", { class: "posting" }, n.text || "(no text was kept for this posting)")),
      h("div", { class: "card", style: "margin-top:0" }, judgeForm(n.id, null, () => render())))];
}
function judgeForm(id, before, done) {
  const vals = Object.fromEntries(S.rubric.map((d) => [d.key, before && before[d.key] !== undefined ? before[d.key] : 5]));
  const total = S.rubric.reduce((a, d) => a + (+d.weight || 1), 0) || 1;
  const fitOut = h("div", { class: "fit" });
  const why = h("textarea", { "aria-label": "Why", placeholder: "One sentence: what the work is, and what speaks against it" });
  const out = h("select", { "aria-label": "Does one of your exclusions apply?", style: "width:100%" }, h("option", { value: "" }, "No, none of these"), S.exclude.map((x) => h("option", { value: x }, x.length > 90 ? x.slice(0, 90) + "…" : x)));
  const calc = () => { const f = Math.round((10 * S.rubric.reduce((a, d) => a + (+d.weight || 1) * vals[d.key], 0)) / total); const shown = out.value ? Math.min(f, 40) : f; fitOut.textContent = shown; fitOut.className = "fit " + fitClass(shown, S.min_fit); };
  out.addEventListener("change", calc);
  const sliders = S.rubric.map((d) => { const o = h("output", {}, vals[d.key]);
    return [h("div", { class: "slider" }, h("span", {}, d.name || d.key), h("input", { type: "range", min: 0, max: 10, step: 1, value: vals[d.key], "aria-label": d.name || d.key, oninput: (e) => { vals[d.key] = +e.target.value; o.textContent = vals[d.key]; calc(); } }), o), h("div", { class: "guide" }, d.guide || "")]; });
  const node = h("div", {}, h("div", { class: "flex", style: "gap:14px" }, fitOut, h("div", {}, h("b", {}, "Fit"), h("div", { class: "muted small" }, `From your weights. ${S.min_fit} or more is a fit.`))), sliders,
    h("h3", {}, "Does one of your exclusions apply?"), out, h("h3", {}, "Why"), why,
    h("div", { style: "margin-top:12px" }, button("Save", async () => { if (why.value.trim().length < 8) { why.focus(); throw new Error("Say in a sentence why."); } const r = await api(`postings/${id}/judge`, "POST", { scores: vals, why: why.value, out: out.value }); toast(r.state === "fit" ? "A fit, " + r.fit : "Passed over, " + r.fit); done(); }, "primary")));
  calc();
  return node;
}
