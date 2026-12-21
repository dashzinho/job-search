"use strict";
// today: what is next. The page's scripts share one scope and load in the order of index.html; main.js starts it.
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
