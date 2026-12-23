"use strict";
// one posting: its next step, its form's questions, its documents, and the look before it is sent. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== what an open posting waits for
// the stages `next` in the API gives (autopilot.stage_of), in the order one goes through them: their name and what they mean
const STAGES = [["documents", "To decide", "Good fits without a CV and a letter yet: have them written, or pass."],
  ["questions", "Questions", "The form asks something only you can answer. Answered once, it is used on every later form."],
  ["needs_you", "Needs you", "A step that is yours: a human check, a sign-in, a code from your mail."],
  ["to_check", "Form not read yet", "Prepare opens these forms, types nothing, and says what they ask."],
  ["go", "Ready to send", "The CV and the letter are written, and the form can be filled in."],
  ["by_hand", "Apply yourself", "A job board or a network, where a program must not apply, or a system that drops what a program sends. Your answers are there to copy. Prepare looks for the same opening on the employer's own page."]];
const applyUrl = (p) => safeUrl((p.apply || {}).url) || safeUrl(p.url);
const picture = (p) => (p.auto && p.auto.shot && p.files.some((f) => p.auto.shot.endsWith(f)) ? fileUrl(p, p.auto.shot) : null);         // of its form, filled in
const fileUrl = (p, path) => `/api/file/${p.id}/${encodeURIComponent(String(path).split(/[\\/]/).pop())}`;

const auto = async (path, body, word) => { const r = await api(path, "POST", body || {}); toast(r.say || word); await render(); pollSoon(); };
const fillIn = (p) => auto(`postings/${p.id}/auto`, {}, "A window opens with the form filled in. Read it, then press the last button yourself.");
const prepare = (cls) => button("Prepare everything", () => auto("autopilot/prepare", {}, "Looking for the employers' own forms, reading them, drafting answers. A few minutes."), cls);
async function write(ids) {
  let refused;
  for (const id of ids) try { await api(`postings/${id}/write`, "POST"); } catch (e) { refused = e; }          // one that is being written already holds up none of the others
  await render(); pollSoon();
  if (refused) throw refused;
  toast(ids.length > 1 ? "Writing them, two at a time." : "Writing: a minute or two.");
}

// the one next step of a posting, the same wherever it is shown; `there`: in the posting itself, where its questions are
function nextStep(p, there) {
  const cls = there ? "primary" : "sm", now = (p.next || {}).key, w = S.writing[p.id];
  if (w) return spin("Writing" + (w.step && w.step !== "starting" ? ": " + w.step : "") + "…");
  if (S.auto.running === p.id) return spin(S.auto.step || "Filling in the form…");
  if (now === "documents") return S.writer ? button("Write CV and letter", () => write([p.id]), cls) : there ? h("a", { class: "btn", href: "#profile/ai" }, "Choose an AI to write them") : null;
  if (now === "questions") return there ? null : h("a", { class: "btn sm", href: "#jobs/" + p.id }, "Answer");
  if (now === "needs_you" || now === "to_check" || (now === "go" && p.state !== "ready")) return button("Fill in, I press send", () => fillIn(p), cls);
  if (now === "go") return button("Send it for me", () => reviewOne(p.id), cls);
  if (now === "by_hand" && applyUrl(p)) return away("Apply on their site", applyUrl(p), "btn " + cls);
  return null;
}
// what can be done with all postings of one stage at once
function stageSteps(key, ps) {
  const todo = ps.filter((p) => !S.writing[p.id]), ready = ps.filter((p) => p.state === "ready");
  if (key === "documents" && S.writer && todo.length > 1) return [todo.length > 3 ? button("Write for the top three", () => write(todo.slice(0, 3).map((p) => p.id)), "sm") : null,
    button(`Write for all ${todo.length}`, () => { if (confirm(`Write a CV and a letter for all ${todo.length}? Each takes a minute or two; two are written at a time.`)) return write(todo.map((p) => p.id)); }, "sm quiet")];
  if ((key === "to_check" || key === "by_hand") && !S.auto.running) return [prepare("sm")];
  if (key === "go" && ready.length > 1 && !S.auto.running) return [button("Send these for me", () => reviewAll(ready), "sm"), button("Fill in, I press send", () => auto("autopilot/session", {}, "A window opens for each form, one after the other: read it and press send."), "sm quiet")];
  return [];
}

// ============================================================== what its form asks
function question(p, q) {
  const key = p.id + " " + q.question;
  const answer = async (value, everywhere) => { await api(`postings/${p.id}/answer`, "POST", { question: q.question, value, everywhere }); delete typed[key]; toast("Saved"); await render(); };
  if (q.theirs) return field(q.question, h("div", { class: "small ink2" }, "Only you may type this, on the site itself."));
  if (q.kind === "write") {
    const box = keepTyped(key, h("textarea", { rows: 5, value: q.draft || "" }));
    return field(q.question, h("div", {}, box,
      (q.problems || []).length ? h("div", { class: "hint bad" }, "The draft " + q.problems.join("; ") + ". Correct it before you use it.") : q.draft ? h("div", { class: "hint" }, "Drafted from your facts and checked against them. Read it; it is sent only once you accept it.") : null,
      h("div", { class: "flex", style: "margin-top:8px" }, button(q.draft ? "Use this answer" : "Save my answer", () => { if (!box.value.trim()) throw new Error("Nothing written yet"); return answer(box.value.trim(), false); }, "primary sm"),
        S.auto.running === "draft " + p.id ? spin("Drafting…") : S.writer ? button(q.draft ? "Draft again" : "Draft it from my facts", async () => { await auto(`postings/${p.id}/draft`, {}, "Drafting: about a minute."); delete typed[key]; }, "sm") : null)));
  }
  if (q.kind === "file" && !(q.options || []).length) return field(q.question, h("div", { class: "small ink2" }, "The form wants a paper of yours. Put it in the folder for your own papers (Profile, Applying), then press Prepare everything."));
  const box = keepTyped(key, (q.options || []).length ? h("select", {}, h("option", { value: "" }, "Choose…"), q.options.map((o) => h("option", { value: o }, o))) : h("input", { type: q.kind === "date" ? "date" : "text" }));
  return field(q.question, h("div", { class: "flex nowrap" }, box, button("Save", () => { if (!box.value.trim()) throw new Error("Choose or write an answer"); return answer(box.value.trim(), true); }, "primary sm")),
    q.kind === "file" ? "The form wants a paper of yours: choose which one. Not in the list? Put it in the folder for your own papers and press Prepare everything." : null);
}

// ============================================================== one posting, beside the list or over the page
const AUTO_WORD = { sent: "sent", filled: "filled, not sent", asks: "stopped at a question", needs_him: "needs you", failed: "could not be filled", unsure: "pressed send, no confirmation seen", not_sent: "pressed send, the page sent nothing", checked: "looked at" };
let opening = 0, drawn = {};
const beside = () => view === "jobs" && $("main").clientWidth >= 900;
const shut = (dialog) => { document.body.append($("toast")); dialog.close(); };
function closePanel() { if (!beside()) { opening++; opened = ""; history.replaceState(null, "", address()); } shut($("panel")); }
function show(id) { opened = id; if (id) openPosting(id); else closePanel(); }
function step(id) { opened = id; history.replaceState(null, "", address()); return openPosting(id); }          // to another posting of the same list: no new place to go back to
async function openPosting(id) {
  const mine = ++opening, box = beside() ? $("pane") : $("panel").firstElementChild;
  document.querySelectorAll("#jobs .job").forEach((row) => { if (row.dataset.id !== id) return row.removeAttribute("aria-current"); row.setAttribute("aria-current", "true"); if (beside()) row.scrollIntoView({ block: "nearest" }); });
  box.setAttribute("aria-busy", "true");
  let p;
  try { p = await api("postings/" + id); } catch (e) { if (mine === opening) fail(e); return; } finally { if (mine === opening) box.setAttribute("aria-busy", "false"); }
  if (mine !== opening) return;                                    // another one was opened meanwhile, or this one closed
  const again = drawn.id === id && drawn.box === box && box.querySelector(".body"), now = JSON.stringify([p, S.writing[id], S.auto.running.endsWith(id) && S.auto, S.writer]);
  if (!(again && (drawn.now === now || (box.contains(document.activeElement) && /TEXTAREA|SELECT|INPUT/.test(document.activeElement.tagName))))) {
    const at = again ? again.scrollTop : 0, wrote = again && drawn.writing && !p.writing.running;
    fill(box, postingView(p));
    box.querySelector(".body").scrollTop = at;
    drawn = { id, box, now, writing: (p.writing || {}).running };
    if (wrote) p.writing.error ? fail("It could not be written: " + p.writing.error) : toast("The CV and the letter are written.");
  }
  if (!beside() && !$("panel").open) $("panel").showModal();
}
// the page grew or shrank past the point where a posting stands beside the list
let wide;                                       // did it, when the jobs were last drawn?
new ResizeObserver(() => {
  if (view !== "jobs" || wide === undefined || wide === beside()) return;
  wide = !wide;
  if (wide) shut($("panel")); else { opened = ""; history.replaceState(null, "", address()); }
  render();
}).observe($("main"));
// after this one is done with: the next in the list, or back to the page it was opened from
function moveOn(id) {
  const rows = [...document.querySelectorAll("#jobs .job")], i = rows.findIndex((row) => row.dataset.id === id), next = rows[i + 1] || rows[i - 1];
  if (!beside()) closePanel(); else if (next) step(next.dataset.id); else { opened = ""; fill($("pane")); }
  return render();
}
async function applied(p) {
  await api(`postings/${p.id}/applied`, "POST", {});
  toast("Marked as applied. It is followed under Applications.", { undo: () => notApplied(p) });
  await moveOn(p.id);
}
async function notApplied(p) { await api(`postings/${p.id}/restore`, "POST"); toast(`${p.title} is open again.`); if (view === "jobs") step(p.id); else if (opened) closePanel(); await render(); }

// what the CV says in other words than their facts, each beside their own words, and what it leaves out
function besideFacts(b) {
  if (!b || !(b.reworded.length || b.not_printed.length)) return null;
  return h("details", { class: "fold" }, h("summary", {}, `The CV beside your facts: ${b.reworded.length} reworded, ${b.not_printed.length} left out`),
    b.reworded.map((x) => h("div", { class: "block small" }, h("div", { class: "muted" }, x.role), h("div", {}, x.now), h("div", { class: "ink2", style: "margin-top:4px" }, "Yours: " + x.was))),
    b.not_printed.length ? h("ul", { class: "small ink2", style: "padding-left:18px" }, b.not_printed.map((x) => h("li", {}, x))) : null);
}
function documents(p) {
  const files = (p.files || []).filter((f) => /\.(pdf|docx)$/i.test(f)), word = files.some((f) => /\.docx$/i.test(f)), w = p.writing || {};
  const missing = !files.length && p.next && p.next.key !== "documents" && S.writer && !w.running;                    // it waits for something else first, and has none
  if (!files.length && !w.error && !p.write_failed && !missing) return null;
  return h("section", {}, h("h3", {}, "Documents"),
    files.length ? h("div", { class: "flex" }, files.map((f) => away(/_CV\.docx$/i.test(f) ? "CV (your file)" : /_CV\.pdf$/i.test(f) ? (word ? "CV as a PDF, drawn" : "CV") : "Letter", fileUrl(p, f), "btn sm")),
      p.folder ? button("Folder", () => api(`postings/${p.id}/open-folder`, "POST"), "sm quiet") : null, S.writer && !w.running && p.state !== "applied" ? button("Write them again", () => write([p.id]), "sm quiet") : null) : missing ? button("Write CV and letter", () => write([p.id]), "sm") : null,
    !w.running && (w.error || (p.write_failed && p.write_failed.at > (p.tailored || 0))) ? h("p", { class: "small bad" }, w.error || "Last time they could not be written: " + p.write_failed.why) : null,
    !w.running && (w.refused || []).length ? h("ul", { class: "small ink2", style: "margin:6px 0 0;padding-left:18px" }, w.refused.slice(0, 6).map((x) => h("li", {}, x))) : null,
    files.length ? besideFacts(p.cv_beside_facts) : null);
}
function scoreBars(p) {
  if (!p.scores) return null;
  return h("div", { class: "bars" }, S.rubric.filter((d) => d.key in p.scores).map((d) => h("div", { class: "barline" }, h("span", {}, d.name || d.key), h("div", { class: "track" }, h("i", { style: `width:${p.scores[d.key] * 10}%` })), h("span", {}, p.scores[d.key]))));
}
function postingView(p) {
  const n = p.next || {}, sent = p.state === "applied", inPanel = !beside();
  const [first, ...later] = p.history || [], slip = first && first.was && !later.length && (p.auto || {}).result !== "sent";          // their own mark, with nothing after it (applying.restore)
  const says = n.word ? cap(n.word) + "." : sent ? cap(sentLine(p)) + "." : p.state === "skipped" ? "Passed over: " + (p.why || "") : p.state === "new" ? "Waits to be scored." : p.failed_why || STATE[p.state];
  const second = (n.key === "go" && p.state === "ready") || n.key === "questions" ? button("Fill in, I press send", () => fillIn(p)) : n.key === "needs_you" && safeUrl(p.needs_at) ? away("Open the page", p.needs_at, "btn") : null;
  const pass = button("Not for me", async () => { const why = prompt("Why not? (helps with the next ones)", ""); if (why === null) return; await api(`postings/${p.id}/decline`, "POST", { why }); toast("Passed over"); await moveOn(p.id); }, "quiet");
  const note = h("textarea", { "aria-label": "Your note", value: p.note || "", rows: 2, onchange: () => api(`postings/${p.id}/note`, "POST", { note: note.value }).then(() => toast("Note saved"), fail) });
  const facts = [["How to apply", [viaChip(p), (p.apply || {}).resolved ? " found on the employer's own page" : null]], ["Status", sent ? stageChip(p) : STATE[p.state]], ["Scored by", p.judged_by], ["Written by", p.written_by],
    ["The form", p.auto ? [AUTO_WORD[p.auto.result] || p.auto.result, p.auto.why ? " · " + p.auto.why : "", " (" + p.auto.at + ")", picture(p) ? [" · ", away("picture of it", picture(p))] : null] : null],
    ["Applied", p.applied_on ? p.applied_on + (p.by ? " · " + p.by : "") : null], ["Proof", p.proof], ["Found", day(p.found) + " on " + (p.source || "?") + (p.published ? " · posted " + p.published : "")]];
  return [h("header", { class: "head" }, fitBox(p.fit), h("div", { class: "who" }, h("h2", {}, p.title), h("div", { class: "ink2" }, [p.company, p.location].filter(Boolean).join(" · "), safeUrl(p.url) ? [" · ", away("Open the posting", p.url)] : null, applyUrl(p) && applyUrl(p) !== p.url ? [" · ", away("Open its form", applyUrl(p))] : null)),
      inPanel ? h("button", { class: "btn quiet", onclick: closePanel, "aria-label": "Close" }, "✕") : null),
    h("div", { class: "next" }, h("p", {}, says), h("div", { class: "flex" }, p.state === "skipped" ? button("Restore", async () => { await api(`postings/${p.id}/restore`, "POST"); toast("Back to be scored"); await moveOn(p.id); }, "primary") : nextStep(p, true), second, h("div", { class: "spacer" }),
      sent ? !slip ? null : button("Not applied after all", () => notApplied(p), "quiet") : button("I applied", () => applied(p), "quiet"), sent || p.state === "skipped" ? null : pass)),
    h("div", { class: "body" },
      (n.questions || []).length ? h("section", { class: "asks" }, h("h3", {}, "What its form asks"), n.questions.map((q) => question(p, q))) : null,
      trackBox(p), documents(p),
      p.scores || (p.why && p.state !== "skipped") ? h("section", {}, h("h3", {}, "Why it fits"), h("div", { class: "fits" }, h("p", {}, p.why), scoreBars(p))) : null,
      (p.to_copy || []).length ? h("details", { class: "fold", open: n.key === "by_hand" }, h("summary", {}, "Your answers, to copy into a form"),
        p.to_copy.map((x) => h("div", { class: "copy small" }, h("span", { class: "muted" }, x.what), h("span", {}, x.say), button("Copy", async () => { await navigator.clipboard.writeText(x.say); toast("Copied"); }, "sm quiet")))) : null,
      h("section", {}, h("h3", {}, "The posting"), h("div", { class: "posting" }, p.text || "(no text was kept)")),
      h("section", {}, h("h3", {}, "Your note"), note),
      S.rubric.length && !sent ? h("details", { class: "fold", open: p.state === "new" }, h("summary", {}, "Score it yourself"), judgeForm(p.id, p.scores, () => (p.state === "new" ? moveOn(p.id) : render()))) : null,
      p.site_notes ? h("details", { class: "fold" }, h("summary", {}, "What is known about this careers site"), h("div", { class: "posting small" }, p.site_notes.replace(/<!--.*?-->\s*/s, ""))) : null,
      h("dl", { class: "kv" }, facts.filter(([, v]) => v).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])))];
}

// ============================================================== before it is sent: what goes out, beside the button
function sheet(title, about, body, ...buttons) {
  const box = $("sheet");
  fill(box, h("div", { class: "detail", tabindex: -1, autofocus: true }, h("header", { class: "head" }, h("div", { class: "who" }, h("h2", {}, title), h("div", { class: "ink2" }, about))), h("div", { class: "body" }, body),
    h("footer", { class: "foot" }, buttons, h("div", { class: "spacer" }), h("button", { class: "btn quiet", onclick: () => shut(box) }, "Cancel"))));
  box.showModal();
}
const PRIVACY = "Sending accepts the employer's applicant privacy notice in your name.";
async function reviewOne(id) {
  const p = await api("postings/" + id), given = p.form_answers || {}, drafts = Object.entries(p.form_drafts || {}).filter(([q, d]) => d && d.text && !(d.problems || []).length && !given[q]);
  const send = () => { shut($("sheet")); return auto(`postings/${id}/auto`, { send: true }, "Applying for you. It takes a minute or two; you can leave this page."); };
  const said = [...Object.entries(given), ...drafts.map(([q, d]) => [q, d.text, "Drafted from your facts and checked against them; you have not read it yet."])];
  sheet("Send your application to " + p.company + "?", [p.title, applyUrl(p) ? " · goes to " + new URL(applyUrl(p)).host : null],
    h("div", { class: "look" }, h("iframe", { class: "preview", title: "The letter", src: fileUrl(p, p.letter) + "#toolbar=0&view=FitH" }),
      h("div", {}, h("div", { class: "flex" }, away("The letter in a new tab", fileUrl(p, p.letter), "btn sm"), away("The CV", fileUrl(p, p.cv), "btn sm"), picture(p) ? away("Picture of the form", picture(p), "btn sm") : null),
        said.length ? [h("h3", {}, "Your answers for this form"), said.map(([q, a, how]) => h("div", { class: "block small" }, h("b", {}, q), h("div", { class: "said" }, a), how ? h("div", { class: "hint" }, how) : null))] : null,
        h("p", { class: "small ink2" }, "Name, contact, permit, notice period and the like come from your profile. Anything the form asks that you have not answered stops it."), h("p", { class: "small ink2" }, PRIVACY))),
    button("Send it for me", send, "primary"), button("Fill in, I press send", () => { shut($("sheet")); return fillIn(p); }));
}
function reviewAll(ps) {
  const ticks = ps.map((p) => h("input", { type: "checkbox", checked: true, "aria-label": `${p.title} at ${p.company}`, onchange: () => count() })), ids = () => ps.filter((p, i) => ticks[i].checked).map((p) => p.id);
  const send = button("", () => { const chosen = ids(); shut($("sheet")); return auto("autopilot/session", { send: true, ids: chosen }, "Applying for you, one after the other. You can leave this page."); }, "primary");
  const count = () => { send.textContent = `Send ${ids().length} for me`; send.disabled = !ids().length; };
  count();
  sheet("Send these for you?", "One after the other, a few minutes apart. Take the tick away from one you want to look at first.",
    [h("ul", { class: "ticks" }, ps.map((p, i) => h("li", {}, h("label", {}, ticks[i], h("span", { class: "who" }, h("b", {}, p.title), h("span", { class: "ink2" }, p.company))), away("Letter", fileUrl(p, p.letter), "btn sm quiet"), away("CV", fileUrl(p, p.cv), "btn sm quiet")))), h("p", { class: "small ink2" }, PRIVACY)], send);
}

// ============================================================== a posting they found themselves
function addPosting() {
  const names = { title: "Role", company: "Company", location: "Where", url: "Its address", text: "Its text" };
  const f = Object.fromEntries(Object.keys(names).map((k) => [k, keepTyped("found " + k, k === "text" ? h("textarea", { rows: 12, placeholder: "Paste the whole posting here" }) : h("input", { type: k === "url" ? "url" : "text" }))]));
  const forget = () => Object.keys(f).forEach((k) => { delete typed["found " + k]; });
  fill($("panel").firstElementChild, h("header", { class: "head" }, h("div", { class: "who" }, h("h2", {}, "A job you found")), h("button", { class: "btn quiet", onclick: closePanel, "aria-label": "Close" }, "✕")),
    h("div", { class: "body" }, Object.entries(names).map(([k, name]) => field(name, f[k]))),
    h("footer", { class: "foot" }, button("Add", async () => {
      const r = await api("postings", "POST", Object.fromEntries(Object.entries(f).map(([k, el]) => [k, el.value.trim()])));
      forget(); closePanel();
      toast(r.already ? "That one is already here" : r.state === "skipped" ? "Passed over at once: " + r.why : "Added");
      if (r.state === "new" && S.writer) await api("judge", "POST").catch(() => {});             // a scoring under way takes it along
      await render(); pollSoon(); }, "primary"),
      Object.values(f).some((el) => el.value) ? h("button", { class: "btn quiet", onclick: () => { forget(); addPosting(); } }, "Empty the fields") : null));
  drawn = {};
  if (!$("panel").open) $("panel").showModal();
}
$("panel").addEventListener("cancel", (e) => { if (e.target === $("panel")) { e.preventDefault(); closePanel(); } });
$("sheet").addEventListener("cancel", (e) => { if (e.target === $("sheet")) { e.preventDefault(); shut($("sheet")); } });
$("panel").addEventListener("click", (e) => { if (e.target === $("panel")) closePanel(); });
$("sheet").addEventListener("click", (e) => { if (e.target === $("sheet")) shut($("sheet")); });
