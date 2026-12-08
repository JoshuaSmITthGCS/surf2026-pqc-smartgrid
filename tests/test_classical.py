import pytest

from src.classical import aes_baseline as aes


@pytest.mark.parametrize("bits", [128, 256])
@pytest.mark.parametrize("mode", ["CBC", "GCM"])
def test_aes_roundtrip(bits, mode):
    key = aes.generate_aes_key(bits)
    data = b"voltage=232.4;current=5.1" * 7
    assert aes.decrypt_aes(key, aes.encrypt_aes(key, data, mode)) == data


def test_aes_gcm_detects_tampering():
    key = aes.generate_aes_key(128)
    bundle = aes.encrypt_aes(key, b"meter-42", "GCM")
    flipped = bytes([bundle.ciphertext[0] ^ 1]) + bundle.ciphertext[1:]
    tampered = type(bundle)(**{**bundle.__dict__, "ciphertext": flipped}) if hasattr(bundle, "__dict__") else None
    if tampered is None:  # slots dataclass
        from dataclasses import replace

        tampered = replace(bundle, ciphertext=flipped)
    with pytest.raises(ValueError):
        aes.decrypt_aes(key, tampered)


def test_aes_rejects_bad_key_size():
    with pytest.raises(ValueError):
        aes.generate_aes_key(100)


def test_aes_benchmark_exports_rows(runner, telemetry, tmp_path):
    from src.smartgrid.workloads import build_payloads

    payloads = build_payloads(telemetry, (64,))
    records = aes.benchmark_aes_baselines(
        runner, trials=2, warmup=0, payload_sizes=(64,), key_sizes=(128,),
        payload_factory=lambda n: payloads[n], export_path="aes_test.csv",
    )
    assert len(records) == 4  # CBC/GCM x encrypt/decrypt
    assert (tmp_path / "aes_test.csv").exists()
