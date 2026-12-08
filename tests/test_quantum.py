import pytest

from src.quantum import effective_aes_security_bits, estimate_logical_qubits_for_shor
from src.quantum.shor_attack import factors_from_order, multiplicative_order


def test_grover_halves_aes_key_strength():
    assert effective_aes_security_bits(128) == 64
    assert effective_aes_security_bits(256) == 128


def test_shor_qubit_estimate_matches_2n_plus_3_heuristic():
    assert estimate_logical_qubits_for_shor(2048) == 4099


def test_classical_order_and_factor_postprocessing():
    order = multiplicative_order(7, 15)
    assert order == 4
    assert tuple(sorted(factors_from_order(15, 7, order))) == (3, 5)


@pytest.mark.slow
def test_real_order_finding_factors_a_toy_paillier_modulus():
    pytest.importorskip("qiskit_aer")
    from src.quantum.shor_real_order_finding import factor_modulus_via_quantum_order

    result = factor_modulus_via_quantum_order(15, bases=[7, 2, 4, 8], shots=512)
    assert result.factors == (3, 5)
