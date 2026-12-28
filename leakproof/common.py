"""Shared helpers: encoding, hashing, RSA-PSS signatures, RSA-OAEP, AES-256-GCM.
Everything here is a thin wrapper around the trusted `cryptography` library."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RSA_BITS = 3072  # signing and encryption keys (~128-bit security)


def b64e(b: bytes) -> str:
    return base64.b64encode(b).decode()


def b64d(s: str) -> bytes:
    return base64.b64decode(s)


def canon(obj) -> bytes:
    """Canonical JSON: sorted keys, no spaces. Signer and verifier hash the same bytes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- RSA keys (never one key for two jobs)

def new_rsa_key(bits: int = RSA_BITS):
    return rsa.generate_private_key(public_exponent=65537, key_size=bits)


def private_pem(key) -> str:
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()


def public_pem(key) -> str:
    return key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def load_private(pem: str):
    return serialization.load_pem_private_key(pem.encode(), password=None)


def load_public(pem: str):
    return serialization.load_pem_public_key(pem.encode())


def fingerprint(pem: str) -> str:
    return sha256_hex(pem.encode())[:16].upper()


# ---------------------------------------------------------------- RSA-PSS signatures

_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH)


def sign(private_key, obj) -> str:
    return b64e(private_key.sign(canon(obj), _PSS, hashes.SHA256()))


def verify(public_key_pem: str, signature_b64: str, obj) -> bool:
    try:
        load_public(public_key_pem).verify(b64d(signature_b64), canon(obj), _PSS, hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


# ---------------------------------------------------------------- RSA-OAEP

_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def oaep_encrypt(public_key_pem: str, data: bytes) -> str:
    return b64e(load_public(public_key_pem).encrypt(data, _OAEP))


def oaep_decrypt(private_key, data_b64: str) -> bytes:
    return private_key.decrypt(b64d(data_b64), _OAEP)


# ---------------------------------------------------------------- AES-256-GCM

def new_aes_key() -> bytes:
    return secrets.token_bytes(32)


def gcm_encrypt(key: bytes, plaintext: bytes, aad: bytes) -> dict:
    nonce = secrets.token_bytes(12)
    return {"nonce": b64e(nonce), "ct": b64e(AESGCM(key).encrypt(nonce, plaintext, aad))}


def gcm_decrypt(key: bytes, box: dict, aad: bytes) -> bytes:
    """Raises cryptography.exceptions.InvalidTag on a wrong key or any change."""
    return AESGCM(key).decrypt(b64d(box["nonce"]), b64d(box["ct"]), aad)
