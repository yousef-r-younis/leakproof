"""The studio: builds the encrypted scene package, assigns fingerprints, answers
oblivious transfers, and investigates leaks. It never sees a tester's seed, b or k."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from . import ot, scene
from .common import (b64d, b64e, canon, fingerprint, gcm_decrypt, gcm_encrypt, load_private, new_aes_key, new_rsa_key,
                     oaep_encrypt, private_pem, public_pem, sha256_hex, sign, verify)
from .store import Store

N_ASSIGNED = N_HIDDEN = 16
MIN_DISTANCE = 6          # any two testers' assigned patterns differ in >= 6 of 16 spots


def spot_aad(scene_id: str, spot: int, version: int) -> bytes:
    return canon({"scene": scene_id, "spot": spot, "version": version})


def shared_aad(scene_id: str) -> bytes:
    return canon({"scene": scene_id, "part": "shared"})


def package_hash(package: dict) -> str:
    return sha256_hex(canon(package))


class StudioError(Exception):
    pass


class Studio:
    def __init__(self, store: Store):
        self.s = store

    # ------------------------------------------------------------ setup
    def setup(self, ot_bits: int = 2048):
        sign_key = new_rsa_key()
        ot_key = ot.generate_ot_key(ot_bits)
        self.s.write({"sign_priv": private_pem(sign_key), "ot": {"n": str(ot_key.n), "e": str(ot_key.e), "d": str(ot_key.d)}}, "studio", "keys.json")
        self.s.write({"sign_pub": public_pem(sign_key), "ot": {"n": str(ot_key.n), "e": str(ot_key.e)}}, "public", "studio.json")

    def _sign_key(self):
        return load_private(self.s.read("studio", "keys.json")["sign_priv"])

    def _ot_sk(self) -> ot.OTPrivateKey:
        k = self.s.read("studio", "keys.json")["ot"]
        return ot.OTPrivateKey(int(k["n"]), int(k["e"]), int(k["d"]))

    # ------------------------------------------------------------ step 1: package the scene
    def create_scene(self, title: str, cheat_identical_spot: int | None = None) -> str:
        """cheat_identical_spot: a DISHONEST studio makes A and B identical at one hidden spot
        (used to show that the judge catches it)."""
        scene_id = secrets.token_hex(8)
        hidden = sorted(secrets.SystemRandom().sample(range(scene.N_SPOTS), N_HIDDEN))
        shared_key = new_aes_key()
        keys, spots = [], []
        for i in range(scene.N_SPOTS):
            label_a, label_b, frag_a, frag_b = scene.CATALOGUE[i]
            if cheat_identical_spot is not None and i == hidden[cheat_identical_spot]:
                label_b, frag_b = label_a + " ", frag_a          # looks the same in any photo
            pair = [new_aes_key(), new_aes_key()]
            keys.append([b64e(k) for k in pair])
            spots.append({
                "spot": i, "kind": "hidden" if i in hidden else "assigned", "labels": [label_a, label_b],
                "versions": [gcm_encrypt(pair[0], scene.pad(frag_a), spot_aad(scene_id, i, 0)),
                             gcm_encrypt(pair[1], scene.pad(frag_b), spot_aad(scene_id, i, 1))],
            })
        pub = self.s.read("public", "studio.json")
        package = {
            "v": 1, "scene_id": scene_id, "title": title, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "studio_sign_pub": pub["sign_pub"], "ot_key": pub["ot"],
            "shared": gcm_encrypt(shared_key, scene.shared_content(title), shared_aad(scene_id)),
            "spots": spots,
        }
        h = package_hash(package)
        self.s.write({"package": package, "package_sha256": h, "signature": sign(self._sign_key(), {"package_sha256": h})},
                     "public", "scenes", scene_id, "package.json")
        self.s.write({"shared_key": b64e(shared_key), "version_keys": keys, "assignments": {}, "deliveries": {}},
                     "studio", "scenes", scene_id + ".json")
        return scene_id

    # ------------------------------------------------------------ fingerprints for assigned spots
    def _assign_pattern(self, secret: dict) -> list[int]:
        existing = list(secret["assignments"].values())
        for _ in range(20000):
            p = [secrets.randbelow(2) for _ in range(N_ASSIGNED)]
            if all(sum(a != b for a, b in zip(p, q)) >= MIN_DISTANCE for q in existing):
                return p
        raise StudioError("no room for another tester in this scene (16 spots, distance 6 allows at most 256)")

    # ------------------------------------------------------------ steps 3-4: receipt, then delivery
    def deliver(self, scene_id: str, tester_id: str, cheat_spot: int | None = None) -> None:
        """Checks the tester's signed receipt FIRST, then sends the keys.
        cheat_spot: a DISHONEST studio breaks version B of one hidden spot (selective-failure attack)."""
        pkg_doc = self.s.read("public", "scenes", scene_id, "package.json")
        receipt_doc = self.s.read("public", "scenes", scene_id, "receipts", tester_id + ".json")
        tester = self.s.read("public", "testers.json", default={}).get(tester_id)
        if not (pkg_doc and receipt_doc and tester):
            raise StudioError("missing package, receipt or tester registration")
        receipt = receipt_doc["receipt"]
        if not verify(tester["sign_pub"], receipt_doc["signature"], receipt):
            raise StudioError("receipt signature invalid")
        if receipt["package_sha256"] != pkg_doc["package_sha256"] or receipt["scene_id"] != scene_id or receipt["tester_id"] != tester_id:
            raise StudioError("receipt is for a different package or tester")
        secret = self.s.read("studio", "scenes", scene_id + ".json")
        if tester_id in secret["deliveries"]:
            raise StudioError("already delivered: one delivery per receipt")

        package = pkg_doc["package"]
        hidden = [sp["spot"] for sp in package["spots"] if sp["kind"] == "hidden"]
        assigned = [sp["spot"] for sp in package["spots"] if sp["kind"] == "assigned"]
        if [x["spot"] for x in receipt["vs"]] != hidden:
            raise StudioError("receipt must cover exactly the hidden spots")
        sk = self._ot_sk()
        pkg_hash = bytes.fromhex(pkg_doc["package_sha256"])
        replies = []
        for j, item in enumerate(receipt["vs"]):
            spot, v = item["spot"], int(item["v"])
            x0, x1 = ot.derive_x(sk.public, pkg_hash, tester_id, spot)
            m0, m1 = (b64d(k) for k in secret["version_keys"][spot])
            if cheat_spot is not None and j == cheat_spot:
                m1 = secrets.token_bytes(32)
            r = ot.sender_respond(sk, x0, x1, v, m0, m1, ot.context_bytes(pkg_hash, tester_id, spot))
            replies.append({"spot": spot, "nonce0": b64e(r.nonce0), "ct0": b64e(r.ct0), "nonce1": b64e(r.nonce1), "ct1": b64e(r.ct1)})

        pattern = self._assign_pattern(secret)
        bundle = {
            "scene_id": scene_id, "tester_id": tester_id, "receipt_sha256": sha256_hex(canon(receipt_doc)),
            "shared_key": secret["shared_key"],
            "assigned": [{"spot": s, "version": pattern[i], "key": secret["version_keys"][s][pattern[i]]} for i, s in enumerate(assigned)],
            "ot_replies": replies,
        }
        signed = {"bundle": bundle, "signature": sign(self._sign_key(), bundle)}
        k = new_aes_key()
        aad = canon({"scene": scene_id, "tester": tester_id, "part": "delivery"})
        self.s.write({"wrapped_key": oaep_encrypt(tester["enc_pub"], k), "box": gcm_encrypt(k, canon(signed), aad)},
                     "public", "scenes", scene_id, "deliveries", tester_id + ".json")
        secret["assignments"][tester_id] = pattern
        secret["deliveries"][tester_id] = {"bundle": bundle, "signature": signed["signature"]}
        self.s.write(secret, "studio", "scenes", scene_id + ".json")

    # ------------------------------------------------------------ step 5: investigate
    def read_clues(self, scene_id: str, leak_svg: str) -> dict[int, int]:
        """Which version (0 = A, 1 = B) is visible at each spot. The studio knows every version's
        drawing, so it recognises them (stand-in for a person reading a photo)."""
        secret = self.s.read("studio", "scenes", scene_id + ".json")
        package = self.s.read("public", "scenes", scene_id, "package.json")["package"]
        seen = scene.spot_contents(leak_svg)
        clues = {}
        for sp in package["spots"]:
            i = sp["spot"]
            if i not in seen:
                continue
            for ver in (0, 1):
                frag = gcm_decrypt(b64d(secret["version_keys"][i][ver]), sp["versions"][ver], spot_aad(scene_id, i, ver)).decode().rstrip()
                if frag == seen[i]:
                    clues[i] = ver
                    break
        return clues

    def investigate(self, scene_id: str, clues: dict[int, int]) -> dict:
        secret = self.s.read("studio", "scenes", scene_id + ".json")
        package = self.s.read("public", "scenes", scene_id, "package.json")["package"]
        assigned = [sp["spot"] for sp in package["spots"] if sp["kind"] == "assigned"]
        visible = [s for s in assigned if s in clues]
        rows = []
        for tid, pattern in secret["assignments"].items():
            mism = sum(1 for i, s in enumerate(assigned) if s in clues and clues[s] != pattern[i])
            rows.append({"tester_id": tid, "visible_assigned": len(visible), "mismatches": mism})
        rows.sort(key=lambda r: (r["mismatches"], r["tester_id"]))
        matches = [r["tester_id"] for r in rows if r["mismatches"] == 0]
        return {
            "visible_assigned": len(visible), "rows": rows, "matches": matches,
            # two patterns differ in >= 6 spots, so with <= 5 assigned spots hidden only one copy can match
            "unique_guaranteed": len(visible) >= N_ASSIGNED - MIN_DISTANCE + 1,
        }

    # ------------------------------------------------------------ step 6 inputs for the judge
    def reveal_for_judge(self, scene_id: str, tester_id: str) -> dict:
        secret = self.s.read("studio", "scenes", scene_id + ".json")
        return {"version_keys": secret["version_keys"], "delivery": secret["deliveries"].get(tester_id)}

    # ------------------------------------------------------------ a dishonest studio trying to frame someone
    def fabricate_leak(self, scene_id: str, accused: str, covered: set[int]) -> str:
        """Builds a fake 'leak' with the accused's assigned versions and GUESSED hidden versions."""
        secret = self.s.read("studio", "scenes", scene_id + ".json")
        package = self.s.read("public", "scenes", scene_id, "package.json")["package"]
        pattern = secret["assignments"][accused]
        frags, ai = {}, 0
        for sp in package["spots"]:
            i = sp["spot"]
            if sp["kind"] == "assigned":
                ver = pattern[ai]; ai += 1
            else:
                ver = secrets.randbelow(2)                  # the studio cannot know the real pick
            frags[i] = gcm_decrypt(b64d(secret["version_keys"][i][ver]), sp["versions"][ver], spot_aad(scene_id, i, ver))
        shared = gcm_decrypt(b64d(secret["shared_key"]), package["shared"], shared_aad(scene_id))
        return scene.render(shared, frags, covered=covered, tilt=-2.0)

    def public_fingerprints(self) -> dict:
        pub = self.s.read("public", "studio.json")
        return {"sign": fingerprint(pub["sign_pub"]), "ot_bits": int(pub["ot"]["n"]).bit_length()}
