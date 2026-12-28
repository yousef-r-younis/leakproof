// "Before" and "After" simulations, and the "Crypto" pages, for the presentation.
// 16 spots instead of 32, and no cryptography here. The real protocol runs in the other tabs.
const Story = (() => {
  const N = 16, HALF = 8; // spots 0-7: assigned by the studio, 8-15: hidden (picked by the tester in "after")
  const NAMES = { alice: 'Alice', bilal: 'Bilal', carla: 'Carla' };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const bits = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (x) => x & 1);
  const pos = { before: 0, after: 0, crypto: 0 };
  let art = null, copies = null, guess = null;

  function reset() {
    const a = [0, 1, 1, 0, 1, 0, 0, 1], b = [1, 1, 0, 0, 0, 1, 0, 0], c = [1, 0, 1, 1, 0, 0, 1, 0]; // any two differ in 4 or more
    copies = { alice: [...a, ...bits(HALF)], bilal: [...b, ...bits(HALF)], carla: [...c, ...bits(HALF)] };
    guess = Array(HALF).fill(null);
  }
  const tile = (i, v, { cls = '', attr = '', tag = 'div' } = {}) => {
    const known = v === 0 || v === 1;
    const label = known ? art[i][v] : 'unknown to the studio';
    return `<${tag} class="tile ${i < HALF ? 't-asg' : 't-hid'} ${cls}" title="${esc(label)}" ${attr} style="--i:${i}">${known ? `<svg viewBox="8 22 84 66" role="img" aria-label="${esc(label)}">${art[i][2 + v]}</svg>` : '<b>?</b>'}</${tag}>`;
  };
  const grid = (vals, f = () => ({}), cls = '') => `<div class="tiles ${cls}">${vals.map((v, i) => tile(i, v, f(i))).join('')}</div>`;
  const person = (who, vals, note = '', cls = '') => `<div class="who ${cls}"><h3>${who}</h3>${grid(vals)}${note ? `<p class="small muted">${note}</p>` : ''}</div>`;
  const same = (x, y) => x.filter((v, i) => v === y[i]).length;
  const banner = (cls, t) => `<div class="verdict ${cls}">${t}</div>`;
  const hiddenHits = () => guess.filter((g, i) => g === copies.carla[HALF + i]).length;

  const STORIES = {
    before: [
      { t: 'A game is shown before its release',
        p: 'Studios send unreleased scenes to testers, press and streamers for feedback and teasers. Everyone promises to keep them secret.',
        v: () => `<div class="who photo solo"><h3>Unreleased scene</h3>${grid(copies.alice)}</div>
          <div class="sendto">${[['Alice', 'game tester'], ['Bilal', 'game tester'], ['Carla', 'press preview']].map(([n, r]) => `<div><b>${n}</b><span>${r}</span></div>`).join('')}</div>` },
      { t: 'The studio gives every tester a different copy',
        p: 'Small details change from copy to copy. If a photo leaks, the details show whose copy it is.',
        v: () => `<div class="trio">${Object.keys(NAMES).map((k) => person(`${NAMES[k]}'s copy`, copies[k])).join('')}</div>` },
      { t: 'A photo appears online',
        p: 'The studio compares it with every copy. Only Carla\'s copy matches in all 16 details.',
        v: () => `<div class="duo"><div class="who photo"><h3>Leaked photo</h3>${grid(copies.carla)}</div>
          <table class="match"><tr><th>Copy</th><th>Details that match</th></tr>${Object.keys(NAMES).map((k) => `<tr class="${k === 'carla' ? 'winner' : ''}"><td>${NAMES[k]}</td><td>${same(copies[k], copies.carla)} of ${N}</td></tr>`).join('')}</table></div>` },
      { t: 'Carla is blamed',
        p: 'She says she never leaked anything. She has no way to prove it.',
        v: () => `${banner('confirmed', 'Accused: Carla')}<div class="duo talk"><blockquote>All 16 details match your copy. It was you.<cite>Studio</cite></blockquote><blockquote class="r">It wasn't me!<cite>Carla</cite></blockquote></div>` },
      { t: 'But the studio made every copy',
        p: 'It has a list of all of Carla\'s details, so anyone inside the studio can build the same photo.',
        v: () => `<div class="duo"><div class="who"><h3>Studio's file on Carla</h3>${grid(copies.carla)}</div><div class="who photo"><h3>Fake photo made by the studio</h3>${grid(copies.carla, () => ({ cls: 'fly' }))}</div></div><p class="big">16 of 16 details correct</p>` },
      { t: 'Nobody can tell which story is true',
        p: 'A real leak and a fake one look exactly the same, so the watermark finds a suspect but proves nothing.',
        v: () => `<div class="duo"><div class="who photo"><h3>If Carla leaked it</h3>${grid(copies.carla)}</div><div class="who photo"><h3>If the studio faked it</h3>${grid(copies.carla)}</div></div>${banner('inconclusive', 'No proof either way')}`,
        end: '<button class="primary" data-story="package">Now with LeakProof</button>' },
    ],
    after: [
      { t: 'Now Carla picks half of the details in secret',
        p: 'The studio still picks 8 details to find a suspect. Carla picks the other 8, and the studio cannot see them.',
        v: () => `<div class="duo">${person('What Carla has', copies.carla)}${person('What the studio knows', copies.carla.map((v, i) => (i < HALF ? v : null)))}</div>${legend}` },
      { t: 'She signs a receipt before getting the keys',
        p: 'The receipt locks her picks. The studio sees only random-looking numbers, and she cannot change her mind later.',
        v: () => `<div class="duo"><div class="who"><h3>Carla's picks, locked</h3><div class="tiles one">${copies.carla.slice(HALF).map((v, i) => tile(HALF + i, v)).join('')}</div></div>
          <div class="who"><h3>What the studio receives</h3><div class="hexes">${copies.carla.slice(HALF).map(() => `<span>${Array.from(crypto.getRandomValues(new Uint8Array(5)), (b) => b.toString(16).padStart(2, '0')).join('')}…</span>`).join('')}</div><p class="small muted">Signed by Carla with RSA-PSS</p></div></div>` },
      { t: 'You are the studio: try to frame Carla',
        p: 'You know the top row. Click each spot in the bottom row to guess what she picked.',
        v: () => `<div class="who photo solo"><h3>Your fake photo</h3>${grid([...copies.carla.slice(0, HALF), ...guess], (i) => (i < HALF ? {} : { tag: 'button', cls: 'pick', attr: `data-guess="${i - HALF}" aria-label="Spot ${i + 1}: ${guess[i - HALF] === null ? 'not guessed' : esc(art[i][guess[i - HALF]])}"` }))}
          <div class="row"><button data-story="random">Guess all for me</button><span class="small muted">${guess.filter((g) => g !== null).length} of ${HALF} guessed</span></div></div>`,
        ready: () => guess.every((g) => g !== null), next: 'Send it to the judge' },
      { t: 'The judge opens Carla\'s receipt',
        p: 'Every hidden detail in the photo must match what she locked in.',
        v: () => { const h = hiddenHits(), all = h === HALF;
          return `<div class="duo"><div class="who photo"><h3>Your fake photo</h3>${grid([...copies.carla.slice(0, HALF), ...guess], (i) => ({ cls: i < HALF ? '' : guess[i - HALF] === copies.carla[i] ? 'hit' : 'miss' }))}</div>
          <div class="who"><h3>Carla's receipt, opened</h3>${grid(copies.carla)}</div></div>
          ${all ? banner('inconclusive', 'You guessed all 8') + '<p>That happens 1 time in 256 with 8 spots. The real judge needs at least 10 visible hidden spots, where the chance is at most 1 in 1,024. With all 16 it is 1 in 65,536.</p>'
            : banner('rejected', 'Rejected: Carla is cleared') + `<p>${HALF - h} of ${HALF} hidden details are wrong. Whoever made this photo did not have Carla's copy.</p>`}`; } },
      { t: 'A real leak still gets caught',
        p: 'Bilal photographs his own copy. It shows his secret picks too, because he does have the copy.',
        v: () => `<div class="duo"><div class="who photo"><h3>Leaked photo</h3>${grid(copies.bilal, (i) => ({ cls: i < HALF ? '' : 'hit' }))}</div><div class="who"><h3>Bilal's receipt, opened</h3>${grid(copies.bilal)}</div></div>${banner('confirmed', 'Confirmed: from Bilal\'s copy')}` },
      { t: 'Before and after',
        p: 'The studio can still find a leaker. It can no longer invent one.',
        v: () => `<table class="ba"><tr><th></th><th>Normal watermark</th><th>LeakProof</th></tr>
          <tr><td>Finds whose copy leaked</td><td class="y">Yes</td><td class="y">Yes</td></tr>
          <tr><td>Studio knows every detail of a copy</td><td class="n">Yes</td><td class="y">No, half are secret</td></tr>
          <tr><td>Studio can fake a leak</td><td class="n">Yes, perfectly</td><td class="y">At most 1 in 1,024</td></tr>
          <tr><td>An innocent tester can prove it</td><td class="n">No</td><td class="y">Yes, with the signed receipt</td></tr></table>`,
        end: '<button class="primary" data-story="crypto-0">The cryptography behind it</button>' },
    ],
  };
  const legend = '<div class="legend small"><span>top row: picked by the studio</span><span>bottom row: picked by the tester</span></div>';

  // "Crypto" tab: the cryptography behind each step, as pages for the presentation
  const flow = (items) => `<div class="flow">${items.map(([a, b, c]) => `<div class="${c}"><b>${a}</b><span>${b}</span></div>`).join('')}</div>`;
  const tbl = (head, rows, cls = '') => `<table class="ctab ${cls}"><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</table>`;
  const cards = (list) => `<div class="duo top">${list.map(([t, c, items]) => `<div class="cbox ${c}"><h3>${t}</h3><ul>${items.map((x) => `<li>${x}</li>`).join('')}</ul></div>`).join('')}</div>`;
  const CRYPTO = [
    { n: 'Goals', t: 'What we wanted, and what we built', p: '',
      v: () => cards([['Objectives', 'c', ['Find whose copy leaked from one photo', 'Leave at most a 1 in 1,024 chance of framing a tester', 'Keep the tester\'s picks secret from the studio', 'Sign every step, so a judge can check it']],
        ['Implementation', 'm', ['Python 3', 'The <b>cryptography</b> library for AES, SHA-256, RSA-PSS and RSA-OAEP', 'RSA oblivious transfer implemented in the project (ot.py)', 'Local web portal for the studio, testers and judge']]]) },
    { n: 'Six steps', t: 'The protocol in six steps', p: 'Each step uses its own cryptography.',
      v: () => `<div class="six">${[['1', 'Package', 'c', 'The studio encrypts all versions and signs the package', 'AES-256-GCM, SHA-256, RSA-PSS'], ['2', 'Pick', 'm', 'The tester chooses 16 versions in secret', 'RSA oblivious transfer'], ['3', 'Receipt', 'm', 'The tester signs the choices to lock them', 'RSA-PSS'],
        ['4', 'Deliver', 'c', 'The studio checks the receipt, then sends the keys', 'AES-256-GCM, RSA-OAEP, RSA-PSS'], ['5', 'Investigate', 'c', 'The studio compares the photo with its own spots', 'Any two testers differ in 6+ spots'], ['6', 'Judge', 'y', 'The judge checks signatures and the secret picks', 'RSA-PSS, receipt opening']]
        .map(([n, t, c, d, k]) => `<div class="${c}"><b><i>${n}</i>${t}</b><p>${d}</p><small>${k}</small></div>`).join('')}</div>` },
    { n: 'Package', code: 'package', t: 'Package: encrypt everything, sign once', p: 'Everyone downloads the same package. Nobody can open it without the keys.',
      v: () => flow([['64 pieces', '32 spots, each in version A and B', 'y'], ['AES-256-GCM', 'A new random key for each piece', 'c'], ['SHA-256', 'One fingerprint of the whole package', 'y'], ['RSA-PSS', 'The studio signs the fingerprint', 'm']])
        + '<ul class="clist"><li>GCM detects any change, and ties each piece to its scene, spot and version</li><li>One signature protects the whole package</li></ul>' },
    { n: 'Pick', code: 'pick', t: 'Pick: oblivious transfer hides the choice', p: 'The tester gets one key out of two. The studio never learns which one.',
      v: () => `<div class="ot"><div class="cbox m"><h3>Tester</h3><p>Wants B, picks secret k = 7<br><b>v = 55 + 7³ mod 187 = 24</b></p><p>Knows only k = 7<br><b class="gr">97 − 7 = 90, key B</b><br><span class="rd">165 − 7 = 158, useless</span></p></div>
        <div class="arrows"><div class="m">sends 24<i>⟶</i></div><div class="c">sends 165 and 97<i>⟵</i></div></div>
        <div class="cbox c"><h3>Studio</h3><p>Computes both candidates<br><b>k0 = 115, k1 = 7</b><br><span class="ye">Which one is real? No way to tell.</span></p><p>Hides key A = 50 and key B = 90<br><b>50 + 115 = 165</b><br><b>90 + 7 = 97</b></p></div></div>
        <p class="small muted">Toy numbers: N = 187, e = 3, d = 107, x0 = 20, x1 = 55. The real system uses a 2048-bit N, and AES-GCM instead of addition.</p>` },
    { n: 'The flaw we fixed', code: 'flaw', t: 'The flaw we fixed: a bad key reveals every pick', p: '',
      v: () => `<div class="duo top"><div class="cbox r"><h3>Original design: e = 65537</h3><p class="huge">16 / 16</p><p>picks recovered by the studio in our test</p><p class="muted">The studio picks a prime p where 65537 divides p − 1, then tests which version each v fits.</p></div>
        <div class="cbox g"><h3>Final design: prime e larger than N</h3><p class="huge">2<sup>2048</sup> + 981</p><p>the smallest prime above 2<sup>2048</sup></p><p class="muted">It can never divide p − 1 or q − 1, so v fits both versions equally. The tester checks the key first.</p></div></div>` },
    { n: 'Receipt and delivery', code: 'deliver', t: 'Receipt and delivery: sign first, then send the keys', p: 'AES locks the data and RSA carries the key. This is the hybrid part.',
      v: () => '<h3>Receipt, from the tester</h3>' + flow([['16 numbers', 'One for each hidden pick', 'm'], ['RSA-PSS', 'The tester signs them, so the picks are locked', 'm'], ['Check first', 'The studio verifies the signature before sending keys', 'c']])
        + '<h3>Delivery, from the studio</h3>' + flow([['Key bundle', 'The studio\'s 16 keys and the oblivious transfer replies', 'c'], ['AES-256-GCM', 'Locks the bundle', 'c'], ['RSA-OAEP', 'Wraps the AES key for this tester only', 'm'], ['RSA-PSS', 'The studio signs the delivery', 'm']]) },
    { n: 'Judge', code: 'judge', t: 'Judge: trust only signatures', p: 'The studio\'s spots give a suspect. The judge then makes six checks.',
      v: () => tbl(['#', 'The judge asks', 'Checked with'], [['1', 'Did the studio sign this package?', 'RSA-PSS and SHA-256'], ['2', 'Did the tester sign this receipt?', 'RSA-PSS'], ['3', 'Do the studio\'s spots match what it delivered?', 'Signed delivery'], ['4', 'Are versions A and B really different?', 'Both versions decrypted, AES-GCM'], ['5', 'Is the receipt opened honestly?', 'Signed by the tester, v = x + k<sup>e</sup> mod N'], ['6', 'Do the secret picks match the photo?', 'At least 10 visible, all must match']], 'judge6')
        + '<p class="ye"><b>1 in 1,024: the best chance the studio has to frame someone, by guessing 10 picks</b></p>' },
    { n: 'Algorithms', code: 'algorithms', t: 'All the algorithms and their settings', p: 'Symmetric for the data, asymmetric for keys, signatures and secret picks.',
      v: () => tbl(['Algorithm', 'Type', 'Settings', 'Job in LeakProof'], [['<b class="cy">AES-256-GCM</b>', 'Symmetric', '256-bit key, 96-bit nonce, 128-bit tag', 'Encrypts the scene and the deliveries'], ['<b class="ye">SHA-256</b>', 'Hash', '256-bit hash', 'Fingerprint of the whole package'], ['<b class="mg">RSA-PSS</b>', 'Asymmetric', '3072-bit key, SHA-256, 32-byte salt', 'Signs packages, receipts, deliveries, openings'], ['<b class="mg">RSA-OAEP</b>', 'Asymmetric', '3072-bit key, SHA-256', 'Wraps the AES key for one tester'], ['<b class="mg">RSA oblivious transfer</b>', 'Asymmetric', '2048-bit N, prime e larger than N', 'Delivers only the version the tester picked']]) },
    { n: 'Tests', code: 'tests', t: 'We attacked our own system', p: 'Each attack has an automated test, and all of them pass.',
      v: () => tbl(['Attacker', 'Attack', 'Result'], [['Studio', 'Fakes a leak by guessing the picks', 'Rejected by the judge'], ['Studio', 'Chooses a bad RSA key to see the picks', 'Key refused by the tester app'], ['Studio', 'Makes versions A and B identical', 'Caught by the judge'], ['Studio', 'Breaks one key to learn a pick', 'Its own signature proves it cheated'], ['Tester', 'Tries to open the version not picked', 'Decryption fails'], ['Anyone', 'Changes a package, receipt or signature', 'Signature check fails']], 'attacks') },
    { n: 'Limits', t: 'What it cannot do yet, and what comes next', p: '',
      v: () => cards([['Limits', 'r', ['Traces leaks, does not stop them', 'Finds the copy, not the person', 'Testers who mix copies can defeat it', 'At most 256 testers per scene', 'Needs 10 or more visible hidden spots', 'Teaching code, not hardened for production']],
        ['Next steps', 'g', ['Codes that still work when testers mix copies', 'Marks that survive cropping and real photos', 'Tester app on its own machine, with encrypted keys', 'Post-quantum algorithms instead of RSA']]]) },
    { n: 'Our work', t: 'LeakProof finds the leaker and protects the innocent', p: '',
      v: () => cards([['Our work', 'c', ['The idea and the protocol', 'The choice of algorithms and keys', 'The required tests and the judge\'s rules', 'The portal\'s design system']],
        ['AI use, declared', 'm', ['Claude wrote the code from our design', 'It reviewed the design and found the e = 65537 flaw', 'It drafted the documents and slides', 'Details are in Section 9 of the report']]]) + '<p class="mono">github.com/yousef-r-younis/leakproof</p>' },
    { n: 'Closing', t: 'An old idea, now with proof', p: '',
      v: () => `<video class="closing" src="/closing.mp4" autoplay controls playsinline aria-label="Arabic quote: in the world of intelligence, the best way to find the source of a leak is to plant different information in each circle and watch what comes back"></video>
        <p class="quote">“In the world of intelligence, the best way to find the source of a leak is to plant different information in each circle, and watch what comes back.”</p>
        <p class="st-text">LeakProof does this for games, and the studio cannot fake the proof.</p><p class="big ye">Questions?</p>` },
  ];
  STORIES.crypto = CRYPTO;
  let showCode = false; const codeCache = {};
  // tiny Python highlighter: comments, strings, keywords
  const hl = (src) => { const re = /(#.*$)|("{3}[\s\S]*?"{3}|[fb]?"(?:[^"\\\n]|\\.)*"|[fb]?'(?:[^'\\\n]|\\.)*')|\b(def|return|if|not|for|in|while|and|or|raise|try|except|from|None|True|False|import|class)\b/gm;
    let out = '', at = 0; for (const m of src.matchAll(re)) { out += esc(src.slice(at, m.index)) + `<span class="${m[1] ? 'k-c' : m[2] ? 'k-s' : 'k-k'}">${esc(m[0])}</span>`; at = m.index + m[0].length; } return out + esc(src.slice(at)); };
  const codeView = (list) => `<div class="code" tabindex="0" aria-label="Source code">${list.map((x) => `<h3>${esc(x.caption)}</h3><p class="mono-small">${esc(x.file)}, line ${x.line}</p><pre>${hl(x.code)}</pre>`).join('')}</div>`;

  async function loadCode(c) {
    if (!codeCache[c]) { const r = await fetch(`/api/code?page=${c}`); if (!r.ok) throw new Error('could not load the code'); codeCache[c] = (await r.json()).snippets; }
    return codeCache[c];
  }
  // explanations for the demo steps that have no page of their own in the Crypto section
  const EXTRA = {
    open: { t: 'Unlock with the private key', p: 'The delivery is hybrid: RSA unlocks the AES key, and AES unlocks everything else.',
      v: () => flow([['RSA-OAEP', 'The tester\'s private key unwraps the AES key', 'm'], ['AES-256-GCM', 'Opens the bundle and detects any change', 'c'], ['RSA-PSS', 'Checks the studio\'s signature', 'm'], ['Oblivious transfer', 'Opens only the 16 versions the tester picked', 'm']]) },
    match: { t: 'No secret needed here', p: 'This step only compares patterns. It gives a suspect, not a proof.',
      v: () => flow([['The photo', 'Which version is visible at each spot', 'y'], ['Compare', 'With the 16 studio spots of every tester', 'c'], ['0 differences', 'That tester is the suspect', 'g']]) + '<ul class="clist"><li>Any two testers differ in at least 6 spots, so with 5 or fewer covered only one can match</li></ul>' },
    frame: { t: 'Why the studio must guess', p: 'The oblivious transfer never told the studio what Carla picked.',
      v: () => flow([['16 studio spots', 'The studio knows them, so it copies them', 'c'], ['16 secret spots', 'A guess is right half of the time', 'r'], ['10 or more visible', 'All must be right: at most 1 in 1,024', 'y']]) },
    cheat: { t: 'Its own signature proves it cheated', p: 'If the delivery fails, the tester does not complain about which spot. He keeps the signed bundle as evidence.',
      v: () => flow([['Signed bundle', 'Verify the studio\'s RSA-PSS signature', 'c'], ['Dani\'s opening', 'Verify his signature and use his k', 'm'], ['Try to open', 'The signed key does not decrypt', 'r'], ['Verdict', 'Only the studio could have made it', 'g']]) },
  };
  async function panel(c, mode) {
    const s = EXTRA[c] || CRYPTO.find((x) => x.code === c);
    return `<div class="story inpanel"><p class="st-title">${s.t}</p>${mode === 'code' ? codeView(await loadCode(c)) : `${s.p ? `<p class="st-text">${s.p}</p>` : ''}${s.v()}`}</div>`;
  }

  async function render(app, which) {
    if (!art) {
      app.innerHTML = '<p class="muted">Loading…</p>';
      const r = await fetch('/api/art'); if (!r.ok) throw new Error('could not load the scene drawings');
      art = (await r.json()).spots;
      if (!app.querySelector('.muted') || tab !== which) return;
    }
    if (!copies) reset();
    const list = STORIES[which], i = pos[which], s = list[i], ready = !s.ready || s.ready();
    const code = which === 'crypto' && showCode && s.code;
    if (code) await loadCode(s.code);
    app.innerHTML = `<h1>${{ before: 'Before LeakProof', after: 'After LeakProof', crypto: 'The cryptography' }[which]}</h1>
      ${which === 'crypto' ? '' : '<p class="muted">Simplified simulation with 16 spots. The app uses 32 spots and real cryptography.</p>'}
      <div class="card story"><h2>${which === 'crypto' ? 'Page' : 'Step'} ${i + 1} of ${list.length}</h2><p class="st-title">${s.t}</p>${s.p ? `<p class="st-text">${s.p}</p>` : ''}
      <div class="st-stage" aria-live="polite">${code ? codeView(codeCache[s.code]) : s.v()}</div>
      <div class="row st-nav"><button data-story="back" ${i ? '' : 'disabled'}>Back</button>
        ${i < list.length - 1 ? `<button class="primary" data-story="next" ${ready ? '' : 'disabled'}>${s.next || 'Next'}</button>` : ''}${s.end || ''}${s.code ? `<button class="${showCode ? '' : 'codebtn'}" data-story="code">${showCode ? 'Show the explanation' : 'Show the code'}</button>` : ''}
        <span class="spacer"></span><button data-story="restart">Restart</button></div></div>`;
  }
  // returns a step id when the story hands over to another step, true when it only needs a redraw
  function act(which, a) {
    const list = STORIES[which], s = list[pos[which]];
    if (a === 'package' || a === 'crypto-0') return a;
    if (a === 'code') { showCode = !showCode; return true; }
    if (a !== 'random') showCode = false;
    if (a === 'next' && pos[which] < list.length - 1 && (!s.ready || s.ready())) pos[which]++;
    if (a === 'back' && pos[which]) pos[which]--;
    if (a === 'random') guess = bits(HALF);
    if (a === 'restart') { pos[which] = 0; if (which !== 'crypto') reset(); }
    return true;
  }
  function goto(i) { pos.crypto = i; showCode = false; }
  function pick(k) { guess[k] = guess[k] === 0 ? 1 : 0; }
  const pages = () => CRYPTO.map((c) => c.n);
  const restart = () => { pos.before = pos.after = pos.crypto = 0; showCode = false; reset(); };
  return { render, act, pick, goto, panel, pages, restart, page: () => pos.crypto };
})();
