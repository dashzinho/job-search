"use strict";
// where it looks. The page's scripts share one scope and load in the order of index.html; main.js starts it.
// ============================================================== sources
async function vSources() {
  const [d, P] = await Promise.all([api("sites"), api("profile")]);
  const c = P.criteria, set = async (value, msg) => { await api("profile/criteria", "PATCH", { value }); toast(msg || "Saved"); await render(); };
  const read = (name, on, label) => set({ sources: { ...c.sources, [name]: on } }, on ? `${label} is read on every search` : `${label} is left out`);
  const land = (d.country || {}).name || "", mine = d.boards.filter((x) => x.covers), elsewhere = d.boards.filter((x) => !x.covers);
  const board = (x) => {
    const box = h("input", { type: "checkbox", checked: x.on, disabled: x.takes_key && !x.has_key, onchange: (e) => read(x.name, e.target.checked, x.label).catch(fail) });
    const parts = (x.parts || []).map((p) => h("input", { type: "password", "aria-label": `${p} for ${x.label}`, autocomplete: "off", placeholder: x.has_key ? `${p} (kept)` : p, class: "w170" }));
    const key = x.takes_key ? h("div", { class: "flex small" }, x.has_key ? h("span", { class: "chip good" }, "key kept") : away("Get a free key", x.get), parts,
      button(x.has_key ? "Replace" : "Keep the key", async () => { if (parts.some((i) => !i.value.trim())) throw new Error("Fill in " + x.parts.join(" and ")); await api("sources/key", "POST", { name: x.name, key: parts.map((i) => i.value.trim()) }); await read(x.name, true, x.label); }, "sm"),
      x.has_key ? button("Forget it", async () => { await api("sources/key", "POST", { name: x.name, forget: true }); toast("Forgotten"); await render(); }, "quiet danger sm") : null) : null;
    return h("div", { class: "board" }, h("label", {}, box, h("b", {}, x.label), h("span", { class: "small ink2" }, x.what)), key);
  };
  const lin = h("input", { type: "checkbox", checked: (c.auto || {}).linkedin !== false, onchange: async () => {
    if (lin.checked && !confirm("LinkedIn's rules forbid programs that read its pages, an AI in your own browser included. It can restrict or close your account for it. Switch it on all the same?")) { lin.checked = false; return; }
    try { await api("autopilot/alone", "POST", { what: "linkedin", value: lin.checked }); toast(lin.checked ? "An agent may read LinkedIn for you" : "LinkedIn is not read"); } catch (e) { fail(e); }
    await render(); } });
  const builtIn = [mine.length ? mine.map(board) : h("p", { class: "small ink2" }, land && !d.country.code ? `Add the two letters of ${land} (Profile, What you want): they say which boards cover it.` : land ? `No built-in board covers ${land} yet: your own sites and the places found for you below are what is read.` : "Say which country you look in (Profile, What you want) to see the boards for it."),
    h("div", { class: "board" }, h("label", {}, lin, h("b", {}, "LinkedIn"), h("span", { class: "small ink2" }, "Not read by the app: an agent that can drive your browser reads it, with your own sign-in, once a day at most. LinkedIn's rules forbid this, and it can restrict or close your account for it. A posting you found there yourself can always be added by hand."))),
    elsewhere.length ? h("p", { class: "small muted" }, "For other countries: " + elsewhere.map((x) => `${x.label} (${x.countries.join(", ")})`).join(", ") + ".") : null];
  const name = keepTyped("site name", h("input", { type: "text", "aria-label": "Its name", placeholder: "A name, e.g. Acme careers", style: "flex:1;min-width:170px" }));
  const url = keepTyped("site address", h("input", { type: "url", "aria-label": "Its address", placeholder: "The address of your search there, filters included (a bookmark)", style: "flex:2;min-width:250px" }));
  const BROWSER = "This site only shows its jobs in a real browser, so a search skips it. It is read only when an agent that can drive your browser does it (Claude Code with its Chrome extension: ask it to read my job sites). Codex by itself cannot.";
  const how = (s) => s.how === "fetch" ? h("span", { class: "chip good", title: s.ats ? "Read from the employer's own job board on every search." : "Read on every search." }, "Works: read on every search")
    : s.how === "browser" ? h("div", {}, h("span", { class: "chip warn" }, "Skipped: needs a browser"), h("div", { class: "small ink2" }, BROWSER))
    : h("span", { class: "chip", title: "The app could not find any job there. Check the address, or press Read now." }, "Nothing found there yet");
  const works = d.sites.filter((s) => s.how === "fetch").length, skipped = d.sites.filter((s) => s.how === "browser").length;
  const tally = d.sites.length ? h("p", { class: "ink2 small" }, `${works} of ${d.sites.length} are read by the app on every search.` + (skipped ? ` ${skipped} only open in a browser and are skipped; you can remove them or keep them as bookmarks.` : "")) : null;
  const sites = d.sites.length ? h("table", {}, h("tr", {}, ["Site", "How it is read", "Last read", ""].map((x) => h("th", {}, x))), d.sites.map((s) => h("tr", {},
    h("td", {}, h("b", {}, s.name), h("div", { class: "small" }, safeUrl(s.url) ? away(s.url.length > 64 ? s.url.slice(0, 64) + "…" : s.url, s.url) : s.url)),
    h("td", {}, how(s)), h("td", { class: "muted small" }, s.read || ""),
    h("td", { style: "white-space:nowrap" }, s.how === "browser" ? null : button("Read now", async () => { const r = await api(`sites/${s.key}/read`, "POST"); toast(r.how === "fetch" ? `${r.found} new postings` : "This one has to be read in your browser by your agent"); await render(); }, "sm"), " ",
      button("Remove", async () => { if (confirm("Remove " + s.name + "?")) { await api("sites/" + s.key, "DELETE"); await render(); } }, "quiet danger sm"))))) : h("div", { class: "empty" }, "No site of your own yet.");
  const none = h("label", { class: "flex small ink2 tick" }, h("input", { type: "checkbox", checked: !!c.no_own_sites, onchange: (e) => set({ no_own_sites: e.target.checked }).catch(fail) }), "I have no sites of my own to add");
  return [h("h1", {}, "Where it looks"),
    h("h2", {}, "Job boards built in" + (land ? ` for ${land}` : "")), h("div", { class: "card" }, builtIn),
    h("h2", {}, "Places that fit you"), h("div", { class: "card flex" }, h("div", { class: "who" }, h("b", {}, "Find job boards and employers for me"), h("div", { class: "small ink2" }, (d.looking || {}).running ? d.looking.step + "…" : d.suggested ? d.suggested.say : "From what you are looking for, it names the boards and the employers that fit, tries each one, and keeps those it can read by itself. A minute or two."),
        !(d.looking || {}).running && (d.looking || {}).error ? h("div", { class: "small bad" }, d.looking.error) : null),
      (d.looking || {}).running ? spin("looking") : S.writer ? button(d.suggested ? "Look again" : "Find them", async () => { await api("sources/suggest", "POST"); await render(); pollSoon(); }, d.suggested ? "" : "primary") : null),
    h("h2", {}, "Sites of your own"), h("p", { class: "ink2 small" }, "Any site you already search on: a niche board, a recruiter, an employer's careers page. Paste the address of your search there with its filters in it, or the address of an employer's jobs page."),
    h("div", { class: "card" }, h("div", { class: "flex" }, name, url, button("Add", async () => { await api("sites", "POST", { name: name.value, url: url.value }); delete typed["site name"]; delete typed["site address"]; toast("Saved"); await render(); }, "primary")), d.sites.length ? null : none),
    tally, h("div", { class: "card flush" }, sites)];
}
