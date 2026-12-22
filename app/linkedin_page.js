(async (cfg) => {
  // Runs on a LinkedIn job search page in HIS Chrome (he is signed in there). Reads the list, opens the postings whose
  // title could be for him (one click each, a pause between), keeps them in this site's localStorage until `save`.
  // Read only: never applies, saves, messages or reacts.
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const fold = (s) => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  // kept in a small database of this site in his browser (LinkedIn throws away anything put in localStorage)
  const db = await new Promise((ok, no) => { const r = indexedDB.open('jv', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  const save = (k, v) => new Promise((ok, no) => { const t = db.transaction('kv', 'readwrite'); t.objectStore('kv').put(v, k); t.oncomplete = ok; t.onerror = () => no(t.error); });
  const load = (k) => new Promise((ok, no) => { const r = db.transaction('kv').objectStore('kv').get(k); r.onsuccess = () => ok(r.result || []); r.onerror = () => no(r.error); });
  if (/\/(checkpoint|authwall|login|uas)\b/.test(location.pathname) || document.querySelector('#captcha-internal, iframe[src*="captcha"]')) return 'STOP: LinkedIn asks who is there. Tell him; do nothing more on LinkedIn.';
  if (!/\/jobs\//.test(location.pathname)) return 'NOT A JOB SEARCH PAGE: go to the search address first.';
  const leaves = () => [...document.querySelectorAll('main *')].filter((e) => e.children.length === 0 && /^(Posted |Publi)/.test(e.textContent.trim()));
  const cardOf = (e) => { let n = e; for (let i = 0; i < 12 && n.parentElement; i++) { n = n.parentElement; if (n.getAttribute('role') === 'button' || n.tagName === 'LI') return n; } return null; };
  const cards = () => [...new Set(leaves().map(cardOf).filter(Boolean))];
  const read = (c) => {
    const u = [...new Set((c.innerText || '').split('\n').map((s) => s.trim()).filter(Boolean))];
    const title = (u[0] || '').replace(/^Selected, /, '').replace(/\s*\((Verified job|Offre v[ée]rifi[ée]e)\)\s*$/i, '').trim();
    const rest = u.slice(1).filter((x) => fold(x).replace(/\s+/g, ' ') !== fold(title) && !/^Selected, /.test(x));
    return { title, company: rest[0] || '', location: rest[1] || '', age: (u.find((x) => /^(Posted |Publi)/.test(x)) || '').replace(/^Posted /, ''), easy: u.some((x) => /easy apply|candidature simplifi/i.test(x)) };
  };
  const seen = new Set(await load('seen')), kept = await load('jobs');
  const out = { listed: 0, known: 0, passed: 0, opened: [], left: 0 };
  const isFirm = (w, company) => { const n = fold(w).trim(); return !!n && new RegExp('(^|[^a-z0-9])' + n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![a-z0-9])').test(fold(company)); };
  const has = (t, w) => { const f = fold(w), b = f.trim(); return new RegExp('(^|[^a-z])' + b.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ((f.endsWith(' ') || b.length <= 3) ? '(?![a-z])' : '')).test(t); };
  const done = new Set();
  for (let pass = 0; pass < 10; pass++) {               // the list only holds the cards near what is on screen: read, scroll on, read again
  let fresh = 0;
  for (const c of cards()) {
    if (!c.isConnected) continue;
    const j = read(c); if (!j.title) continue;
    const key = fold(j.title + '|' + j.company);
    if (done.has(key)) continue;
    done.add(key); fresh++;
    out.listed++;
    if (seen.has(key)) { out.known++; continue; }
    const t = fold(j.title).replace(/\bpayroll (partner|provider|company|firm)/g, ' ');
    if ((cfg.notco || []).some((w) => isFirm(w, j.company)) || cfg.not.some((w) => has(t, w.trim())) || !cfg.any.some((w) => has(t, w))) { seen.add(key); out.passed++; continue; }
    if (out.opened.length >= cfg.max || kept.length >= cfg.run) { out.left++; continue; }
    c.scrollIntoView({ block: 'center' }); c.click();
    let text = '', id = '';
    for (let i = 0; i < 16; i++) {                       // the posting opens beside the list
      await sleep(500);
      id = new URLSearchParams(location.search).get('currentJobId') || '';
      const h = [...document.querySelectorAll('main h2')].find((e) => /^(About the job|À propos de l’offre|A propos de l'offre)/i.test(e.textContent.trim()));
      let p = h; for (let k = 0; k < 6 && p && p.parentElement && (p.innerText || '').length < 600; k++) p = p.parentElement;
      const now = p ? p.innerText : '';
      if (id && now.length > 400 && fold(document.title).includes(fold(j.title).slice(0, 18)) && now === text) break;
      text = now;
    }
    if (!id || text.length < 400) { out.left++; continue; }
    const b = [...document.querySelectorAll('main button, main a')].map((e) => (e.innerText || '').trim()).find((x) => /^(easy apply|apply|postuler|candidature simplifi)/i.test(x)) || '';
    kept.push({ ...j, id, easy: j.easy || /easy|simplifi/i.test(b), text: text.replace(/https?:\/\/\S+/g, ' ').replace(/\n\s*\n+/g, '\n').slice(0, 9000) });
    seen.add(key); out.opened.push(j.title + ' @ ' + j.company);
    await save('jobs', kept);
    await sleep(2500 + Math.random() * 3000);
  }
  const all = cards(); if (!all.length) break;
  all[all.length - 1].scrollIntoView({ block: 'start' }); await sleep(1100 + Math.random() * 700);
  if (!fresh && pass > 0) break;
  }
  await save('seen', [...seen].slice(-3000));
  return `listed ${out.listed}; seen before ${out.known}; not for him ${out.passed}; opened ${out.opened.length} [${out.opened.join('; ')}]; left for next time ${out.left}; kept so far this run ${kept.length}` + (kept.length >= cfg.run ? '. CEILING REACHED: save now, no more searches this run.' : '');
})(CFG)
