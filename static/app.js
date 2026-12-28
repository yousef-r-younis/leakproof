// LeakProof UI. All cryptography runs in Python; this page only calls the local API.
const $ = (s, r = document) => r.querySelector(s);
const app = $('#app');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let S = null, tab = 'before';
const ui = { scene: null, tester: null, leak: null, inv: null, judge: null, request: null, step: 'before', panel: null, honest: null, fake: null, accused: null, marks: new Set() };

async function api(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function toast(m, err) { const t = $('#toast'); t.textContent = m; t.className = 'show' + (err ? ' err' : ''); clearTimeout(toast.t); toast.t = setTimeout(() => (t.className = ''), err ? 6000 : 2500); }
async function busy(btn, fn) {
  const l = btn?.textContent; if (btn) { btn.disabled = true; btn.textContent = 'Working…'; }
  try { return await fn(); } catch (e) { toast(e.message, true); console.error(e); } finally { if (btn?.isConnected) { btn.disabled = false; btn.textContent = l; } }
}
const steps = (list) => `<ul class="steps">${list.map(([c, t]) => `<li class="${c}">${esc(t)}</li>`).join('')}</ul>`;
const sel = (id, items, cur, label = (x) => x) => `<select id="${id}">${items.map((x) => `<option value="${esc(x.v)}" ${x.v === cur ? 'selected' : ''}>${esc(label(x))}</option>`).join('')}</select>`;
const curScene = () => S.scenes.find((s) => s.id === ui.scene) || S.scenes[S.scenes.length - 1];

async function refresh() {
  S = await api('/api/state');
  if (S.scenes.length && !S.scenes.some((s) => s.id === ui.scene)) ui.scene = S.scenes[S.scenes.length - 1].id;
  if (S.testers.length && !S.testers.some((t) => t.id === ui.tester)) ui.tester = S.testers[0].id;
  if (S.leaks.length && !S.leaks.some((l) => l.id === ui.leak)) ui.leak = S.leaks[S.leaks.length - 1].id;
  render();
}
function render() {
  syncStep(); renderSide(); renderGuide().catch((e) => toast(e.message, true));
  if (tab === 'before' || tab === 'after' || tab === 'crypto') return Story.render(app, tab).catch((e) => toast(e.message, true));
  if (!S.ready) return renderSetup();
  ({ studio: renderStudio, tester: renderTester, investigate: renderInvestigate, judge: renderJudge })[tab]();
}
const sceneSelect = () => sel('sceneSel', S.scenes.map((s) => ({ v: s.id, t: s.title })), ui.scene, (x) => `${x.t} (${x.v.slice(0, 6)})`);

function renderSetup() {
  app.innerHTML = `<h1 class="glitch">LeakProof</h1>
  <p class="hero-sub">TRACE THE LEAK. PROTECT THE INNOCENT. NOBODY CAN FRAME A TESTER.</p>
  <div class="card"><h2>Boot sequence</h2>
  <p class="small muted">Generates the studio's keys (RSA-3072 signing, RSA-2048 oblivious-transfer key with a prime exponent above N), four testers with their own RSA-3072 key pairs, and one AES-256-GCM encrypted game scene. About 10 seconds.</p>
  <div class="boot" id="boot"><span class="c">leakproof@studio:~$</span> ./init --demo
awaiting command_</div>
  <button class="primary" data-act="setup">Initialize demo</button></div>`;
}
const BOOT = ['[ok] entropy pool seeded from OS CSPRNG', '[..] generating studio RSA-3072 signing key', '[..] generating RSA-2048 OT modulus N = p·q',
  '[..] choosing prime exponent e > N (anti-backdoor)', '[ok] OT key validated: e prime, no small factors', '[..] registering testers: alice bilal carla dani',
  '[..] 2 × RSA-3072 key pairs per tester + secret seed', '[..] encrypting 32 spots × 2 versions with AES-256-GCM', '[..] padding every version to 700 bytes',
  '[..] hashing package with SHA-256', '[ok] signing package hash with RSA-PSS', '[ok] scene "Chapter 7: The Lighthouse" sealed'];
function bootAnim() {
  const el = $('#boot'); if (!el) return () => {};
  el.innerHTML = '<span class="c">leakproof@studio:~$</span> ./init --demo\n';
  let i = 0;
  const t = setInterval(() => { if (i < BOOT.length) el.innerHTML += (BOOT[i].startsWith('[ok]') ? '<span class="c">' : '') + esc(BOOT[i++]) + (BOOT[i - 1].startsWith('[ok]') ? '</span>' : '') + '\n'; }, 650);
  return () => clearInterval(t);
}

// ---------------------------------------------------------------- Studio
function spotMap(sc) {
  return `<div class="spotmap">${sc.kinds.map((k, i) => `<div class="${k}"><b>#${i + 1}</b><br>${k === 'hidden' ? 'hidden' : 'assigned'}</div>`).join('')}</div>
  <div class="legend small"><span>assigned: studio picks each tester's version</span><span>hidden: tester picks, studio cannot see</span></div>`;
}
function renderStudio() {
  const sc = curScene();
  app.innerHTML = `<h1>Studio</h1>
  <p class="muted">Signing key ${S.studio.sign_fp} · OT key ${S.studio.ot_bits}-bit N with a ${S.studio.ot_e_bits}-bit prime exponent e &gt; N</p>
  ${ui.step === 'deliver' ? '' : `<div class="card"><h2>Package another scene</h2><div class="row"><input type="text" id="title" value="Chapter 8: The Storm" style="max-width:340px">
    <label class="row small" style="margin:0;font-weight:400"><input type="checkbox" id="cheatIdent"> dishonest: make one hidden spot's A and B identical</label>
    <button class="primary" data-act="scene">Encrypt and sign package</button></div></div>`}
  ${sc ? `<div class="card"><div class="row"><h2 style="margin:0">Scene</h2>${sceneSelect()}</div>
    <p class="mono-small">Package SHA-256 ${sc.hash}<br>32 spots, each version under its own AES-256-GCM key; package hash signed with RSA-PSS</p>
    ${ui.step === 'deliver' ? '<h3>Testers</h3><table><tr><th>Tester</th><th>Status</th><th>Receipt (first v values, all the studio sees)</th><th></th></tr>' + S.testers.map((t) => `<tr><td>${esc(t.name)}</td><td>${esc(sc.testers[t.id])}</td><td class="mono-small">${(sc.receipts[t.id] || []).map(esc).join('<br>')}</td>
      <td>${sc.testers[t.id] === 'receipt sent' ? `<button class="primary" data-act="deliver" data-t="${t.id}">Check receipt and deliver</button> <button data-act="deliver" data-t="${t.id}" data-sabotage="1">Deliver with sabotage</button>` : ''}</td></tr>`).join('') + '</table>' : spotMap(sc)}</div>` : ''}`;
}

// ---------------------------------------------------------------- Tester
function renderTester() {
  const sc = curScene(); const t = S.testers.find((x) => x.id === ui.tester);
  const st = sc?.testers[ui.tester];
  app.innerHTML = `<h1>Tester app</h1><p class="muted">Runs on the tester's own machine. The secret seed, picks and k values never leave it.</p>
  <div class="card"><div class="row"><label style="margin:0">Tester</label>${sel('testerSel', S.testers.map((x) => ({ v: x.id, t: x.name })), ui.tester, (x) => x.t)}
    <label style="margin:0">Scene</label>${sceneSelect()}<span class="pill sealed">${esc(st)}</span></div>
    <p class="mono-small">Signing key ${t.sign_fp} · encryption key ${t.enc_fp}</p>
    <div class="row">
      ${st === 'invited' ? `<button class="primary" data-act="request">Choose hidden versions and send signed receipt</button>` : ''}
      ${st === 'delivered' ? `<button class="primary" data-act="open">Open delivery</button>` : ''}
      ${st === 'opened' ? `<button data-act="leak">Leak a photo of my copy</button>` : ''}
      ${st === 'receipt sent' ? `<span class="small muted">Waiting for the studio to deliver.</span>` : ''}
    </div>
    ${ui.request && ui.request.t === ui.tester ? `<h3>Receipt sent</h3><p class="small">The studio receives only these random-looking numbers (one per hidden spot):</p><div class="hexrain">${ui.request.vs.map(esc).join(' ')}</div><p class="small muted">16 values · each looks random whatever the pick</p>
      <details><summary class="small">My secret picks (stay on this device)</summary><p class="mono-small">${ui.request.picks_local_only.join(' ')}</p></details>` : ''}
    ${st === 'delivery FAILED' ? `<div class="verify-bad"><b>Delivery invalid.</b> One of the studio's replies does not open. The signed reply was saved as evidence; the app will not ask again with this receipt. Take it to the judge.</div>` : ''}
  </div>
  <div class="card scene-view" id="copy">${st === 'opened' ? '<p class="muted">Loading copy…</p>' : '<p class="muted">No copy opened yet.</p>'}</div>`;
  if (st === 'opened') api(`/api/tester/copy?tester=${ui.tester}&scene=${sc.id}`).then((r) => { $('#copy').innerHTML = `<h2>My copy</h2>${r.svg}`; });
}

// ---------------------------------------------------------------- Investigate
function clueGrid(sc, clues) {
  return `<div class="spotmap">${sc.kinds.map((k, i) => { const c = clues[i]; return `<div class="clue ${k}"><b>#${i + 1}</b>
    <select data-clue="${i}"><option value="" ${c === undefined ? 'selected' : ''}>?</option><option value="0" ${c === 0 ? 'selected' : ''}>A</option><option value="1" ${c === 1 ? 'selected' : ''}>B</option></select>
    <span class="small muted" title="${esc(sc.labels[i][c ?? 0])}">${c === undefined ? 'not visible' : esc(sc.labels[i][c].split(': ')[1])}</span></div>`; }).join('')}</div>`;
}
function readClues() { const c = {}; document.querySelectorAll('[data-clue]').forEach((s) => { if (s.value !== '') c[s.dataset.clue] = Number(s.value); }); return c; }
const frameCard = () => `<div class="card"><h2>A dishonest studio tries to frame someone</h2><p class="small">The studio builds a fake leak using the tester's assigned versions (it knows those) and guesses the 16 hidden ones.</p>
    <div class="row">${sel('frameSel', S.testers.map((x) => ({ v: x.id, t: x.name })), 'carla', (x) => x.t)}<button class="danger" data-act="frame">Fabricate a leak</button></div></div>`;
function renderInvestigate() {
  if (ui.step === 'frame' && !fakeLeak() && S.leaks.length + COUNT(OPENED) > 0) { app.innerHTML = frameCard(); return; }
  if (!S.leaks.length) { app.innerHTML = `<h1>Investigate</h1><div class="card"><p>No leaks yet. Go to the step <b>Bilal leaks a photo</b> first.</p></div>`; return; }
  const leak = S.leaks.find((l) => l.id === ui.leak); const sc = S.scenes.find((s) => s.id === leak.scene);
  const inv = ui.inv && ui.inv.leak === leak.id ? ui.inv : null;
  const clues = inv ? Object.fromEntries(Object.entries(inv.clues).map(([k, v]) => [Number(k), v])) : {};
  app.innerHTML = `<h1>Investigate</h1>
  ${inv ? `<div class="card"><h2>Which copy matches?</h2><p class="small">${inv.visible_assigned} of 16 assigned spots are visible. ${inv.unique_guaranteed ? 'With at most 5 hidden from view, only one copy can match (patterns differ in at least 6 spots).' : 'Too many assigned spots are hidden to guarantee a single match.'}</p>
    <table><tr><th>Tester</th><th>Assigned spots that differ</th></tr>${inv.rows.map((r) => `<tr class="${r.mismatches === 0 ? 'winner' : ''}"><td>${esc(S.testers.find((t) => t.id === r.tester_id)?.name || r.tester_id)}</td><td>${r.mismatches} of ${r.visible_assigned}</td></tr>`).join('')}</table>
    ${inv.matches.length ? `<div class="row" style="margin-top:12px"><button class="primary" data-act="tojudge" data-t="${inv.matches[0]}">Take ${esc(inv.matches[0])} to the judge</button></div>` : '<p>No copy matches.</p>'}</div>` : ''}
  <div class="card"><div class="row"><label style="margin:0">Leak</label>${sel('leakSel', S.leaks.map((l) => ({ v: l.id, t: l.label })), ui.leak, (x) => x.t)}
    <button class="primary" data-act="autoread">Read the versions visible in the photo</button></div>
    <div class="scene-view" id="leakView" style="margin-top:12px"></div></div>
  ${inv ? `<div class="card"><h2>Clues from the photo</h2><p class="small muted">Edit any clue you read differently, then search again.</p>${clueGrid(sc, clues)}
    <button data-act="research">Search again with these clues</button></div>` : ''}
  ${ui.step === 'frame' ? frameCard() : ''}`;
  api(`/api/leak?id=${leak.id}`).then((r) => { $('#leakView').innerHTML = r.svg; });
}

// ---------------------------------------------------------------- Judge
function renderJudge() {
  const leak = S.leaks.find((l) => l.id === ui.leak);
  const inv = ui.inv && leak && ui.inv.leak === leak.id ? ui.inv : null;
  const j = ui.judge && leak && ui.judge.leak === leak.id ? ui.judge : null;
  const sc = curScene();
  app.innerHTML = `<h1>Judge</h1><p class="muted">An independent judge checks the studio's accusation using only signed material.</p>
  ${ui.step === 'cheat' ? '' : leak ? `<div class="card"><div class="row"><label style="margin:0">Leak</label>${sel('leakSel', S.leaks.map((l) => ({ v: l.id, t: l.label })), ui.leak, (x) => x.t)}</div>
    ${inv ? `<div class="row" style="margin-top:10px"><label style="margin:0">Accused</label>${sel('accSel', S.testers.map((x) => ({ v: x.id, t: x.name })), ui.accused || inv.matches[0], (x) => x.t)}
      <button class="primary" data-act="judge">Tester opens the receipt</button><button data-act="judge" data-refuse="1">Tester refuses</button></div>` : '<p class="note">First read the photo in the step before this one.</p>'}
    ${j ? `<div class="verdict ${j.verdict}">${esc({ confirmed: 'CONFIRMED: the leak came from this copy', 'confirmed-by-refusal': 'CONFIRMED BY REFUSAL', rejected: 'REJECTED: not this tester\'s copy', inconclusive: 'INCONCLUSIVE' }[j.verdict])}</div>
      <p>${esc(j.summary)}</p>${steps(j.steps)}${j.truth ? `<p class="note">Demo only, ground truth: this leak was made by <b>${esc(j.truth)}</b>.</p>` : ''}` : ''}</div>` : '<div class="card"><p>No leaks yet.</p></div>'}
  ${ui.step !== 'cheat' ? '' : `<div class="card"><h2>Check a failed delivery</h2><p class="small">A tester whose delivery failed shows the studio-signed reply and opens their pick. If the reply does not open, the studio's own signature proves it cheated.</p>
    <div class="row">${sel('evTester', S.testers.map((x) => ({ v: x.id, t: x.name })), ui.tester, (x) => x.t)} ${sceneSelect()}<button data-act="evidence">Check evidence</button></div><div id="evOut"></div></div>`}`;
}

// ---------------------------------------------------------------- events
document.addEventListener('change', (e) => {
  if (e.target.id === 'sceneSel') { ui.scene = e.target.value; render(); }
  if (e.target.id === 'testerSel') { ui.tester = e.target.value; render(); }
  if (e.target.id === 'leakSel') { ui.leak = e.target.value; render(); }
  if (e.target.id === 'accSel') { ui.accused = e.target.value; }
});
document.addEventListener('click', (e) => {
  const sp = e.target.closest('[data-step]'); if (sp) { goStep(sp.dataset.step); return; }
  const fl = e.target.closest('[data-flow]'); if (fl) { flowAct(fl.dataset.flow, fl); return; }
  const st = e.target.closest('[data-story]'); if (st) { const to = Story.act(tab, st.dataset.story); if (typeof to === 'string') goStep(to); else render(); return; }
  const gs = e.target.closest('[data-guess]'); if (gs) { const k = gs.dataset.guess; Story.pick(Number(k)); render(); $(`[data-guess="${k}"]`)?.focus(); return; }
  const el = e.target.closest('[data-act]'); if (!el) return;
  const a = el.dataset.act; const sc = curScene();
  const go = (fn) => busy(el, async () => { await fn(); await refresh(); });
  if (a === 'setup') go(async () => { const stop = bootAnim(); try { await api('/api/setup', {}); } finally { stop(); } toast('System online'); });
  else if (a === 'scene') go(async () => { const r = await api('/api/scene', { title: $('#title').value, cheat_identical: $('#cheatIdent').checked }); ui.scene = r.scene; toast('Scene packaged and signed'); });
  else if (a === 'deliver') go(async () => { await api('/api/studio/deliver', { scene: sc.id, tester: el.dataset.t, sabotage: !!el.dataset.sabotage }); toast('Delivered'); });
  else if (a === 'request') go(async () => { const r = await api('/api/tester/request', { tester: ui.tester, scene: sc.id }); ui.request = { ...r, t: ui.tester }; toast('Receipt signed and sent'); });
  else if (a === 'open') go(async () => { try { await api('/api/tester/open', { tester: ui.tester, scene: sc.id }); toast('Copy opened'); } catch (err) { toast(err.message, true); } });
  else if (a === 'leak') go(async () => { const r = await api('/api/tester/leak', { tester: ui.tester, scene: sc.id }); ui.leak = ui.honest = r.id; ui.inv = null; tab = 'investigate'; toast('Photo leaked online'); });
  else if (a === 'frame') go(async () => { const r = await api('/api/studio/frame', { scene: sc.id, accused: $('#frameSel').value }); ui.leak = ui.fake = r.id; ui.inv = null; ui.accused = null; toast('Fake leak created'); });
  else if (a === 'autoread') go(async () => { const r = await api('/api/investigate', { leak: ui.leak }); ui.inv = { ...r, leak: ui.leak }; if (['match', 'frame'].includes(ui.step)) ui.marks.add(ui.step); });
  else if (a === 'research') go(async () => { const r = await api('/api/investigate', { leak: ui.leak, clues: readClues() }); ui.inv = { ...r, leak: ui.leak }; });
  else if (a === 'tojudge') { ui.accused = el.dataset.t; tab = 'judge'; render(); }
  else if (a === 'judge') go(async () => { const acc = $('#accSel').value; ui.accused = acc; const r = await api('/api/judge', { leak: ui.leak, accused: acc, clues: ui.inv.clues, refuse: !!el.dataset.refuse }); ui.judge = { ...r, leak: ui.leak }; if (['confirm', 'reject'].includes(ui.step)) ui.marks.add(ui.step); });
  else if (a === 'evidence') busy(el, async () => { const r = await api('/api/evidence', { tester: $('#evTester').value, scene: $('#sceneSel').value }); ui.marks.add('cheat'); renderSide(); renderGuide(); $('#evOut').innerHTML = steps([[r.studio_cheated ? 'bad' : 'info', r.studio_cheated ? `STUDIO CHEATED: ${r.reason}` : r.reason]]); });
});
// the video is not in the public repository: show the quote as text when it is missing
document.addEventListener('error', (e) => { if (e.target.classList?.contains('closing')) e.target.outerHTML = '<p class="ar" dir="rtl" lang="ar">في عالم الاستخبارات: أفضل وسيلة لكشف مصدر التسريب هي زرع معلومة مختلفة في كل دائرة، ومراقبة ما يعود منها.</p>'; }, true);
// arrow keys move through the steps; C shows the code
document.addEventListener('keydown', (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey || /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return;
  const b = { ArrowRight: 'next', ArrowLeft: 'back', c: 'code' }[e.key]; if (b) ($(`[data-story=${b}]:not(:disabled)`) || (cur().tab === tab && !$('.story') && $(`[data-flow=${b}]`)))?.click();
});
refresh().catch((e) => { app.innerHTML = `<div class="card"><h2>Cannot reach the app</h2><p>${esc(e.message)}</p></div>`; });
