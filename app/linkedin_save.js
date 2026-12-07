(async () => {
  // Hands what this run kept to the job search: one file into his Downloads folder, then the kept list is emptied.
  const db = await new Promise((ok, no) => { const r = indexedDB.open('jv', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  const jobs = await new Promise((ok, no) => { const r = db.transaction('kv').objectStore('kv').get('jobs'); r.onsuccess = () => ok(r.result || []); r.onerror = () => no(r.error); });
  if (!jobs.length) return 'nothing kept: no file written';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(jobs)], { type: 'application/json' }));
  a.download = 'jobs-linkedin.json'; document.body.appendChild(a); a.click(); a.remove();
  await new Promise((ok, no) => { const t = db.transaction('kv', 'readwrite'); t.objectStore('kv').put([], 'jobs'); t.oncomplete = ok; t.onerror = () => no(t.error); });
  return `saved ${jobs.length} postings to his Downloads folder; now run: jobs.py linkedin take`;
})()
