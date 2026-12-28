# LeakProof

CENG625 Cryptography and Advanced Computer Security, Fall 2026–2027
Yousef Younis (22230294), Moayad Salloum (22230296). Instructor: Dr. Omair Faraj.

Studios share unreleased game scenes with testers, and photos leak. LeakProof finds whose copy leaked, **without the studio being able to frame an innocent tester**.

Every tester downloads the same encrypted scene with 32 spots, each in version A or B:

- **16 assigned spots**: the studio picks each tester's versions (any two testers differ in at least 6). They point to the suspect.
- **16 hidden spots**: the tester picks through **RSA oblivious transfer**, and the studio cannot see the picks. They prove the leak really came from that copy.

## Run

```
pip install cryptography
cd "path\to\leakproof"
python app.py
```

Open <http://localhost:8000> (or double-click `start-windows.bat`), press **Set up demo**, then:

1. **Tester** tab: for each tester, **Choose hidden versions and send signed receipt**.
2. **Studio** tab: **Check receipt and deliver** (use **Deliver with sabotage** on one tester to show the selective-failure attack).
3. **Tester** tab: **Open delivery**, then **Leak a photo** from one tester.
4. **Investigate**: **Read the versions visible in the photo** → the matching copy → **Take … to the judge**.
5. **Judge**: **Tester opens the receipt** → CONFIRMED.
6. **Investigate**: **Fabricate a leak** against another tester → Judge → REJECTED (framing caught).
7. **Judge**: **Check a failed delivery** for the sabotaged tester → STUDIO CHEATED.

## Tests

```
python -m unittest discover -s tests -t . -v
```

30 tests, about 30 seconds: the toy OT example, real 2048-bit OT, sender and receiver privacy, tampered package / receipt / signature, honest leak confirmed, framing rejected, identical A/B caught, refusal, too few visible spots, a studio-made opening rejected, and the selective-failure attack caught with signed evidence. `tests/e2e_browser.py` drives the screens in Chrome (needs Playwright).

## Design decisions (changes to the original brief)

| Issue found | Decision |
| --- | --- |
| With e = 65537 a dishonest studio can choose N so that v reveals every pick (shown by a test) | OT exponent is a fixed public **prime larger than N**; the tester validates the key (prime e > N, no small factors of N) before sending anything |
| The studio knows d, so it can open any receipt both ways | The judge accepts only an opening **signed by the tester** |
| A guilty tester could refuse to open the receipt | Agreed rule: assigned spots match + refusal = **confirmed by refusal** |
| A tester who loses k could never defend themselves | b and k are **derived from one secret seed** the tester backs up |
| Sabotaging one reply lets the studio learn one pick from whether opening fails | The tester never retries; the studio-signed reply is kept as **evidence**, and the judge can prove the cheating |
| "A and B differ" must be visible, not just different bytes | The signed package carries a **label per version** ("mug: red" / "mug: blue"); the judge checks contents and labels differ |
| 16 spots with distance 6 | At most **256 testers per scene** (largest binary code of length 16 and distance 6) |

## Files

| File | What it does |
| --- | --- |
| `leakproof/ot.py` | RSA oblivious transfer (our own code), key validation, toy example, the e = 65537 attack |
| `leakproof/studio.py` | Package, fingerprint assignment, receipt check, delivery, investigation, fake-leak demo |
| `leakproof/tester.py` | Tester app: receipt, open delivery, leak photo, signed opening |
| `leakproof/judge.py` | The judge's checks and the cheating-evidence check |
| `leakproof/common.py` | AES-GCM, RSA-PSS, RSA-OAEP, SHA-256 wrappers around the `cryptography` library |
| `leakproof/scene.py` | The demo scene: 32 spots with two visible versions each |
| `leakproof/store.py` | Keeps studio, tester and public data in separate folders |
| `app.py`, `static/` | The four screens |

## Limits

- Traces leaks, does not stop them. It identifies a copy, not a person.
- Testers who combine copies, or edit the leak, can defeat version 1.
- For the demo all parties run in one process with separate folders; in reality each tester runs the tester app on their own machine.
- Private keys are stored unencrypted in each party's folder (a real app would protect them with a passphrase).
- Our OT is a teaching implementation, not production code.
