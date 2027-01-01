"""RSA 1-out-of-2 oblivious transfer (Even-Goldreich-Lempel style).

Teaching implementation for LeakProof, phase 1. Only this file is "our own
crypto": AES-GCM and SHA-256 come from the `cryptography` library and hashlib.

The studio (sender) holds two AES keys, m0 (version A) and m1 (version B).
The tester (receiver) picks b in {0, 1}. At the end:
  * the tester learns m_b and nothing about m_(1-b),
  * the studio learns nothing about b.

Protocol, for one hidden spot (all arithmetic mod N):
  1. Both sides derive x0, x1 = H(package hash, tester ID, spot, 0/1) mod N.
  2. Tester: random k, sends v = x_b + k^e.
  3. Studio: k0 = (v - x0)^d, k1 = (v - x1)^d.  One of them equals k; the studio
     cannot tell which, because v is uniformly random whatever b is.
  4. Studio: c0 = AES-GCM(SHA-256(k0, context), m0), c1 = AES-GCM(SHA-256(k1, context), m1).
  5. Tester: decrypts c_b with SHA-256(k, context). Opening c_(1-b) would need
     (v - x_(1-b))^d, an e-th root mod N, i.e. breaking RSA.

DESIGN CHANGE vs. the brief (see README): the public exponent is a PRIME
LARGER THAN N, not 65537. With e = 65537 a dishonest studio can choose N so
that x -> x^e is not a permutation and then learn every pick (see
`malformed_key_attack` and its test). A prime e > N can never divide phi(N),
and the tester can check that without knowing the factors of N.
"""

from __future__ import annotations

import hashlib
import math
import secrets
from dataclasses import dataclass
from functools import lru_cache

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DOMAIN = b"LeakProof-OT-v1"

# ---------------------------------------------------------------- number theory helpers

_SMALL_PRIMES = [p for p in range(3, 2**16, 2) if all(p % q for q in range(3, int(p**0.5) + 1, 2))]


def is_probable_prime(n: int, rounds: int = 40) -> bool:
    """Miller-Rabin test. Used by the TESTER to check the studio's exponent."""
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0:
        return False
    for p in _SMALL_PRIMES[:200]:
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


# Why not e = 65537? A dishonest studio could choose a prime p where 65537 divides p-1.
# Then k^e covers only a small part of the numbers mod p, so the studio can test whether
# v - x0 or v - x1 is an e-th power and learn the tester's pick for every hidden spot.
# A prime e larger than N cannot divide p-1 or q-1, so k^e can be any value mod N and
# v looks equally random for both picks.
@lru_cache(maxsize=None)
def safe_exponent(bits: int) -> int:
    """The smallest prime above 2^bits. It is larger than every N of `bits` bits,
    so gcd(e, phi(N)) = 1 is guaranteed. It is a fixed public constant per key size."""
    c = 2**bits + 1
    while not is_probable_prime(c):
        c += 2
    return c


# ---------------------------------------------------------------- keys

@dataclass(frozen=True)
class OTPublicKey:
    n: int
    e: int


@dataclass(frozen=True)
class OTPrivateKey:
    n: int
    e: int
    d: int

    @property
    def public(self) -> OTPublicKey:
        return OTPublicKey(self.n, self.e)


def generate_ot_key(bits: int = 2048) -> OTPrivateKey:
    """Studio side. Primes p, q come from the trusted library; we only choose e and d."""
    nums = rsa.generate_private_key(public_exponent=65537, key_size=bits).private_numbers()
    p, q = nums.p, nums.q
    n = p * q
    e = safe_exponent(bits)
    lam = math.lcm(p - 1, q - 1)
    d = pow(e, -1, lam)
    return OTPrivateKey(n, e, d)


class InvalidOTKey(ValueError):
    pass


def validate_ot_public_key(pk: OTPublicKey, min_bits: int = 2048) -> None:
    """Tester side, BEFORE sending any v. Raises InvalidOTKey if the key could leak picks.

    * e must be prime and larger than N: then x -> x^e permutes Z_N whenever N is
      square-free, whatever primes the studio chose.
    * N must have no small prime factor: a factor like 3 would let the studio test
      v - x_i mod 3 and learn b about half of the time.
    """
    n, e = pk.n, pk.e
    if n.bit_length() < min_bits:
        raise InvalidOTKey(f"N has {n.bit_length()} bits, need at least {min_bits}")
    if n % 2 == 0:
        raise InvalidOTKey("N is even")
    for p in _SMALL_PRIMES:
        if n % p == 0:
            raise InvalidOTKey(f"N has a small prime factor {p}")
    if e <= n:
        raise InvalidOTKey("e must be larger than N (e = 65537 lets a dishonest studio learn picks)")
    if not is_probable_prime(e):
        raise InvalidOTKey("e is not prime")


# ---------------------------------------------------------------- shared derivations

def _enc(*parts) -> bytes:
    """Unambiguous encoding: each part is length-prefixed, so ("ab","c") != ("a","bc")."""
    out = bytearray()
    for p in parts:
        if isinstance(p, int):
            p = p.to_bytes((p.bit_length() + 7) // 8 or 1, "big")
        elif isinstance(p, str):
            p = p.encode()
        out += len(p).to_bytes(4, "big") + p
    return bytes(out)


def hash_to_zn(n: int, *parts) -> int:
    """Expand SHA-256 in counter mode to bitlen(N) + 128 bits, then reduce mod N.
    The extra 128 bits make the result statistically uniform mod N."""
    nbytes = (n.bit_length() + 128 + 7) // 8
    seed = _enc(DOMAIN, b"x", *parts)
    stream = b"".join(hashlib.sha256(seed + i.to_bytes(4, "big")).digest() for i in range((nbytes + 31) // 32))
    return int.from_bytes(stream[:nbytes], "big") % n


def derive_x(pk: OTPublicKey, package_hash: bytes, tester_id: str, spot: int) -> tuple[int, int]:
    return (hash_to_zn(pk.n, package_hash, tester_id, spot, 0),
            hash_to_zn(pk.n, package_hash, tester_id, spot, 1))


def context_bytes(package_hash: bytes, tester_id: str, spot: int) -> bytes:
    return _enc(DOMAIN, b"ctx", package_hash, tester_id, spot)


def _pad_key(k_i: int, n: int, context: bytes, bit: int) -> bytes:
    """AES key = SHA-256(domain, context, bit, k_i). Hashing means the tester never
    sees k_(1-b) itself, so the studio is not a raw RSA decryption oracle."""
    kb = k_i.to_bytes((n.bit_length() + 7) // 8, "big")
    return hashlib.sha256(_enc(DOMAIN, b"pad", context, bit, kb)).digest()


# ---------------------------------------------------------------- the protocol

@dataclass(frozen=True)
class Choice:
    """Kept SECRET by the tester (needed later to open the receipt)."""
    b: int
    k: int
    v: int


def receiver_choose(pk: OTPublicKey, x0: int, x1: int, b: int) -> Choice:
    """Tester step 2. k is uniform in [1, N): then k^e is uniform, so v reveals nothing about b."""
    if b not in (0, 1):
        raise ValueError("b must be 0 or 1")
    k = secrets.randbelow(pk.n - 1) + 1
    v = ((x0, x1)[b] + pow(k, pk.e, pk.n)) % pk.n
    return Choice(b, k, v)


@dataclass(frozen=True)
class OTReply:
    nonce0: bytes
    ct0: bytes
    nonce1: bytes
    ct1: bytes


def sender_respond(sk: OTPrivateKey, x0: int, x1: int, v: int, m0: bytes, m1: bytes, context: bytes) -> OTReply:
    """Studio steps 3-4. m0, m1 are the AES keys of versions A and B."""
    if not 0 < v < sk.n:
        raise ValueError("v out of range")
    out = []
    for bit, (x, m) in enumerate(((x0, m0), (x1, m1))):
        k_i = pow((v - x) % sk.n, sk.d, sk.n)
        nonce = secrets.token_bytes(12)
        ct = AESGCM(_pad_key(k_i, sk.n, context, bit)).encrypt(nonce, m, context + bytes([bit]))
        out += [nonce, ct]
    return OTReply(*out)


class OTFailure(Exception):
    """Raised with a generic message: it must not say which spot or which version failed."""


def receiver_open(pk: OTPublicKey, choice: Choice, reply: OTReply, context: bytes) -> bytes:
    """Tester step 5: recover m_b."""
    nonce, ct = (reply.nonce0, reply.ct0) if choice.b == 0 else (reply.nonce1, reply.ct1)
    try:
        return AESGCM(_pad_key(choice.k, pk.n, context, choice.b)).decrypt(nonce, ct, context + bytes([choice.b]))
    except Exception:
        raise OTFailure("OT reply could not be opened") from None


def check_opening(pk: OTPublicKey, x0: int, x1: int, v: int, b: int, k: int) -> bool:
    """Judge: does (b, k) open v?  NOTE: the studio knows d, so it can produce a valid
    opening for BOTH b = 0 and b = 1. Only an opening signed by the tester may count."""
    return b in (0, 1) and 0 < k < pk.n and v == ((x0, x1)[b] + pow(k, pk.e, pk.n)) % pk.n


# ---------------------------------------------------------------- toy example from the brief

def toy_transfer(n=187, e=3, d=107, x0=20, x1=55, m0=50, m1=90, b=1, k=7) -> dict:
    """The insecure-size example, with addition instead of AES (unit test only)."""
    v = ((x0, x1)[b] + pow(k, e, n)) % n
    k0, k1 = pow((v - x0) % n, d, n), pow((v - x1) % n, d, n)
    c0, c1 = (m0 + k0) % n, (m1 + k1) % n
    got = ((c0, c1)[b] - k) % n
    other = ((c0, c1)[1 - b] - k) % n
    return dict(k_e=pow(k, e, n), v=v, k0=k0, k1=k1, c0=c0, c1=c1, got=got, other=other)


# ---------------------------------------------------------------- the attack that motivates e > N

def malformed_key(bits: int = 1024, e: int = 65537):
    """A DISHONEST studio key: prime p with e | (p - 1), so x -> x^e is not a permutation mod p."""
    half = bits // 2
    while True:
        m = secrets.randbits(half - 17) | (1 << (half - 18))
        p = 2 * e * m + 1
        if is_probable_prime(p):
            break
    while True:  # top two bits set so that N has exactly `bits` bits
        q = secrets.randbits(bits - half) | (3 << (bits - half - 2)) | 1
        while not is_probable_prime(q):
            q += 2
        if (p * q).bit_length() == bits:
            return p, q, OTPublicKey(p * q, e)


def malformed_key_attack(p: int, e: int, x0: int, v: int) -> int:
    """Studio guesses b from v alone: if b = 0 then v - x0 = k^e is an e-th power mod p,
    which happens for a random value only with probability 1/e."""
    return 0 if pow((v - x0) % p, (p - 1) // e, p) == 1 else 1


# ---------------------------------------------------------------- picks from one backed-up secret (fix for "lost k")

def derive_choice(pk: OTPublicKey, seed: bytes, x0: int, x1: int, context: bytes) -> Choice:
    """The tester's pick b and blinding value k come from ONE secret seed, so a tester who
    keeps the seed can always reopen the receipt. The studio never sees the seed, so b and k
    look uniformly random to it."""
    b = hashlib.sha256(_enc(DOMAIN, b"pick", seed, context)).digest()[0] & 1
    k = hash_to_zn(pk.n, b"blind", seed, context) or 1
    v = ((x0, x1)[b] + pow(k, pk.e, pk.n)) % pk.n
    return Choice(b, k, v)
