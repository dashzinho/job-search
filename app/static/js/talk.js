"use strict";
// saying what you want: the assistant box and the conversation. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== the assistant: say what you want
function working() {
  const out = [];
  if (S.search.running) out.push(spin(`Searching: ${S.search.step || "…"} · ${S.search.found} new`));
  if ((S.judging || {}).running) out.push(spin("Scoring: " + (S.judging.step || "…")));
  if ((S.sourcing || {}).running) out.push(spin("Looking for places that fit you: " + (S.sourcing.step || "…")));
  const w = Object.keys(S.writing || {}).length; if (w) out.push(spin(`Writing ${w === 1 ? "a CV and a letter" : w + " CVs and letters"}…`));
  for (const k of ["profile", "criteria"]) if ((S.drafts[k] || {}).running) out.push(spin(k === "profile" ? "Reading your documents…" : "Working out your search…"));
  if (S.auto.running) out.push(spin((RUNS[S.auto.running] || "Filling a form") + (S.auto.step ? ": " + S.auto.step : "") + "…"));
  return out;
}
const anythingRunning = () => S && (S.auto.running || S.search.running || (S.sourcing || {}).running || (S.judging || {}).running || Object.keys(S.writing || {}).length || ["profile", "criteria"].some((k) => (S.drafts[k] || {}).running));
const chooseAI = () => (S.writer || view !== "today" ? null : h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "Choose the AI it works with"), h("div", { class: "small ink2" }, "It scores jobs, writes your letters and talks with you. Your Claude or ChatGPT plan, a key, or a free model on this computer. Until then everything works by hand.")),
  h("button", { class: "btn", onclick: () => go("profile", "ai") }, "Choose")));
// who gets to read what they write or drop here
const whoReads = () => (!S.writer ? "Kept on this computer." : S.writer_here ? `Kept on this computer; ${S.writer} reads it here or on your own network.` : `Kept on this computer, and sent to ${S.writer} when it reads or writes for you.`);

// a draft to accept: what they correct in it stays while the page is drawn again, and is gone once it is accepted or a newer draft took its place
function proposal(which, value, draw) {
  const key = "draft " + which;
  if (edits[key] && edits[key].now.made !== value.made) {
    if (changed(key)) toast("A newer draft took the place of the one you were correcting. Look at it before you accept.", { bad: true });
    delete edits[key];
  }
  return editing(key, JSON.parse(JSON.stringify(value)), draw);
}
async function accept(which, body) {
  try { await api("accept/" + which, "POST", body); } catch (e) { await render(); throw e; }          // refused, perhaps because a newer one came in: the page shows it
  delete edits["draft " + which]; delete edits[which === "profile" ? "facts" : "criteria"];
}
function profileProposal(prop, after) {
  return proposal("profile", { made: prop.made, facts: prop.facts || {}, projects: prop.projects || {}, style: prop.style || "" }, (d) => h("div", { class: "card proposal" }, h("h3", {}, "A draft of your profile"), h("p", { class: "small ink2" }, "Nothing is kept until you accept. Correct what is wrong: after this, only what stands here may be said about you."),
    (prop.questions || []).length ? h("div", { class: "block" }, h("b", { class: "small" }, "Worth checking"), h("ul", { class: "small ink2" }, prop.questions.map((q) => h("li", {}, q)))) : null,
    factsEditor(d.facts, d.projects), h("h3", {}, "How you write (seen in your documents)"), bindArea(d, "style", { rows: 5, "aria-label": "How you write" }),
    h("div", { class: "savebar" }, button("Accept as my profile", async () => { if (!d.facts.name) throw new Error("Your name is missing."); await accept("profile", { ...d, layout: prop.layout || {} }); toast("Your profile is set"); await after(); }, "primary"))));
}
function criteriaProposal(prop, after) {
  return proposal("criteria", prop, (d) => h("div", { class: "card proposal" }, h("h3", {}, "A draft of your search and scoring"), h("p", { class: "small ink2" }, "From what you said. Nothing is kept until you accept; change anything that is not you."),
    (prop.questions || []).length ? h("div", { class: "block" }, h("b", { class: "small" }, "It was not sure about"), h("ul", { class: "small ink2" }, prop.questions.map((q) => h("li", {}, q))), h("div", { class: "hint" }, "Just correct the draft where the answer matters.")) : null,
    criteriaEditor(d, true), h("div", { class: "savebar" }, button("Accept", async () => { await accept("criteria", d); toast("Your search is set"); await refresh();
      if (S.counts.fit + S.counts.skipped > 0 && confirm("Score the postings you already have again under this?")) { await api("rejudge", "POST", {}); await api("judge", "POST").catch(() => {}); } await after(); }, "primary"))));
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
  chat.foot = h("div", { class: "dockfoot" });
  chat.input = h("textarea", { rows: 1, "aria-label": "Your message" });
  chat.input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); chat.send(); } });
  chat.input.addEventListener("input", () => { chat.input.style.height = "auto"; chat.input.style.height = Math.min(160, chat.input.scrollHeight) + "px"; });
  const pick = fileInput((files) => take(files));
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
      catch (e) { chat.busy = false; chat.said = ""; chat.input.value = text; fail(e); chat.paint(true); }
    } else {
      const after = chat.I.turns.length; chat.local.push({ who: "you", text, after }); chat.paint(true);
      try { const r = await api("ask", "POST", { text }); chat.local.push({ who: "app", text: r.say || "Done.", did: r.did || [], after }); chat.busy = false; if (r.q) ui.q = r.q;
        const to = OLD[r.view] || r.view; if (to && to !== view) go(to); else await render(); pollSoon(); }
      catch (e) { chat.local.push({ who: "app", text: "That did not work: " + e.message, after }); chat.busy = false; }
      chat.paint(true);
    }
    chat.input.focus();
  };
  const take = async (files) => {
    if (!files.length || chat.busy) return;
    chat.busy = true; chat.said = "Reading " + files.map((f) => f.name).join(", ") + "…"; chat.paint(true);
    const names = await upload(files);
    if (names.length) { try { chat.I = await api("interview/files", "POST", { names }); } catch (e) { fail(e); } }
    chat.busy = false; chat.said = ""; pick.value = ""; await refresh(); chat.paint(true);
    if ((view === "today" || view === "profile") && !typing()) await render();
    pollSoon();
  };
  const el = $("dock");
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("over"); });
  el.addEventListener("dragleave", (e) => { if (!el.contains(e.relatedTarget)) el.classList.remove("over"); });
  el.addEventListener("drop", (e) => { e.preventDefault(); el.classList.remove("over"); take([...e.dataTransfer.files]); });
  el.replaceChildren(
    h("div", { class: "dockhead" }, h("span", { class: "logo sm" }, icon("spark")), h("div", {}, h("b", {}, "Assistant"), hint), h("div", { class: "spacer" }),
      h("button", { class: "btn quiet sm", title: "Hide the conversation", "aria-label": "Hide the conversation", onclick: () => dockOpen(false) }, "✕")),
    steps, talk, work, chips,
    h("div", { class: "say" }, h("button", { class: "clip", title: "Add a file: your CV, letters, notes (PDF, Word, text)", "aria-label": "Add a file", onclick: () => pick.click() }, "+"), pick, chat.input, h("button", { class: "send", "aria-label": "Send", onclick: () => chat.send() }, "↑")),
    chat.foot,
    h("div", { class: "dropnote" }, "Drop your files here"));
  $("dockfab").onclick = () => dockOpen(!document.body.classList.contains("dock-open"));
  $("dockfab").replaceChildren(icon("spark"), h("span", { class: "lbl" }, "Ask the assistant"));
  chat.el = el;
}
chat.sync = () => {                       // after every look at the app: is there a conversation to show, and is it up to date
  document.body.classList.toggle("has-dock", !!S.writer);
  if (!S.writer) return;
  if (!chat.el) { buildDock(); const saved = localStorage.getItem("jobs-dock"); document.body.classList.toggle("dock-open", (saved === null ? S.setup_to_do.length > 0 : saved === "1") && innerWidth >= 1100); }
  chat.foot.textContent = whoReads();
  for (const [k, name] of [["search", "The search"], ["judging", "The scoring"]]) {             // work that just ended says how it went, in the conversation
    const w = S[k] || {}, was = chat["was-" + k];
    chat["was-" + k] = !!w.running;
    if (was && !w.running && chat.I) { chat.local.push({ who: "app", text: name + " is finished. " + (w.error ? "It failed: " + w.error : w.say || ""), after: chat.I.turns.length }); chat.sig = ""; }
  }
  if (!chat.busy) chat.load();
};
