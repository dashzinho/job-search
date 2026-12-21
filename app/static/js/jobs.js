"use strict";
// the jobs: shortlist, applications, scoring by hand. The page's scripts share one scope and load in the order of index.html; main.js starts it.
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
    const flip = (x) => { ui.places = here.has(x) ? ui.places.filter((y) => y !== x) : [...ui.places, x]; map.pick(ui.places); show(); };
    const towns = [...m.points].sort((a, b) => b.postings.length - a.postings.length);
    chosen.replaceChildren(...[h("button", { class: "pick" + (here.size ? "" : " on"), onclick: () => { ui.places = []; map.pick([]); show(); } }, `Everywhere · ${d.total}`),
      ...towns.map((pt) => h("button", { class: "pick" + (here.has(pt.place) ? " on" : ""), onclick: () => flip(pt.place) }, `${pt.place.split(",")[0]} · ${pt.postings.length}`)),
      lost ? h("button", { class: "pick" + (here.has(NOWHERE) ? " on" : ""), onclick: () => flip(NOWHERE) }, `No place · ${lost}`) : null,
      m.points.length ? h("button", { class: "btn quiet sm", onclick: () => { ui.map = !ui.map; mapBox.hidden = !ui.map; mapBox.hidden || map.pick(ui.places); show(); } }, ui.map ? "Hide the map" : "Show the map") : null,
      m.looking ? h("span", { class: "small muted" }, "Still placing some jobs on the map…") : null].filter(Boolean));
    list.replaceChildren(...(rows.length ? rows.map((p) => row(p, rowAction(p))) : [none()])); };
  const map = tileMap(m.points, (places) => { ui.places = [...places, ...(ui.places.includes(NOWHERE) ? [NOWHERE] : [])]; show(); }, m.outlines);
  const mapBox = h("div", { hidden: !ui.map, style: "margin-bottom:12px" }, map.el);
  map.pick(ui.places); show();
  if (m.looking) setTimeout(() => { if (view === "shortlist" && !typing() && !$("panel").classList.contains("on")) render(); }, 6000);
  return [head, chosen, m.points.length ? mapBox : null, list];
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
