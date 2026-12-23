"use strict";
// today: what is next. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== today: what is next
function hello() { const hr = new Date().getHours(); return (hr < 5 ? "Good evening" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening") + (S.name ? ", " + S.name : "") + "."; }
// a posting in a list: its title opens it on the page it belongs to, and the whole row is that link; what can be done at once stands beside it
function row(p, actions, home = "jobs") {
  return h("div", { class: "row", "data-id": p.id }, fitBox(p.fit),
    h("div", { class: "who" }, h("a", { class: "t1", href: `#${home}/${p.id}` }, p.title), h("div", { class: "t2" }, [p.company, p.location].filter(Boolean).join(" · "))),
    h("div", { class: "why" }, p.state === "applied" ? cap(sentLine(p)) : ["questions", "needs_you"].includes(p.next.key) ? cap(p.next.word) : p.why),
    h("div", { class: "acts" }, actions));
}
async function startSearch(region) { await api("search", "POST", { region, judge: true }); toast("Searching… this takes a few minutes"); await render(); pollSoon(); }

const SETUP = [["about", "About you", "Give it your CV, letters you wrote, or a few notes. It drafts your profile; you correct it."],
  ["want", "What you are looking for", "Say it in your own words. It works out the searches and how each posting is scored."],
  ["applying", "What application forms ask", "Work permit, notice period, salary: asked once, used on every form."],
  ["sources", "Where to look", "The built-in job boards, and any site you already search on."]];
const openArea = (a) => (a === "sources" ? go("sources") : go("profile", a));
function setupCard() {
  const first = (SETUP.find(([a]) => areaOpen(a)) || [])[0];
  return h("div", { class: "card" }, SETUP.map(([a, name, what], i) => { const left = areaOpen(a), now = first === a;
    return h("div", { class: "step " + (left ? (now ? "now" : "") : "done") }, h("div", { class: "num" }, left ? i + 1 : "✓"),
      h("div", { class: "body" }, h("h3", {}, name), h("div", { class: "small ink2" }, what)),
      h("button", { class: "btn " + (now ? "primary" : ""), "aria-label": `${name}: ${left ? (now ? "start" : "open") : "change"}`, onclick: () => openArea(a) }, left ? (now ? "Start" : "Open") : "Change")); }));
}

async function vToday() {
  const c = S.counts, find = S.search, left = S.setup_to_do;
  const out = [h("div", { class: "tools" }, h("h1", {}, hello()), h("div", { class: "spacer" }),
    find.running ? spin(`Searching: ${find.step || "…"} · ${find.found} new`) : button("Find new jobs", () => startSearch(""), left.length ? "" : "primary"), h("button", { class: "btn", onclick: addPosting }, "Add a job I found")),
    !find.running && find.error ? h("p", { class: "small bad" }, "The last search stopped: " + find.error)
      : !find.running && find.done ? h("p", { class: "small muted" }, "Last search " + new Date(find.done * 1000).toLocaleString([], { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short" }) + (find.say ? " · " + find.say : "")) : null];
  if (S.update && S.update.new) out.push(h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "A new version is out"), h("div", { class: "small ink2" }, S.update.say + " Your data stays as it is.")),
    S.update.how === "git" ? button("Update now", async () => { const r = await api("update", "POST"); toast(r.say); setTimeout(() => location.reload(), 6000); }) : away("Download it", S.update.download, "btn")));
  if (left.length || S.proposals.length) {
    out.push(h("p", { class: "ink2" }, S.writer ? "A few things to settle before it can look for you. Answer the assistant's questions in your own words, or drop your CV there; or open a step and fill it in yourself." : "A few things to settle before it can look for you. About ten minutes."), setupCard());
    if (S.writer && S.proposals.length) { const mine = drawing, I = await api("interview"); if (mine !== drawing) return;
      const after = async () => { await refresh(); await chat.load(); window.scrollTo(0, 0); await render(); };
      if (I.proposals.profile) out.push(profileProposal(I.proposals.profile, after)); else if (I.proposals.criteria) out.push(criteriaProposal(I.proposals.criteria, after)); }
    if (left.length > 3) return out;
  }
  const R = S.round || {}, d = await api("postings?state=fit,ready,needs_him&sort=fit&limit=1000");
  if (R.running) out.push(h("div", { class: "card" }, spin("A round is under way: looking, scoring, writing, applying…")));
  else if (R.at) out.push(h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "The last round"), h("span", { class: "small muted" }, " " + R.at), h("div", { class: "small ink2" }, R.say))));

  const sent = c.applied ? (await api("postings?state=applied&limit=1000")).postings : [], due = sent.filter((p) => p.follow_up_due);
  const soon = sent.filter((p) => p.stage === "interview" && p.when && p.when >= new Date().toISOString().slice(0, 10)).sort((a, b) => (a.when < b.when ? -1 : 1));
  if (soon.length) out.push(h("div", { class: "bar" }, h("h2", {}, "Coming up")), h("div", { class: "list" }, soon.map((p) => row(p, null, "pipeline"))));

  // each stage with its first five, and what can be done with all of it; the rest is one press away in Jobs
  const section = (key, { name, note } = {}) => {
    const ps = d.postings.filter((p) => p.next.key === key), [, stage, about] = STAGES.find(([k]) => k === key);
    if (!ps.length) return;
    out.push(h("div", { class: "bar" }, h("h2", {}, name || stage, h("span", { class: "muted" }, " " + ps.length)), h("div", { class: "spacer" }), stageSteps(key, ps),
      ps.length > 5 ? h("button", { class: "btn sm quiet", onclick: () => { ui.stage = key; go("jobs"); } }, `All ${ps.length}`) : null),
      h("p", { class: "small ink2" }, note || about),
      h("div", { class: "list" }, ps.slice(0, 5).map((p) => row(p, [nextStep(p), p.state === "ready" ? button("I applied", () => applied(p), "sm quiet") : null]))));
  };
  section("needs_you"); section("questions"); section("go"); section("to_check");
  section("documents", { name: "Best fits", note: "Not decided yet: have the CV and the letter written, or open one and pass it over." });
  section("by_hand");
  const loose = S.questions_open.filter((q) => !d.postings.some((p) => (p.next.questions || []).some((x) => x.question === q)));          // asked by a form of a posting that is not open any more
  if (loose.length) out.push(h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "A form asked something only you can answer: "), loose[0]), h("button", { class: "btn sm", onclick: () => go("profile", "applying") }, "Answer")));

  if (due.length) { const moved = async (p, body, word) => { await api(`postings/${p.id}/stage`, "POST", body); toast(word); await render(); };
    out.push(h("div", { class: "bar" }, h("h2", {}, "Worth a follow-up", h("span", { class: "muted" }, " " + due.length))), h("p", { class: "small ink2" }, `No news for ${S.follow_up_days} days or more. A short message often gets an answer.`),
      h("div", { class: "list" }, due.map((p) => row(p, [button("I followed up", () => moved(p, { event: "followed up" }, "Noted"), "sm"), button("No answer", () => moved(p, { stage: "closed", outcome: "no answer" }, "Closed"), "sm quiet")], "pipeline")))); }

  if (c.new) out.push(h("div", { class: "bar" }, h("h2", {}, "New postings", h("span", { class: "muted" }, " " + c.new))), h("div", { class: "card flex" }, h("div", { class: "who" }, h("div", {}, c.new === 1 ? "One posting waits to be scored" : c.new + " postings wait to be scored"),
      h("div", { class: "small ink2" }, "Each is read and scored on your dimensions; the fits come to your jobs."), !S.judging?.running && S.judging?.error ? h("div", { class: "small bad" }, S.judging.error) : null),
    scoreAll(), h("button", { class: "btn quiet", onclick: () => go("judge") }, "By hand")));
  if (!d.postings.length && !c.new) out.push(h("div", { class: "empty" }, left.length ? "Your jobs appear here once it knows what to look for." : "No open job yet. Press Find new jobs."));
  if (!R.at && !R.running && S.writer && !left.length) out.push(h("div", { class: "bar" }, h("h2", {}, "Every day")), h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "Let it work every day"),
      h("div", { class: "small ink2" }, "Once a day it looks for new jobs, scores them, writes the CV and the letter for the best ones and gets their forms ready. Nothing is sent unless you allow that separately.")),
    button("Every day at 07:30", () => auto("autopilot/daily", { at: "07:30" }), "sm"), button("Once, now", () => auto("autopilot/run", {}, "Started. You can leave this page."), "sm quiet")));
  return out;
}
