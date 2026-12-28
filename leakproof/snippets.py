"""The code shown in the portal. Each entry points at the real source files
(first line .. last line), so the page always shows the code that is actually running."""

from __future__ import annotations

import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# page -> [(caption, file, text on the first line, text on the last line)]
SNIPPETS = {
    "package": [
        ("Each version gets its own AES key", "leakproof/studio.py", "pair = [new_aes_key(), new_aes_key()]", "            })"),
        ("AES-256-GCM with a fresh 96-bit nonce", "leakproof/common.py", "def gcm_encrypt", 'return {"nonce"'),
        ("Hash the package, then sign the hash", "leakproof/studio.py", "h = package_hash(package)", '"package.json")'),
    ],
    "pick": [
        ("Tester: hide the pick b inside v", "leakproof/ot.py", "def receiver_choose", "return Choice(b, k, v)"),
        ("Studio: answer both versions, without knowing which one opens", "leakproof/ot.py", "for bit, (x, m) in enumerate", "return OTReply(*out)"),
        ("Tester: open only the version that was picked", "leakproof/ot.py", "def receiver_open", "raise OTFailure("),
    ],
    "flaw": [
        ("The fix: the smallest prime above 2^2048", "leakproof/ot.py", "def safe_exponent", "return c"),
        ("The tester refuses a bad key", "leakproof/ot.py", "if e <= n:", 'raise InvalidOTKey("e is not prime")'),
        ("Our test of the attack: all 16 picks recovered", "tests/test_ot.py", "def test_malformed_key_reveals_every_pick", "self.assertEqual(correct, 16)"),
    ],
    "deliver": [
        ("Tester: sign the 16 v values", "leakproof/tester.py", 'receipt = {"scene_id"', 'signed = {"receipt"'),
        ("Studio: check the receipt before sending anything", "leakproof/studio.py", 'if not verify(tester["sign_pub"]', 'raise StudioError("receipt signature invalid")'),
        ("Hybrid encryption: AES locks the bundle, RSA-OAEP wraps the AES key", "leakproof/studio.py", 'signed = {"bundle": bundle', '"deliveries", tester_id + ".json")'),
    ],
    "open": [
        ("Tester: RSA unwraps the AES key, AES opens the bundle, then check the signature", "leakproof/tester.py", 'k = oaep_decrypt(', "studio signature on the delivery is invalid"),
        ("Tester: open only the version that was picked", "leakproof/ot.py", "def receiver_open", "raise OTFailure("),
    ],
    "match": [
        ("Count the studio spots that differ, for every tester", "leakproof/studio.py", "for tid, pattern in secret", "rows.append("),
        ("Every new pattern differs from the others in at least 6 spots", "leakproof/studio.py", "def _assign_pattern", "return p"),
    ],
    "frame": [
        ("The fake leak: known studio spots, guessed secret spots", "leakproof/studio.py", 'if sp["kind"] == "assigned":', "ver = secrets.randbelow(2)"),
    ],
    "cheat": [
        ("Is the evidence signed by the studio?", "leakproof/judge.py", 'if not verify(studio["sign_pub"], evidence["signature"]', "evidence is not signed by the studio"),
        ("Does each signed reply open with the tester's own pick?", "leakproof/judge.py", 'for o in tester_opening["opening"]["openings"]', '"studio_cheated": True'),
    ],
    "judge": [
        ("Check 5: does (b, k) really open the receipt?", "leakproof/ot.py", "def check_opening", "return b in (0, 1)"),
        ("Check 6: compare the secret picks with the photo", "leakproof/judge.py", "# 6. compare with the leak", "Too few hidden spots visible"),
    ],
    "algorithms": [
        ("RSA-PSS signatures", "leakproof/common.py", "_PSS = padding.PSS", "return b64e(private_key.sign("),
        ("RSA-OAEP key wrapping", "leakproof/common.py", "_OAEP = padding.OAEP", "return b64e(load_public("),
        ("AES-256-GCM", "leakproof/common.py", "def new_aes_key", 'return {"nonce"'),
    ],
    "tests": [
        ("A framing attempt must be rejected", "tests/test_flow.py", "def test_framing_with_guessed_picks_is_rejected", 'self.assertIn("framing"'),
    ],
}


def snippet(page: str) -> list[dict]:
    out = []
    for caption, name, first, last in SNIPPETS[page]:
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        a = next(i for i, t in enumerate(lines) if first in t)
        b = next(i for i in range(a, len(lines)) if last in lines[i])
        out.append({"caption": caption, "file": name, "line": a + 1, "code": textwrap.dedent("\n".join(lines[a:b + 1]))})
    return out
