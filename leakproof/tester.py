"""The tester's local app. Its seed, picks (b), blinding values (k) and private keys stay in
data/testers/<id>/ and are never sent to the studio."""

from __future__ import annotations

import json
import secrets

from cryptography.exceptions import InvalidTag

from . import ot, scene
from .common import b64d, b64e, canon, gcm_decrypt, load_private, new_rsa_key, oaep_decrypt, private_pem, public_pem, sha256_hex, sign, verify
from .studio import package_hash, shared_aad, spot_aad
from .store import Store


class TesterError(Exception):
    pass


def ot_public(package: dict) -> ot.OTPublicKey:
    return ot.OTPublicKey(int(package["ot_key"]["n"]), int(package["ot_key"]["e"]))


class Tester:
    def __init__(self, store: Store, tester_id: str):
        self.s, self.id = store, tester_id

    # ------------------------------------------------------------ invitation: register public keys
    def register(self, name: str):
        sign_key, enc_key = new_rsa_key(), new_rsa_key()   # one key per job
        self.s.write({"sign_priv": private_pem(sign_key), "enc_priv": private_pem(enc_key), "seed": secrets.token_hex(32)},
                     "testers", self.id, "secret.json")
        reg = self.s.read("public", "testers.json", default={})
        reg[self.id] = {"name": name, "sign_pub": public_pem(sign_key), "enc_pub": public_pem(enc_key)}
        self.s.write(reg, "public", "testers.json")

    def _secret(self):
        return self.s.read("testers", self.id, "secret.json")

    def _load_package(self, scene_id: str) -> dict:
        doc = self.s.read("public", "scenes", scene_id, "package.json")
        studio = self.s.read("public", "studio.json")
        pkg = doc["package"]
        if package_hash(pkg) != doc["package_sha256"]:
            raise TesterError("package hash mismatch: the package was changed")
        if pkg["studio_sign_pub"] != studio["sign_pub"] or not verify(studio["sign_pub"], doc["signature"], {"package_sha256": doc["package_sha256"]}):
            raise TesterError("studio signature on the package is invalid")
        return doc

    def choices(self, doc: dict) -> list[tuple[int, ot.Choice]]:
        """Recompute this tester's secret picks from the seed (needed to request, open and prove)."""
        pkg = doc["package"]
        pk = ot_public(pkg)
        seed = bytes.fromhex(self._secret()["seed"])
        h = bytes.fromhex(doc["package_sha256"])
        out = []
        for sp in pkg["spots"]:
            if sp["kind"] != "hidden":
                continue
            x0, x1 = ot.derive_x(pk, h, self.id, sp["spot"])
            out.append((sp["spot"], ot.derive_choice(pk, seed, x0, x1, ot.context_bytes(h, self.id, sp["spot"]))))
        return out

    # ------------------------------------------------------------ steps 2-3: picks and signed receipt
    def request(self, scene_id: str) -> dict:
        doc = self._load_package(scene_id)
        ot.validate_ot_public_key(ot_public(doc["package"]))      # refuse a key that could leak picks
        receipt = {"scene_id": scene_id, "package_sha256": doc["package_sha256"], "tester_id": self.id,
                   "vs": [{"spot": spot, "v": str(ch.v)} for spot, ch in self.choices(doc)]}
        signed = {"receipt": receipt, "signature": sign(load_private(self._secret()["sign_priv"]), receipt)}
        self.s.write(signed, "public", "scenes", scene_id, "receipts", self.id + ".json")
        return signed

    # ------------------------------------------------------------ step 4: open the delivery
    def open(self, scene_id: str) -> dict:
        doc = self._load_package(scene_id)
        pkg, sec = doc["package"], self._secret()
        dlv = self.s.read("public", "scenes", scene_id, "deliveries", self.id + ".json")
        if not dlv:
            raise TesterError("no delivery yet")
        aad = canon({"scene": scene_id, "tester": self.id, "part": "delivery"})
        k = oaep_decrypt(load_private(sec["enc_priv"]), dlv["wrapped_key"])
        signed = json.loads(gcm_decrypt(k, dlv["box"], aad))
        bundle = signed["bundle"]
        studio = self.s.read("public", "studio.json")
        if not verify(studio["sign_pub"], signed["signature"], bundle):
            raise TesterError("studio signature on the delivery is invalid")
        receipt_doc = self.s.read("public", "scenes", scene_id, "receipts", self.id + ".json")
        if bundle["receipt_sha256"] != sha256_hex(canon(receipt_doc)) or bundle["tester_id"] != self.id:
            raise TesterError("delivery does not answer my receipt")

        spots = {sp["spot"]: sp for sp in pkg["spots"]}
        frags = {}
        try:
            for a in bundle["assigned"]:
                frags[a["spot"]] = gcm_decrypt(b64d(a["key"]), spots[a["spot"]]["versions"][a["version"]], spot_aad(scene_id, a["spot"], a["version"]))
            pk = ot_public(pkg)
            h = bytes.fromhex(doc["package_sha256"])
            replies = {r["spot"]: r for r in bundle["ot_replies"]}
            for spot, ch in self.choices(doc):
                r = replies[spot]
                reply = ot.OTReply(b64d(r["nonce0"]), b64d(r["ct0"]), b64d(r["nonce1"]), b64d(r["ct1"]))
                key = ot.receiver_open(pk, ch, reply, ot.context_bytes(h, self.id, spot))
                frags[spot] = gcm_decrypt(key, spots[spot]["versions"][ch.b], spot_aad(scene_id, spot, ch.b))
            shared = gcm_decrypt(b64d(bundle["shared_key"]), pkg["shared"], shared_aad(scene_id))
        except (ot.OTFailure, InvalidTag, KeyError):
            # Do NOT say which spot failed, never ask again with this receipt, keep the signed bundle as evidence.
            self.s.write(signed, "testers", self.id, "evidence", scene_id + ".json")
            raise TesterError("Delivery is invalid. The studio's signed reply was saved as evidence; do not request again.") from None
        svg = scene.render(shared, frags)
        self.s.write_text(svg, "testers", self.id, "copies", scene_id + ".svg")
        self.s.write({"shared": b64e(shared), "frags": {str(i): b64e(f) for i, f in frags.items()}}, "testers", self.id, "copies", scene_id + ".json")
        return {"svg": svg, "assigned": len(bundle["assigned"]), "hidden": len(bundle["ot_replies"])}

    # ------------------------------------------------------------ demo: this tester leaks a photo
    def leak_photo(self, scene_id: str, covered: set[int]) -> str:
        """Re-render my decrypted copy with some spots hidden and a slight tilt, like a phone photo."""
        c = self.s.read("testers", self.id, "copies", scene_id + ".json")
        frags = {int(i): b64d(f) for i, f in c["frags"].items()}
        return scene.render(b64d(c["shared"]), frags, covered=covered, tilt=-2.0)

    # ------------------------------------------------------------ step 6: signed opening for the judge
    def opening(self, scene_id: str) -> dict:
        doc = self._load_package(scene_id)
        body = {"scene_id": scene_id, "tester_id": self.id, "purpose": "open-receipt-for-judge",
                "openings": [{"spot": spot, "b": ch.b, "k": str(ch.k)} for spot, ch in self.choices(doc)]}
        return {"opening": body, "signature": sign(load_private(self._secret()["sign_priv"]), body)}

    def evidence(self, scene_id: str):
        return self.s.read("testers", self.id, "evidence", scene_id + ".json")
