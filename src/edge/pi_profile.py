"""Raspberry Pi hardware profiling.

Collects the facts a reviewer needs to trust an edge benchmark: board model,
CPU frequency and governor, SoC temperature, and the firmware's throttling
flags (under-voltage, frequency capping, thermal throttling). All readers take
a ``root`` so tests can point them at a fake filesystem, and every reader
returns ``None`` instead of raising when a source is unavailable, so the same
code runs on a workstation (where it simply reports "not a Raspberry Pi").
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import platform
import re
import shutil
import subprocess

THROTTLE_BITS = {
    0: "under-voltage now",
    1: "arm frequency capped now",
    2: "throttled now",
    3: "soft temperature limit now",
    16: "under-voltage has occurred",
    17: "arm frequency capping has occurred",
    18: "throttling has occurred",
    19: "soft temperature limit has occurred",
}
_THROTTLED_RE = re.compile(r"throttled\s*=\s*(0x[0-9a-fA-F]+)")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").replace("\x00", "").strip()
    except OSError:
        return None


def read_pi_model(root: Path = Path("/")) -> str | None:
    """Return the board model string, e.g. 'Raspberry Pi 4 Model B Rev 1.4'."""

    return _read_text(root / "proc/device-tree/model")


def is_raspberry_pi(root: Path = Path("/")) -> bool:
    model = read_pi_model(root)
    return bool(model and "raspberry pi" in model.lower())


def read_cpu_temp_c(root: Path = Path("/")) -> float | None:
    raw = _read_text(root / "sys/class/thermal/thermal_zone0/temp")
    if raw is None:
        return None
    try:
        return int(raw) / 1000.0
    except ValueError:
        return None


def read_cpu_freq_mhz(root: Path = Path("/")) -> float | None:
    raw = _read_text(root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    if raw is None:
        return None
    try:
        return int(raw) / 1000.0
    except ValueError:
        return None


def read_governor(root: Path = Path("/")) -> str | None:
    return _read_text(root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


def parse_throttled_output(text: str) -> int | None:
    """Parse ``vcgencmd get_throttled`` output ('throttled=0x50005') to an int."""

    match = _THROTTLED_RE.search(text or "")
    return int(match.group(1), 16) if match else None


def decode_throttled(value: int | None) -> list[str]:
    """Translate the firmware bitmask into human-readable flags."""

    if not value:
        return []
    return [label for bit, label in THROTTLE_BITS.items() if value & (1 << bit)]


def read_throttled() -> int | None:
    """Query the firmware via ``vcgencmd`` (None if unavailable)."""

    exe = shutil.which("vcgencmd")
    if exe is None:
        return None
    try:
        out = subprocess.run(
            [exe, "get_throttled"], capture_output=True, text=True, timeout=5, check=False
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_throttled_output(out)


@dataclass(slots=True, frozen=True)
class EdgeProfile:
    """Point-in-time edge-device snapshot."""

    is_raspberry_pi: bool
    model: str | None
    machine: str
    python: str
    cpu_freq_mhz: float | None
    governor: str | None
    cpu_temp_c: float | None
    throttled_raw: int | None
    throttle_flags: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)

    def as_label(self) -> str:
        board = self.model or f"non-Pi ({self.machine})"
        freq = f"{self.cpu_freq_mhz:.0f} MHz" if self.cpu_freq_mhz is not None else "freq n/a"
        gov = self.governor or "governor n/a"
        return f"{board} | {self.machine} | {freq} | {gov}"

    @property
    def clean(self) -> bool:
        """True when no throttling flag is set (benchmark is trustworthy)."""

        return not self.throttle_flags


def collect_edge_profile(root: Path = Path("/"), *, throttled: int | None = None) -> EdgeProfile:
    """Snapshot the device. Pass ``throttled`` to bypass the vcgencmd call (tests)."""

    raw = throttled if throttled is not None else read_throttled()
    return EdgeProfile(
        is_raspberry_pi=is_raspberry_pi(root),
        model=read_pi_model(root),
        machine=platform.machine(),
        python=platform.python_version(),
        cpu_freq_mhz=read_cpu_freq_mhz(root),
        governor=read_governor(root),
        cpu_temp_c=read_cpu_temp_c(root),
        throttled_raw=raw,
        throttle_flags=decode_throttled(raw),
    )


__all__ = [
    "EdgeProfile",
    "collect_edge_profile",
    "decode_throttled",
    "is_raspberry_pi",
    "parse_throttled_output",
    "read_cpu_freq_mhz",
    "read_cpu_temp_c",
    "read_governor",
    "read_pi_model",
    "read_throttled",
]
