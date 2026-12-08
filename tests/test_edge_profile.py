from src.edge import pi_profile as pp


def fake_pi(tmp_path, model="Raspberry Pi 4 Model B Rev 1.4\x00", temp="61234", freq="1500000", gov="ondemand"):
    (tmp_path / "proc/device-tree").mkdir(parents=True)
    (tmp_path / "proc/device-tree/model").write_text(model)
    (tmp_path / "sys/class/thermal/thermal_zone0").mkdir(parents=True)
    (tmp_path / "sys/class/thermal/thermal_zone0/temp").write_text(temp)
    cpu = tmp_path / "sys/devices/system/cpu/cpu0/cpufreq"
    cpu.mkdir(parents=True)
    (cpu / "scaling_cur_freq").write_text(freq)
    (cpu / "scaling_governor").write_text(gov)
    return tmp_path


def test_detects_pi_and_strips_nul(tmp_path):
    root = fake_pi(tmp_path)
    assert pp.is_raspberry_pi(root)
    assert pp.read_pi_model(root) == "Raspberry Pi 4 Model B Rev 1.4"


def test_non_pi_is_not_detected(tmp_path):
    assert not pp.is_raspberry_pi(tmp_path)
    assert pp.read_cpu_temp_c(tmp_path) is None


def test_sensor_parsing(tmp_path):
    root = fake_pi(tmp_path)
    assert pp.read_cpu_temp_c(root) == 61.234
    assert pp.read_cpu_freq_mhz(root) == 1500.0
    assert pp.read_governor(root) == "ondemand"


def test_throttle_decoding():
    assert pp.parse_throttled_output("throttled=0x50005") == 0x50005
    assert pp.decode_throttled(0) == []
    flags = pp.decode_throttled(0x50005)
    assert "under-voltage now" in flags and "throttling has occurred" in flags
    assert pp.parse_throttled_output("garbage") is None


def test_profile_cleanliness_and_label(tmp_path):
    root = fake_pi(tmp_path)
    clean = pp.collect_edge_profile(root, throttled=0)
    assert clean.clean and "Raspberry Pi 4" in clean.as_label()
    assert not pp.collect_edge_profile(root, throttled=0x4).clean
