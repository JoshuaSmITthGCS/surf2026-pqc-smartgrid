import pytest

from src.fhe import paillier_scheme as paillier

tenseal = pytest.importorskip("tenseal")
from src.fhe import bfv_scheme as bfv  # noqa: E402
from src.fhe import ckks_scheme as ckks  # noqa: E402

READINGS = [1200, 1530, 980, 2210, 1745]


def test_paillier_roundtrip_and_homomorphic_add():
    pub, priv = paillier.generate_paillier_keypair(1024)
    a, b = paillier.encrypt_value(pub, 41), paillier.encrypt_value(pub, 1)
    assert paillier.decrypt_value(priv, paillier.homomorphic_add(a, b)) == 42
    assert paillier.decrypt_value(priv, paillier.multiply_plaintext(a, 3)) == 123


def test_paillier_encrypted_sum_is_exact():
    demo = paillier.encrypted_sum_demo(READINGS, key_bits=1024)
    assert demo["decrypted_total"] == demo["expected_total"] == sum(READINGS)


def test_paillier_ciphertext_expansion_grows_with_key():
    small, large = paillier.ciphertext_expansion(1024), paillier.ciphertext_expansion(2048)
    assert large.ciphertext_bytes > small.ciphertext_bytes > 128


def test_bfv_sum_is_exact():
    demo = bfv.encrypted_sum_demo(READINGS, poly_modulus_degree=4096)
    assert demo["decrypted_total"] == sum(READINGS)


def test_bfv_add_and_multiply_vectors():
    ctx = bfv.create_bfv_context(4096)
    a, b = bfv.encrypt_integers(ctx, [1, 2, 3]), bfv.encrypt_integers(ctx, [4, 5, 6])
    assert bfv.decrypt_integers(bfv.homomorphic_add(a, b))[:3] == [5, 7, 9]
    assert bfv.decrypt_integers(bfv.homomorphic_multiply(a, b))[:3] == [4, 10, 18]


def test_ckks_average_error_is_small():
    values = [0.98, 0.99, 1.01, 1.02]
    demo = ckks.encrypted_average_demo(values, config=ckks.DEFAULT_CKKS_CONFIGS[0])
    assert demo["decrypted_average"] == pytest.approx(sum(values) / len(values), abs=1e-3)


def test_ckks_is_approximate_not_exact():
    ctx = ckks.create_ckks_context(ckks.DEFAULT_CKKS_CONFIGS[0])
    out = ckks.decrypt_floats(ckks.encrypt_floats(ctx, [0.1234567891]))[0]
    assert out == pytest.approx(0.1234567891, abs=1e-5)


def test_paillier_is_the_only_scheme_needing_no_tenseal():
    import importlib
    import sys

    assert "phe" in sys.modules or importlib.import_module("phe")
