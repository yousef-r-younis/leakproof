"""Phase 1 tests: RSA oblivious transfer.  Run:  python -m unittest -v"""

import secrets
import unittest

from leakproof import ot

PKG = bytes.fromhex("aa" * 32)     # stands in for the signed package hash
TESTER = "tester-07"


class ToyExample(unittest.TestCase):
    """The numbers from the brief (insecure sizes)."""

    def test_toy_numbers(self):
        t = ot.toy_transfer()
        self.assertEqual(t["k_e"], 156)
        self.assertEqual(t["v"], 24)
        self.assertEqual(t["k0"], 115)
        self.assertEqual(t["k1"], 7)
        self.assertEqual((t["c0"], t["c1"]), (165, 97))
        self.assertEqual(t["got"], 90)      # key B, as chosen
        self.assertEqual(t["other"], 158)   # not key A (50)

    def test_toy_both_choices_every_k(self):
        for b in (0, 1):
            for k in range(1, 187):
                if k % 11 == 0 or k % 17 == 0:
                    continue
                t = ot.toy_transfer(b=b, k=k)
                self.assertEqual(t["got"], (50, 90)[b])


class RealSize(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sk = ot.generate_ot_key(2048)
        cls.pk = cls.sk.public

    def run_spot(self, spot, b):
        x0, x1 = ot.derive_x(self.pk, PKG, TESTER, spot)
        ctx = ot.context_bytes(PKG, TESTER, spot)
        m0, m1 = secrets.token_bytes(32), secrets.token_bytes(32)
        ch = ot.receiver_choose(self.pk, x0, x1, b)
        reply = ot.sender_respond(self.sk, x0, x1, ch.v, m0, m1, ctx)
        return x0, x1, ctx, m0, m1, ch, reply

    def test_key_is_well_formed_and_validates(self):
        self.assertEqual(self.pk.n.bit_length(), 2048)
        self.assertGreater(self.pk.e, self.pk.n)
        ot.validate_ot_public_key(self.pk)

    def test_16_hidden_spots_get_the_chosen_key(self):
        for spot in range(16):
            b = secrets.randbelow(2)
            _, _, ctx, m0, m1, ch, reply = self.run_spot(spot, b)
            self.assertEqual(ot.receiver_open(self.pk, ch, reply, ctx), (m0, m1)[b])

    def test_tester_cannot_open_the_other_version(self):
        for b in (0, 1):
            _, _, ctx, m0, m1, ch, reply = self.run_spot(3, b)
            flipped = ot.Choice(1 - b, ch.k, ch.v)          # use my k on the other branch
            with self.assertRaises(ot.OTFailure):
                ot.receiver_open(self.pk, flipped, reply, ctx)

    def test_reply_bound_to_context(self):
        _, _, ctx, m0, m1, ch, reply = self.run_spot(4, 1)
        other_ctx = ot.context_bytes(PKG, "someone-else", 4)
        with self.assertRaises(ot.OTFailure):
            ot.receiver_open(self.pk, ch, reply, other_ctx)

    def test_tampered_reply_fails_with_generic_message(self):
        _, _, ctx, m0, m1, ch, reply = self.run_spot(5, 0)
        bad = ot.OTReply(reply.nonce0, bytes([reply.ct0[0] ^ 1]) + reply.ct0[1:], reply.nonce1, reply.ct1)
        with self.assertRaises(ot.OTFailure) as cm:
            ot.receiver_open(self.pk, ch, bad, ctx)
        self.assertNotIn("5", str(cm.exception))        # does not say which spot

    def test_opening_check(self):
        x0, x1, ctx, m0, m1, ch, reply = self.run_spot(6, 1)
        self.assertTrue(ot.check_opening(self.pk, x0, x1, ch.v, ch.b, ch.k))
        self.assertFalse(ot.check_opening(self.pk, x0, x1, ch.v, 1 - ch.b, ch.k))

    def test_studio_can_open_receipt_both_ways(self):
        """Design flaw 3: whoever knows d can open v as A AND as B. So the judge must only
        accept an opening signed by the tester, never one handed in by the studio."""
        x0, x1, *_ , ch, _ = self.run_spot(7, secrets.randbelow(2))
        k0 = pow((ch.v - x0) % self.pk.n, self.sk.d, self.pk.n)
        k1 = pow((ch.v - x1) % self.pk.n, self.sk.d, self.pk.n)
        self.assertTrue(ot.check_opening(self.pk, x0, x1, ch.v, 0, k0))
        self.assertTrue(ot.check_opening(self.pk, x0, x1, ch.v, 1, k1))

    def test_x_values_differ_per_tester_and_spot(self):
        a = ot.derive_x(self.pk, PKG, TESTER, 1)
        self.assertNotEqual(a, ot.derive_x(self.pk, PKG, "tester-08", 1))
        self.assertNotEqual(a, ot.derive_x(self.pk, PKG, TESTER, 2))
        self.assertNotEqual(a[0], a[1])


class DishonestStudioKeys(unittest.TestCase):
    """Design flaw 1: with e = 65537, as in the brief, the studio can pick N to learn every pick."""

    def test_malformed_key_reveals_every_pick(self):
        p, q, pk = ot.malformed_key(1024, 65537)
        correct = 0
        for spot in range(16):
            x0, x1 = ot.derive_x(pk, PKG, TESTER, spot)
            ch = ot.receiver_choose(pk, x0, x1, secrets.randbelow(2))
            correct += ot.malformed_key_attack(p, pk.e, x0, ch.v) == ch.b
        self.assertEqual(correct, 16)

    def test_validation_rejects_e_65537(self):
        _, _, pk = ot.malformed_key(2048, 65537)
        with self.assertRaisesRegex(ot.InvalidOTKey, "larger than N"):
            ot.validate_ot_public_key(pk)

    def test_validation_rejects_small_factor(self):
        n = 3 * ((1 << 2046) + 2 * secrets.randbits(2000) + 1)    # 2048 bits, divisible by 3
        self.assertEqual(n.bit_length(), 2048)
        bad = ot.OTPublicKey(n, ot.safe_exponent(2048))
        with self.assertRaisesRegex(ot.InvalidOTKey, "small prime factor"):
            ot.validate_ot_public_key(bad)

    def test_validation_rejects_short_and_composite_e(self):
        good = ot.generate_ot_key(2048).public
        with self.assertRaises(ot.InvalidOTKey):
            ot.validate_ot_public_key(ot.OTPublicKey(good.n, ot.safe_exponent(2048) + 2))   # even, not prime
        with self.assertRaisesRegex(ot.InvalidOTKey, "bits"):
            ot.validate_ot_public_key(ot.OTPublicKey(good.n >> 600 | 1, ot.safe_exponent(2048)))


class ExponentChoice(unittest.TestCase):
    def test_exponent_is_smallest_prime_above_2_2048(self):
        e = ot.safe_exponent(2048)
        self.assertEqual(e, 2**2048 + 981)
        self.assertTrue(ot.is_probable_prime(e))
        for c in range(2**2048 + 1, e, 2):
            self.assertFalse(ot.is_probable_prime(c))


if __name__ == "__main__":
    unittest.main()
