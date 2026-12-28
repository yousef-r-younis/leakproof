"""Phases 2-4: package, receipt, delivery, investigation and judging.  Run:  python -m unittest discover -s tests -t . -v"""

import copy
import secrets
import tempfile
import unittest

from leakproof import ot
from leakproof.common import sign, load_private
from leakproof.judge import check_cheating_evidence, judge
from leakproof.store import Store
from leakproof.studio import Studio, StudioError
from leakproof.tester import Tester, TesterError

TESTERS = ["alice", "bilal", "carla", "dani"]


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = Store(cls.tmp.name)
        cls.studio = Studio(cls.store)
        cls.studio.setup()
        cls.testers = {t: Tester(cls.store, t) for t in TESTERS}
        for t, obj in cls.testers.items():
            obj.register(t.title())
        cls.scene = cls.studio.create_scene("Chapter 7: The Lighthouse")
        for t, obj in cls.testers.items():
            obj.request(cls.scene)
            cls.studio.deliver(cls.scene, t)
            obj.open(cls.scene)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pkg(self):
        return self.store.read("public", "scenes", self.scene, "package.json")

    def hidden_spots(self):
        return [sp["spot"] for sp in self.pkg()["package"]["spots"] if sp["kind"] == "hidden"]

    def cover(self, n_hidden=3, n_assigned=3):
        """Spots a photo does not show: a few hidden and a few assigned ones."""
        pkg = self.pkg()["package"]["spots"]
        r = secrets.SystemRandom()
        return set(r.sample([s["spot"] for s in pkg if s["kind"] == "hidden"], n_hidden) +
                   r.sample([s["spot"] for s in pkg if s["kind"] == "assigned"], n_assigned))

    # ---------------------------------------------------------------- delivery
    def test_every_tester_gets_a_full_scene(self):
        for t, obj in self.testers.items():
            svg = self.store.read_text("testers", t, "copies", self.scene + ".svg")
            self.assertEqual(svg.count('<g id="spot-'), 32)
            self.assertNotIn("not visible", svg)

    def test_assigned_patterns_differ_in_at_least_6_spots(self):
        pats = list(self.store.read("studio", "scenes", self.scene + ".json")["assignments"].values())
        for i in range(len(pats)):
            for j in range(i + 1, len(pats)):
                self.assertGreaterEqual(sum(a != b for a, b in zip(pats[i], pats[j])), 6)

    def test_studio_sees_only_random_looking_v_values(self):
        r = self.store.read("public", "scenes", self.scene, "receipts", "alice.json")["receipt"]
        n = int(self.pkg()["package"]["ot_key"]["n"])
        self.assertEqual(len(r["vs"]), 16)
        self.assertTrue(all(0 < int(x["v"]) < n for x in r["vs"]))
        self.assertNotIn("seed", str(self.store.read("public", "scenes", self.scene, "receipts", "alice.json")))

    def test_tester_cannot_open_the_version_they_did_not_pick(self):
        doc = self.pkg()
        t = self.testers["alice"]
        bundle = self.studio.reveal_for_judge(self.scene, "alice")["delivery"]["bundle"]
        pk = ot.OTPublicKey(int(doc["package"]["ot_key"]["n"]), int(doc["package"]["ot_key"]["e"]))
        h = bytes.fromhex(doc["package_sha256"])
        replies = {r["spot"]: r for r in bundle["ot_replies"]}
        from leakproof.common import b64d
        for spot, ch in t.choices(doc):
            r = replies[spot]
            reply = ot.OTReply(b64d(r["nonce0"]), b64d(r["ct0"]), b64d(r["nonce1"]), b64d(r["ct1"]))
            with self.assertRaises(ot.OTFailure):
                ot.receiver_open(pk, ot.Choice(1 - ch.b, ch.k, ch.v), reply, ot.context_bytes(h, "alice", spot))

    # ---------------------------------------------------------------- tampering
    def test_changed_package_is_detected(self):
        doc = self.pkg()
        bad = copy.deepcopy(doc)
        bad["package"]["title"] = "Edited"
        self.store.write(bad, "public", "scenes", self.scene, "package.json")
        try:
            with self.assertRaisesRegex(TesterError, "hash mismatch"):
                self.testers["alice"].request(self.scene)
        finally:
            self.store.write(doc, "public", "scenes", self.scene, "package.json")

    def test_changed_receipt_is_detected(self):
        r = self.store.read("public", "scenes", self.scene, "receipts", "bilal.json")
        bad = copy.deepcopy(r)
        bad["receipt"]["vs"][0]["v"] = str(int(bad["receipt"]["vs"][0]["v"]) + 1)
        self.store.write(bad, "public", "scenes", self.scene, "receipts", "eve.json")
        new = Tester(self.store, "eve"); new.register("Eve")
        bad["receipt"]["tester_id"] = "eve"
        self.store.write(bad, "public", "scenes", self.scene, "receipts", "eve.json")
        with self.assertRaisesRegex(StudioError, "signature invalid"):
            self.studio.deliver(self.scene, "eve")

    def test_changed_signature_is_detected(self):
        doc = self.pkg()
        bad = copy.deepcopy(doc)
        bad["signature"] = bad["signature"][:-6] + ("AAAAA=" if not bad["signature"].endswith("AAAAA=") else "BBBBB=")
        self.store.write(bad, "public", "scenes", self.scene, "package.json")
        try:
            with self.assertRaisesRegex(TesterError, "signature"):
                self.testers["alice"].request(self.scene)
        finally:
            self.store.write(doc, "public", "scenes", self.scene, "package.json")

    def test_no_second_delivery_for_the_same_receipt(self):
        with self.assertRaisesRegex(StudioError, "already delivered"):
            self.studio.deliver(self.scene, "alice")

    # ---------------------------------------------------------------- investigate and judge
    def test_honest_leak_is_traced_and_confirmed(self):
        leak = self.testers["bilal"].leak_photo(self.scene, self.cover())
        clues = self.studio.read_clues(self.scene, leak)
        inv = self.studio.investigate(self.scene, clues)
        self.assertEqual(inv["matches"], ["bilal"])
        self.assertTrue(inv["unique_guaranteed"])
        v = judge(self.store, self.scene, "bilal", clues, self.studio.reveal_for_judge(self.scene, "bilal"), self.testers["bilal"].opening(self.scene))
        self.assertEqual(v["verdict"], "confirmed", v)

    def test_framing_with_guessed_picks_is_rejected(self):
        leak = self.studio.fabricate_leak(self.scene, "carla", self.cover())
        clues = self.studio.read_clues(self.scene, leak)
        self.assertIn("carla", self.studio.investigate(self.scene, clues)["matches"])   # assigned spots point at carla
        v = judge(self.store, self.scene, "carla", clues, self.studio.reveal_for_judge(self.scene, "carla"), self.testers["carla"].opening(self.scene))
        self.assertEqual(v["verdict"], "rejected", v)
        self.assertIn("framing", v["summary"])

    def test_wrong_accused_is_rejected_on_assigned_spots(self):
        leak = self.testers["bilal"].leak_photo(self.scene, set())
        clues = self.studio.read_clues(self.scene, leak)
        v = judge(self.store, self.scene, "dani", clues, self.studio.reveal_for_judge(self.scene, "dani"), self.testers["dani"].opening(self.scene))
        self.assertEqual(v["verdict"], "rejected")

    def test_refusal_counts_as_confirmed(self):
        leak = self.testers["dani"].leak_photo(self.scene, self.cover())
        clues = self.studio.read_clues(self.scene, leak)
        v = judge(self.store, self.scene, "dani", clues, self.studio.reveal_for_judge(self.scene, "dani"), None)
        self.assertEqual(v["verdict"], "confirmed-by-refusal")

    def test_too_few_hidden_spots_visible_is_inconclusive(self):
        leak = self.testers["alice"].leak_photo(self.scene, self.cover(n_hidden=8, n_assigned=0))
        clues = self.studio.read_clues(self.scene, leak)
        v = judge(self.store, self.scene, "alice", clues, self.studio.reveal_for_judge(self.scene, "alice"), self.testers["alice"].opening(self.scene))
        self.assertEqual(v["verdict"], "inconclusive")

    def test_opening_made_by_the_studio_does_not_count(self):
        """The studio knows d, so it can produce a valid (b, k) matching the leak, but cannot sign as the tester."""
        leak = self.studio.fabricate_leak(self.scene, "carla", set())
        clues = self.studio.read_clues(self.scene, leak)
        doc = self.pkg()
        keys = self.store.read("studio", "keys.json")
        sk = ot.OTPrivateKey(int(keys["ot"]["n"]), int(keys["ot"]["e"]), int(keys["ot"]["d"]))
        h = bytes.fromhex(doc["package_sha256"])
        vs = {x["spot"]: int(x["v"]) for x in self.store.read("public", "scenes", self.scene, "receipts", "carla.json")["receipt"]["vs"]}
        forged = []
        for spot, v in vs.items():
            x0, x1 = ot.derive_x(sk.public, h, "carla", spot)
            b = clues[spot]
            k = pow((v - (x0, x1)[b]) % sk.n, sk.d, sk.n)
            self.assertTrue(ot.check_opening(sk.public, x0, x1, v, b, k))     # it really opens the receipt...
            forged.append({"spot": spot, "b": b, "k": str(k)})
        body = {"scene_id": self.scene, "tester_id": "carla", "purpose": "open-receipt-for-judge", "openings": forged}
        studio_signed = {"opening": body, "signature": sign(load_private(keys["sign_priv"]), body)}
        v = judge(self.store, self.scene, "carla", clues, self.studio.reveal_for_judge(self.scene, "carla"), studio_signed)
        self.assertEqual(v["verdict"], "rejected")                            # ...but is not signed by carla
        self.assertIn("not signed by the accused", str(v["steps"]))


class DishonestStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = Store(cls.tmp.name)
        cls.studio = Studio(cls.store)
        cls.studio.setup()
        cls.t = Tester(cls.store, "farah")
        cls.t.register("Farah")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_identical_versions_are_caught_by_the_judge(self):
        scene = self.studio.create_scene("Bad build", cheat_identical_spot=0)
        self.t.request(scene); self.studio.deliver(scene, "farah"); self.t.open(scene)
        leak = self.studio.fabricate_leak(scene, "farah", set())
        clues = self.studio.read_clues(scene, leak)
        v = judge(self.store, scene, "farah", clues, self.studio.reveal_for_judge(scene, "farah"), self.t.opening(scene))
        self.assertEqual(v["verdict"], "rejected")
        self.assertIn("IDENTICAL", str(v["steps"]))

    def test_selective_failure_is_caught_with_signed_evidence(self):
        scene = self.studio.create_scene("Sabotaged build")
        self.t.request(scene)
        doc = self.store.read("public", "scenes", scene, "package.json")
        # the test peeks at the pick so the sabotage hits a spot where farah chose B
        j = next(i for i, (_, ch) in enumerate(self.t.choices(doc)) if ch.b == 1)
        self.studio.deliver(scene, "farah", cheat_spot=j)
        with self.assertRaises(TesterError) as cm:
            self.t.open(scene)
        self.assertNotRegex(str(cm.exception), r"#\d|spot \d")              # does not say which spot
        res = check_cheating_evidence(self.store, scene, "farah", self.t.evidence(scene), self.t.opening(scene))
        self.assertTrue(res["studio_cheated"], res)


if __name__ == "__main__":
    unittest.main()
