import pytest
from dataclasses import replace

from src.classical import aes_baseline as aes
from src.classical import rsa_baseline as rsa


def test_gcm_nonces_are_unique():
    key = aes.generate_aes_key(128)
    nonces = {aes.encrypt_aes(key, b"x", "GCM").nonce if hasattr(aes.encrypt_aes(key, b"x", "GCM"), "nonce")
              else aes.encrypt_aes(key, b"x", "GCM").iv for _ in range(50)}
    assert len(nonces) == 50


def test_wrong_key_fails_gcm():
    bundle = aes.encrypt_aes(aes.generate_aes_key(128), b"reading", "GCM")
    with pytest.raises(ValueError):
        aes.decrypt_aes(aes.generate_aes_key(128), bundle)


@pytest.mark.parametrize("size", [0, 1, 15, 16, 17, 31, 32, 33, 1000])
def test_cbc_padding_roundtrip(size):
    key = aes.generate_aes_key(256)
    data = bytes(range(256)) * 4
    data = data[:size]
    assert aes.decrypt_aes(key, aes.encrypt_aes(key, data, "CBC")) == data


def test_rsa_roundtrip_and_oaep_limit():
    key = rsa.generate_rsa_keypair(2048)
    limit = rsa.max_oaep_plaintext_bytes(2048)
    assert limit == 190  # 256 - 2*32 - 2 for SHA-256 OAEP
    msg = b"m" * limit
    assert rsa.decrypt_rsa(key, rsa.encrypt_rsa(key.publickey(), msg)) == msg
    with pytest.raises(ValueError):
        rsa.encrypt_rsa(key.publickey(), b"m" * (limit + 1))


def test_rsa_cannot_add_ciphertexts():
    """RSA-OAEP is not additively homomorphic; this is why it is not the baseline."""

    key = rsa.generate_rsa_keypair(2048)
    a = rsa.encrypt_rsa(key.publickey(), (1).to_bytes(4, "big"))
    b = rsa.encrypt_rsa(key.publickey(), (2).to_bytes(4, "big"))
    combined = bytes(x ^ y for x, y in zip(a, b))
    with pytest.raises(ValueError):
        rsa.decrypt_rsa(key, combined)
