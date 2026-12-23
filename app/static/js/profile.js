"use strict";
// the profile, and the AI it works with. The page's scripts share one scope and load in the order of index.html; main.js starts it.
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
  f.experience = f.experience || []; f.education = f.education || []; f.skills = f.skills || {}; if (Array.isArray(f.interests) || !f.interests) f.interests = {}; f.sections = f.sections || [];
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
    h("h3", {}, "Other sections of your CV"), h("div", { class: "hint" }, "Certifications, publications, volunteering: a heading, and one line each, printed as you write them."), repeat(f.sections, (x, del) => h("div", { class: "block" }, h("div", { class: "line" }, bind(x, "title", { placeholder: "Certifications" }), h("button", { class: "btn quiet danger sm", onclick: del }, "✕")), bindList(x, "items", { rows: 3 })), () => ({ title: "", items: [] }), "Add a section"),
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
    h("div", { class: "small ink2" }, A.ready ? (now.here ? "What it reads and writes stays on this computer or your own server." : `To write, it sends ${now.name} your facts, your earlier letters and the postings.`) : "Choose one below. Until then everything works by hand."),
    A.used[A.use] ? h("div", { class: "small muted" }, `This month: asked ${A.used[A.use].asked} times` + (A.used[A.use].out ? `, ${Math.round((A.used[A.use].in + A.used[A.use].out) / 1000)} thousand tokens` : "")) : null),
    A.ready ? button("Try it", async () => { toast("Asking it one small question"); toast((await api("ai/test", "POST")).say); await render(); }) : null),
    A.out ? h("p", { class: "small", style: "color:var(--bad);margin:10px 0 0" }, A.out + ". Scoring waits for the first one.") : null);
  const could = A.providers.filter((x) => x.id !== A.use && x.ready && (x.here || !(now && now.here)));
  const second = h("select", { "aria-label": "Backup" }, h("option", { value: "" }, "None"), could.map((x) => h("option", { value: x.id, selected: x.id === A.backup }, x.name + (x.model ? ", " + x.model : "") + (x.kind === "key" ? " (paid by use)" : ""))));
  second.addEventListener("change", async () => { try { await api("ai", "POST", { backup: second.value }); toast(second.value ? "It writes when the first one cannot" : "No backup"); } catch (e) { toast(e.message); } render(); });
  const spare = A.ready && could.length ? h("div", { class: "card" }, h("div", { class: "flex", style: "gap:12px;flex-wrap:wrap" }, h("div", { style: "flex:1;min-width:220px" }, h("b", {}, "When it is out"),
    h("div", { class: "small ink2" }, "Out of its limit, signed out or not reachable: another AI of yours writes and answers for an hour, then the first one is tried again. New postings wait to be scored by the first one, so that the ranking stays one ranking.")), second)) : null;
  const row = (x) => h("button", { class: "aipick " + (x.id === pick ? "on" : ""), "aria-pressed": String(x.id === pick), onclick: () => { ui.ai = x.id; render(); } },
    h("span", { class: "flex" }, h("b", {}, x.name), x.id === A.use && A.ready ? h("span", { class: "chip good" }, "in use") : x.kind === "plan" && x.installed ? h("span", { class: "chip" }, "on this computer") : x.has_key ? h("span", { class: "chip" }, "key kept") : null), h("span", { class: "small ink2" }, x.what));
  const groups = [["plan", "A plan you already have"], ["key", "A key, paid by use"], ["local", "On your own computer"]];
  const list = h("div", { class: "card" }, groups.map(([k, title]) => [h("h3", { style: k === "plan" ? "margin-top:0" : "" }, title), h("div", { class: "aipicks" }, A.providers.filter((x) => x.kind === k).map(row))]));
  return [h("h1", {}, "The AI"), h("p", { class: "ink2" }, "It scores postings, writes your CV and letters, and understands what you ask. Whichever you choose, what it writes is checked against your facts."), status, spare, list, p ? pAIone(p, A) : null];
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
      const { models: M, old } = await api("ai/models?of=" + p.id);
      list.replaceChildren(h("datalist", { id: "ai-models" }, M.map((m) => h("option", { value: m.id }, m.name + (m.free && p.kind === "key" ? " (free)" : "")))),
        h("div", { class: "hint" }, M.length ? `${M.length} to choose from` + (p.id === "openrouter" ? `, ${M.filter((m) => m.free).length} of them free (their names end in :free).` : ".") : p.kind === "local" ? "It is running but has no model yet: download one there first." : "It offers no model to this key."), ...(old ? [h("div", { class: "hint", style: "color:var(--bad)" }, old)] : []));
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
  out.push(h("div", { class: "card" }, factsEditor(f, pr), h("div", { class: "savebar" },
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
  out.push(h("div", { class: "card" }, criteriaEditor(c), h("div", { class: "savebar" },
    button("Save", async () => { const r = await api("profile/criteria", "PUT", { value: c }); toast(r.passed_over ? `Saved. ${r.passed_over} postings are passed over by it.` : "Saved"); await refresh(); if (areaOpen("applying") || areaOpen("about")) nextStep(); }, "primary"),
    button("Save and score everything again", async () => { await api("profile/criteria", "PUT", { value: c }); const r = await api("rejudge", "POST", {}); if (S.writer) await api("judge", "POST").catch(() => {}); toast(r.say); go("today"); pollSoon(); }))));
  return out;
}

async function pLook(P, M) {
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
  const pick = (k, options, now) => h("select", { onchange: (e) => { L[k] = options.find(([v]) => String(v) === e.target.value)[0]; saveAndShow(); } }, options.map(([v, n]) => h("option", { value: v, selected: v === now }, n)));
  const tabs = h("div", { class: "seg" }); const paintTabs = () => tabs.replaceChildren(...[["cv", "CV"], ["letter", "Letter"]].map(([k, n]) => h("button", { class: which === k ? "on" : "", onclick: () => { which = k; paintTabs(); show(); } }, n)));
  paintTabs();
  const ready = P.facts.name && (P.facts.experience || []).length;
  if (ready) show();
  const words = M.materials.filter((m) => /\.docx$/i.test(m.name));
  const own = h("select", { "aria-label": "Your own file" }, h("option", { value: "" }, "One of the designs below"), words.map((m) => h("option", { value: m.name, selected: m.name === L.own_file }, m.name)));
  const useOwn = async () => { const r = await api("own-file", "POST", { name: own.value }); toast(r.say); if (!r.own_file) return render();
    said.replaceChildren(h("p", { class: "small" }, r.say), h("p", { class: "small" }, r.opening ? `This sentence is replaced by one written for each posting: "${r.opening}"` : "It has no paragraph at the top that could be written for each posting, so none is put in."),
      r.not_there.length ? h("div", { class: "small ink2" }, "Not found in the file, so it is never changed there: ", h("ul", { style: "margin:4px 0 0;padding-left:18px" }, r.not_there.map((x) => h("li", {}, x)))) : ""); };
  const said = h("div", {});
  const mine = h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Your own CV file"), h("p", { class: "small ink2" }, "A Word file of yours can be your CV as it is: for each posting only its points, its opening and its skills are reworded or left out, in their places. It is sent as a Word file; a form that takes only a PDF gets the drawn design."),
    words.length ? h("div", { class: "flex", style: "gap:8px;flex-wrap:wrap" }, own, button("Use this", useOwn, "sm")) : h("p", { class: "small muted" }, "Add your CV as a .docx under About you first. A PDF cannot be written into."), said);
  return [h("h1", {}, "Your CV and letter"), h("p", { class: "ink2" }, "How every CV and letter written for you looks and is built. If you gave it a CV of yours, its sections and their order were taken from it; change anything."), mine,
    h("div", { class: "card" }, h("h3", { style: "margin-top:0" }, "Design"), designs,
      field("Accent colour", h("input", { type: "color", value: L.accent, onchange: (e) => { L.accent = e.target.value; paintDesigns(); saveAndShow(); } })),
      h("h3", {}, "Sections of the CV"), h("div", { class: "hint" }, "Tick, rename and order them as you want them."), order,
      field("Length of the CV", pick("pages", [[1, "One page"], [2, "Up to two pages"]], L.pages || 1), "A letter is always one page."),
      field("Paper", pick("paper", [["a4", "A4"], ["letter", "Letter (US, Canada)"]], L.paper || (["US", "CA"].includes((P.criteria.country || {}).code) ? "letter" : "a4"))),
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
