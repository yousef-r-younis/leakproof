"""The judge: decides whether a leak really came from the accused tester's copy.

Rules agreed in advance (design decisions):
  * only an opening SIGNED BY THE TESTER counts (the studio can open any receipt both ways)
  * at least MIN_VISIBLE_HIDDEN hidden spots must be visible in the leak, and all must match
  * a tester whose assigned spots match and who refuses to open the receipt is treated as confirmed
"""

from __future__ import annotations

import json

from cryptography.exceptions import InvalidTag

from . import ot
from .common import b64d, canon, gcm_decrypt, sha256_hex, verify
from .store import Store
from .studio import package_hash, spot_aad
from .tester import ot_public

MIN_VISIBLE_HIDDEN = 10


def judge(store: Store, scene_id: str, accused: str, clues: dict[int, int], studio_reveal: dict, tester_opening: dict | None) -> dict:
    steps = []
    ok = lambda t: steps.append(["ok", t])
    bad = lambda t: steps.append(["bad", t])
    info = lambda t: steps.append(["info", t])
    done = lambda verdict, summary: {"verdict": verdict, "summary": summary, "steps": steps}

    doc = store.read("public", "scenes", scene_id, "package.json")
    studio = store.read("public", "studio.json")
    pkg = doc["package"]
    # 1. package
    if package_hash(pkg) != doc["package_sha256"] or not verify(studio["sign_pub"], doc["signature"], {"package_sha256": doc["package_sha256"]}):
        bad("Studio signature on the scene package is INVALID")
        return done("rejected", "The scene package was altered or was not signed by the studio, so it cannot be used as evidence.")
    ok(f"Studio RSA-PSS signature on package {doc['package_sha256'][:12]}… verified")

    # 2. receipt
    tester = store.read("public", "testers.json", default={}).get(accused)
    rdoc = store.read("public", "scenes", scene_id, "receipts", accused + ".json")
    if not tester or not rdoc or not verify(tester["sign_pub"], rdoc["signature"], rdoc["receipt"]) or rdoc["receipt"]["package_sha256"] != doc["package_sha256"]:
        bad("The accused tester's receipt is missing, altered or for another package")
        return done("rejected", "There is no valid signed receipt linking the accused tester to this package.")
    receipt = rdoc["receipt"]
    ok(f"{accused}'s RSA-PSS signature on the receipt (16 locked-in picks) verified")

    # 3. assigned spots: the delivery the studio signed for this tester
    dlv = studio_reveal.get("delivery")
    if not dlv or not verify(studio["sign_pub"], dlv["signature"], dlv["bundle"]) or dlv["bundle"]["receipt_sha256"] != sha256_hex(canon(rdoc)):
        bad("The studio cannot show a validly signed delivery to this tester")
        return done("rejected", "No proof of what the accused received.")
    a_mism = [a["spot"] for a in dlv["bundle"]["assigned"] if a["spot"] in clues and clues[a["spot"]] != a["version"]]
    a_vis = sum(1 for a in dlv["bundle"]["assigned"] if a["spot"] in clues)
    if a_mism:
        bad(f"Assigned spots: {len(a_mism)} of {a_vis} visible differ from what the studio sent {accused}")
        return done("rejected", "The leak does not come from this tester's copy.")
    ok(f"Assigned spots: all {a_vis} visible match the copy the studio signed for {accused}")

    # 4. studio reveals both keys of every hidden spot: are A and B real and different?
    hidden = [sp for sp in pkg["spots"] if sp["kind"] == "hidden"]
    for sp in hidden:
        i = sp["spot"]
        try:
            a, b = (gcm_decrypt(b64d(studio_reveal["version_keys"][i][v]), sp["versions"][v], spot_aad(scene_id, i, v)) for v in (0, 1))
        except InvalidTag:
            bad(f"Spot #{i + 1}: the studio's revealed keys do not open the package versions")
            return done("rejected", "The studio's keys do not match its own package.")
        if a.rstrip() == b.rstrip() or sp["labels"][0].strip() == sp["labels"][1].strip():
            bad(f"Spot #{i + 1}: versions A and B are IDENTICAL ('{sp['labels'][0].strip()}'). A photo could never tell them apart.")
            return done("rejected", "The studio built a package where hidden spots prove nothing: framing attempt.")
    ok(f"All {len(hidden)} hidden spots have two genuinely different versions (A ≠ B, labels differ)")

    # 5. the tester's own opening
    if tester_opening is None:
        info(f"{accused} refused to open the receipt")
        return done("confirmed-by-refusal", "Assigned spots match and the tester refused to open the receipt (agreed rule: counts as confirmed).")
    body = tester_opening["opening"]
    if not verify(tester["sign_pub"], tester_opening["signature"], body) or body["tester_id"] != accused or body["scene_id"] != scene_id:
        bad("The opening is not signed by the accused tester (an opening from the studio does not count)")
        return done("rejected", "The receipt opening was not validly signed by the accused tester for this scene, so it does not count.")
    pk = ot_public(pkg)
    h = bytes.fromhex(doc["package_sha256"])
    vs = {x["spot"]: int(x["v"]) for x in receipt["vs"]}
    picks = {}
    for o in body["openings"]:
        x0, x1 = ot.derive_x(pk, h, accused, o["spot"])
        if not ot.check_opening(pk, x0, x1, vs[o["spot"]], o["b"], int(o["k"])):
            bad(f"Spot #{o['spot'] + 1}: (b, k) does not open the receipt value v")
            return done("rejected", "The tester's opening does not match the receipt.")
        picks[o["spot"]] = o["b"]
    ok(f"Tester-signed opening verified: v = x_b + k^e mod N holds for all {len(picks)} hidden spots")

    # 6. compare with the leak
    vis = [s for s in picks if s in clues]
    mism = [s for s in vis if clues[s] != picks[s]]
    if mism:
        bad(f"Hidden spots: {len(mism)} of {len(vis)} visible do NOT match {accused}'s secret picks (e.g. spot #{mism[0] + 1})")
        return done("rejected", f"Not {accused}'s copy. Whoever made this leak did not know the tester's hidden picks: likely a framing attempt.")
    if len(vis) < MIN_VISIBLE_HIDDEN:
        info(f"Only {len(vis)} hidden spots visible (need {MIN_VISIBLE_HIDDEN})")
        return done("inconclusive", "Too few hidden spots visible to rule out framing.")
    ok(f"Hidden spots: all {len(vis)} visible match {accused}'s secret picks")
    return done("confirmed", f"Leak confirmed from {accused}'s copy. A studio guessing the picks would succeed with probability 1 in {2 ** len(vis):,}.")


def check_cheating_evidence(store: Store, scene_id: str, tester_id: str, evidence: dict, tester_opening: dict) -> dict:
    """A tester whose delivery failed shows the studio-signed bundle plus their opening. If the
    reply for their pick does not decrypt, the studio's own signature proves it cheated."""
    studio = store.read("public", "studio.json")
    doc = store.read("public", "scenes", scene_id, "package.json")
    pkg = doc["package"]
    if not verify(studio["sign_pub"], evidence["signature"], evidence["bundle"]):
        return {"studio_cheated": False, "reason": "evidence is not signed by the studio"}
    tester = store.read("public", "testers.json")[tester_id]
    if not verify(tester["sign_pub"], tester_opening["signature"], tester_opening["opening"]):
        return {"studio_cheated": False, "reason": "opening not signed by the tester"}
    pk, h = ot_public(pkg), bytes.fromhex(doc["package_sha256"])
    replies = {r["spot"]: r for r in evidence["bundle"]["ot_replies"]}
    spots = {sp["spot"]: sp for sp in pkg["spots"]}
    for o in tester_opening["opening"]["openings"]:
        r = replies[o["spot"]]
        ch = ot.Choice(o["b"], int(o["k"]), 0)
        try:
            key = ot.receiver_open(pk, ch, ot.OTReply(b64d(r["nonce0"]), b64d(r["ct0"]), b64d(r["nonce1"]), b64d(r["ct1"])), ot.context_bytes(h, tester_id, o["spot"]))
            gcm_decrypt(key, spots[o["spot"]]["versions"][o["b"]], spot_aad(scene_id, o["spot"], o["b"]))
        except (ot.OTFailure, InvalidTag):
            return {"studio_cheated": True, "spot": o["spot"], "reason": f"the studio-signed reply for spot #{o['spot'] + 1} does not open the version the tester picked"}
    return {"studio_cheated": False, "reason": "every reply opens correctly"}
