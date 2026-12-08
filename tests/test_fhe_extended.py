"""Deeper correctness, regression and cross-scheme agreement tests."""

import random

import pytest

from src.fhe import paillier_scheme as paillier

tenseal = pytest.importorskip("tenseal")
from src.fhe import bfv_scheme as bfv  # noqa: E402
from src.fhe import ckks_scheme as ckks  # noqa: E402

SGCC_TOTAL_WH = 1_153_960  # the 50-customer total quoted on the LS-STAR slides


@pytest.fixture(scope="module")
def pk():
    return paillier.generate_paillier_keypair(1024)


def test_paillier_encryption_is_randomized(pk):
    pub, _ = pk
    first, second = paillier.encrypt_value(pub, 7), paillier.encrypt_value(pub, 7)
    assert first.ciphertext(be_secure=False) != second.ciphertext(be_secure=False)


@pytest.mark.parametrize("value", [0, 1, -1, 10**6, -(10**6)])
def test_paillier_signed_roundtrip(pk, value):
    pub, priv = pk
    assert paillier.decrypt_value(priv, paillier.encrypt_value(pub, value)) == value


def test_paillier_addition_is_commutative_and_matches_cleartext(pk):
    pub, priv = pk
    rng = random.Random(1)
    values = [rng.randint(0, 50_000) for _ in range(60)]
    forward = paillier.encrypt_value(pub, 0)
    for v in values:
        forward = paillier.homomorphic_add(forward, paillier.encrypt_value(pub, v))
    backward = paillier.encrypt_value(pub, 0)
    for v in reversed(values):
        backward = paillier.homomorphic_add(backward, paillier.encrypt_value(pub, v))
    assert paillier.decrypt_value(priv, forward) == paillier.decrypt_value(priv, backward) == sum(values)


def test_paillier_multiply_by_zero_and_plain_add(pk):
    pub, priv = pk
    ct = paillier.encrypt_value(pub, 99)
    assert paillier.decrypt_value(priv, paillier.multiply_plaintext(ct, 0)) == 0
    assert paillier.decrypt_value(priv, paillier.add_plaintext(ct, 1)) == 100


# --- BFV plaintext-modulus overflow: regression for the finding in the report ---

def test_bfv_default_modulus_wraps_on_the_sgcc_total():
    readings = [SGCC_TOTAL_WH // 50] * 50
    demo = bfv.encrypted_sum_demo(readings, poly_modulus_degree=8192)
    assert demo["wrapped"] is True
    assert demo["decrypted_total"] == sum(readings) % bfv.DEFAULT_BFV_PLAIN_MODULUS
    assert demo["decrypted_total"] != sum(readings)


def test_bfv_large_modulus_is_exact_on_the_sgcc_total():
    readings = [SGCC_TOTAL_WH // 50] * 50
    demo = bfv.encrypted_sum_demo(readings, poly_modulus_degree=8192,
                                  plain_modulus=bfv.LARGE_BFV_PLAIN_MODULUS)
    assert demo["wrapped"] is False
    assert demo["decrypted_total"] == sum(readings)


def test_sum_wraps_boundary():
    t = bfv.DEFAULT_BFV_PLAIN_MODULUS
    assert not bfv.sum_wraps([t - 1])
    assert bfv.sum_wraps([t])


def test_bfv_large_modulus_supports_batching():
    assert (bfv.LARGE_BFV_PLAIN_MODULUS - 1) % (2 * 16384) == 0


def test_bfv_oversized_vector_is_split_not_rejected():
    """TenSEAL accepts more values than slots (4096) by using extra ciphertexts.

    The payload still round-trips, but it no longer fits one ciphertext, so
    ciphertext bytes grow and some operations are disabled. Edge sizing must
    keep readings per payload <= poly_modulus_degree.
    """

    ctx = bfv.create_bfv_context(4096)
    values = list(range(4097))
    vec = bfv.encrypt_integers(ctx, values)
    assert vec.size() == 4097
    assert bfv.decrypt_integers(vec) == values
    one = len(bfv.encrypt_integers(ctx, values[:4096]).serialize())
    assert len(vec.serialize()) > 1.5 * one


def test_bfv_one_multiplication_then_add_is_exact():
    ctx = bfv.create_bfv_context(8192)
    a, b = bfv.encrypt_integers(ctx, [3, 4]), bfv.encrypt_integers(ctx, [5, 6])
    out = bfv.homomorphic_add(bfv.homomorphic_multiply(a, b), a)
    assert bfv.decrypt_integers(out)[:2] == [18, 28]


# --- CKKS accuracy ---

def test_ckks_error_after_one_multiply_is_bounded():
    ctx = ckks.create_ckks_context(ckks.DEFAULT_CKKS_CONFIGS[0])
    xs, ys = [0.98, 1.01, 1.2], [1.1, 0.9, 0.5]
    prod = ckks.decrypt_floats(ckks.approximate_multiply(ckks.encrypt_floats(ctx, xs),
                                                          ckks.encrypt_floats(ctx, ys)))
    for got, x, y in zip(prod, xs, ys):
        assert got == pytest.approx(x * y, abs=1e-4)


def test_ckks_add_matches_cleartext():
    ctx = ckks.create_ckks_context(ckks.DEFAULT_CKKS_CONFIGS[0])
    out = ckks.decrypt_floats(ckks.approximate_add(ckks.encrypt_floats(ctx, [1.5, 2.5]),
                                                   ckks.encrypt_floats(ctx, [0.25, -2.5])))
    assert out[:2] == pytest.approx([1.75, 0.0], abs=1e-4)


# --- Cross-scheme agreement on the repo's real telemetry ---

def test_all_three_schemes_agree_on_real_telemetry(telemetry):
    from src.smartgrid.workloads import POWER_COLUMN

    floats = [float(v) for v in telemetry[POWER_COLUMN].iloc[:50]]
    ints = [int(round(v * 1000)) for v in floats]
    p = paillier.encrypted_sum_demo(ints, key_bits=1024)
    b = bfv.encrypted_sum_demo(ints, poly_modulus_degree=8192, plain_modulus=bfv.LARGE_BFV_PLAIN_MODULUS)
    c = ckks.encrypted_average_demo(floats)
    assert p["decrypted_total"] == b["decrypted_total"] == sum(ints)
    assert c["decrypted_average"] == pytest.approx(sum(floats) / 50, abs=1e-4)
