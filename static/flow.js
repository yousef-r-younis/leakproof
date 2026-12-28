// The guided walkthrough: every step of the project in order, shown in the side menu.
// Each step says what happens, what to press, and which cryptography is behind it.
const ALL = (st) => S.testers.length > 0 && S.testers.every((t) => st.includes(curScene()?.testers[t.id]));
const COUNT = (st) => S.testers.filter((t) => st.includes(curScene()?.testers[t.id])).length;
const SENT = ['receipt sent', 'delivered', 'opened', 'delivery FAILED'], GOT = SENT.slice(1), OPENED = SENT.slice(2);
const nameOf = (id) => id[0].toUpperCase() + id.slice(1);

const FLOW = [
  { id: 'before', tab: 'before', group: 'The problem', name: 'Before LeakProof' },
  { id: 'package', tab: 'studio', group: 'Live demo', name: 'Studio packages the scene', done: () => S.ready,
    text: 'The studio encrypts both versions of all 32 spots and signs the whole package. Everyone will download this same package.',
    todo: () => (S.ready ? 'Done. Blue spots are picked by the studio, pink spots by the testers.' : 'Press Initialize demo.'), crypto: 'package' },
  { id: 'receipts', tab: 'tester', name: 'Testers pick and sign', need: 'package', done: () => ALL(SENT), count: () => `${COUNT(SENT)}/${S.testers.length}`,
    text: 'Each tester secretly picks a version for the 16 pink spots, then signs a receipt that locks the picks.',
    todo: () => 'The studio sees only the random-looking numbers, never the picks.', crypto: 'pick', all: 'Do it for all testers' },
  { id: 'deliver', tab: 'studio', name: 'Studio checks and delivers', need: 'receipts', done: () => ALL(GOT), count: () => `${COUNT(GOT)}/${S.testers.length}`,
    text: 'The studio verifies each signed receipt first, and only then sends the keys. With Dani it cheats: it breaks one key.',
    todo: () => 'Each delivery can be opened by one tester only.', crypto: 'deliver', all: 'Deliver to all, sabotage Dani' },
  { id: 'open', tab: 'tester', name: 'Testers open their copy', need: 'deliver', done: () => ALL(OPENED), count: () => `${COUNT(OPENED)}/${S.testers.length}`,
    text: 'Each tester unlocks the delivery with a private key and sees a personal copy of the scene.',
    todo: () => (ALL(OPENED) ? 'Change the tester to compare two copies. The small details differ.' : 'Open the deliveries.'), crypto: 'open', all: 'Open all deliveries' },
  { id: 'leak', tab: 'tester', name: 'Bilal leaks a photo', need: 'open', done: () => !!honestLeak(),
    text: 'Bilal takes a photo of his copy and posts it online.', todo: () => (honestLeak() ? 'Done. Go to the next step.' : 'Press Leak a photo of my copy.') },
  { id: 'match', tab: 'investigate', name: 'Studio finds a suspect', need: 'leak', done: () => ui.marks.has('match'),
    text: 'The studio reads the photo and compares its own 16 spots with every tester. Any two testers differ in at least 6 spots.',
    todo: () => 'Press Read the versions visible in the photo, then take the match to the judge.', crypto: 'match' },
  { id: 'confirm', tab: 'judge', name: 'Judge: real leak', need: 'match', done: () => ui.marks.has('confirm'),
    text: 'A match is not proof, because the studio knows its own spots. The judge also checks the secret picks.',
    todo: () => 'Press Tester opens the receipt.', crypto: 'judge' },
  { id: 'frame', tab: 'investigate', name: 'Studio frames Carla', need: 'open', done: () => ui.marks.has('frame'),
    text: 'Now the studio is dishonest. It builds a fake photo with Carla\'s 16 studio spots, and it has to guess her 16 secret picks.',
    todo: () => (fakeLeak() ? 'Read the fake photo, then take Carla to the judge.' : 'Press Fabricate a leak.'), crypto: 'frame' },
  { id: 'reject', tab: 'judge', name: 'Judge: fake leak', need: 'frame', done: () => ui.marks.has('reject'),
    text: 'The studio\'s spots match Carla, but the guessed picks do not match her signed receipt.',
    todo: () => 'Press Tester opens the receipt.', crypto: 'judge' },
  { id: 'cheat', tab: 'judge', name: 'Dani proves the sabotage', need: 'open', done: () => ui.marks.has('cheat'),
    text: 'The studio broke one of Dani\'s keys to learn his pick. It had already signed that broken key.',
    todo: () => (curScene()?.testers.dani === 'opened' ? 'This time Dani did not pick the broken version, so he got a good copy. This happens about half the time.' : 'Press Check evidence.'), crypto: 'cheat' },
  { id: 'after', tab: 'after', group: 'The result', name: 'After LeakProof' },
  ...Story.pages().map((n, i) => ({ id: `crypto-${i}`, tab: 'crypto', page: i, group: i ? '' : 'The cryptography', name: n })),
];
const stepOf = (id) => FLOW.find((s) => s.id === id);
const DEMO = FLOW.filter((s) => !['before', 'after', 'crypto'].includes(s.tab));
const cur = () => stepOf(ui.step);
const honestLeak = () => S.leaks.find((l) => l.id === ui.honest) || S.leaks[0];
const fakeLeak = () => S.leaks.find((l) => l.id === ui.fake);

function goStep(id) {
  const s = stepOf(id); if (!s) return;
  if (ui.step !== id) ui.panel = null;
  ui.step = id; tab = s.tab;
  const first = (st) => S.testers.find((t) => st.includes(curScene()?.testers[t.id]))?.id;
  if (id === 'receipts') ui.tester = first(['invited']) || ui.tester;
  if (id === 'open') ui.tester = first(['delivered']) || ui.tester;
  if (id === 'leak') ui.tester = 'bilal';
  if (id === 'cheat') ui.tester = 'dani';
  if ((id === 'match' || id === 'confirm') && honestLeak()) { if (ui.leak !== honestLeak().id) { ui.leak = honestLeak().id; ui.accused = null; } }
  if (id === 'frame' || id === 'reject') { if (fakeLeak() && ui.leak !== fakeLeak().id) { ui.leak = fakeLeak().id; ui.accused = null; } }
  if (s.page !== undefined) Story.goto(s.page);
  render(); window.scrollTo(0, 0);
}
const neighbour = (d) => FLOW[FLOW.indexOf(cur()) + d];
// after an action moved to another tab, continue from the next step on that tab
function syncStep() {
  if (tab === 'crypto') { ui.step = `crypto-${Story.page()}`; return; }
  if (cur().tab !== tab) { const i = FLOW.indexOf(cur()); ui.step = (FLOW.slice(i).find((s) => s.tab === tab) || FLOW.find((s) => s.tab === tab)).id; ui.panel = null; }
}

function renderSide() {
  const inCrypto = tab === 'crypto'; let html = '';
  for (const s of FLOW) {
    if (s.group) html += `<h2>${s.group}</h2>`;
    if (inCrypto && DEMO.includes(s)) { if (s === DEMO[0]) html += `<button data-step="package" class="fold">${DEMO.length} steps</button>`; continue; }
    if (!inCrypto && s.tab === 'crypto') { if (s.page === 0) html += `<button data-step="crypto-0" class="fold">${Story.pages().length} pages</button>`; continue; }
    const n = DEMO.indexOf(s) + 1, done = S.ready && s.done?.();
    html += `<button data-step="${s.id}" class="${s.id === ui.step ? 'active' : ''} ${done ? 'done' : ''}" ${s.id === ui.step ? 'aria-current="step"' : ''}>${n ? `<i>${done ? '✓' : n}</i>` : ''}<span>${esc(s.name)}</span>${S.ready && s.count && !done ? `<small>${s.count()}</small>` : ''}</button>`;
  }
  $('#tabs').innerHTML = html + (S.ready ? '<button data-flow="reset" class="reset">Start the demo over</button>' : '');
}

async function renderGuide() {
  const g = $('#guide'), s = cur();
  if (!DEMO.includes(s)) { g.innerHTML = ''; g.hidden = true; return; }
  g.hidden = false;
  const missing = s.need && !(S.ready && stepOf(s.need).done()) ? stepOf(s.need) : null, nx = neighbour(1);
  g.innerHTML = `<h1>${esc(s.name)}</h1><p class="g-n">Step ${DEMO.indexOf(s) + 1} of ${DEMO.length}</p><p class="st-text">${esc(s.text)}</p>
    <p class="g-do">${missing ? `First finish: <button class="link" data-step="${missing.id}">${esc(missing.name)}</button>` : esc(s.todo())}</p>
    <div class="row">${s.all && !missing && !s.done() ? `<button class="primary" data-flow="all">${s.all}</button>` : ''}
      ${s.crypto ? `<button class="codebtn" data-flow="explain" aria-expanded="${ui.panel === 'explain'}">${ui.panel === 'explain' ? 'Hide' : 'Show'} the crypto</button><button class="codebtn" data-flow="code" aria-expanded="${ui.panel === 'code'}">${ui.panel === 'code' ? 'Hide' : 'Show'} the code</button>` : ''}
      <span class="spacer"></span><button data-flow="back">Back</button><button class="${s.done() ? 'primary' : ''}" data-flow="next">Next step</button></div><div id="panel"></div>`;
  if (ui.panel && s.crypto) { const id = s.id, html = await Story.panel(s.crypto, ui.panel); if (ui.step === id && ui.panel) $('#panel').innerHTML = html; }
}

async function runAll() {
  const id = ui.step, sc = curScene();
  for (const t of S.testers) {
    const st = sc.testers[t.id];
    if (id === 'receipts' && st === 'invited') { ui.tester = t.id; ui.request = { ...(await api('/api/tester/request', { tester: t.id, scene: sc.id })), t: t.id }; }
    if (id === 'deliver' && st === 'receipt sent') await api('/api/studio/deliver', { scene: sc.id, tester: t.id, sabotage: t.id === 'dani' });
    if (id === 'open' && st === 'delivered') { try { await api('/api/tester/open', { tester: t.id, scene: sc.id }); } catch (e) { if (t.id !== 'dani') throw e; } }
  }
  if (id === 'open') ui.tester = 'bilal';
}
async function flowAct(a, el) {
  if (a === 'next' || a === 'back') { const n = neighbour(a === 'next' ? 1 : -1); if (n) goStep(n.id); }
  else if (a === 'explain' || a === 'code') { ui.panel = ui.panel === a ? null : a; await renderGuide(); $(`[data-flow=${a}]`)?.focus(); }
  else if (a === 'all') busy(el, async () => { try { await runAll(); } finally { await refresh(); } });
  else if (a === 'reset' && confirm('Start the demo over? This creates new keys and a new scene, and removes the current ones.')) busy(el, async () => {
    await api('/api/setup', {}); Object.assign(ui, { leak: null, inv: null, judge: null, request: null, honest: null, fake: null, accused: null, panel: null, tester: null }); ui.marks.clear(); Story.restart();
    S = await api('/api/state'); ui.scene = S.scenes[0].id; ui.tester = S.testers[0].id; goStep('before'); toast('New demo ready');
  });
}
