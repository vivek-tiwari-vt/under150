"""Write the background clips under web/audio/ (D38). Stdlib only, seeded, so a rerun writes the same bytes.

8 kHz mono 16-bit WAV: phone audio is 8 kHz, so anything finer is lost on the line and only adds bytes.
Run: uv run python scripts/make_ambience.py
"""

import math
import random
import struct
import wave
from pathlib import Path

RATE = 8000
OUT = Path(__file__).resolve().parents[1] / "web" / "audio"


def _fade(samples: list[float], s: float = 0.15) -> list[float]:
    n = int(RATE * s)
    return [x * min(1.0, i / n, (len(samples) - 1 - i) / n) for i, x in enumerate(samples)]


def _lowpass(samples: list[float], a: float) -> list[float]:
    out, y = [], 0.0
    for x in samples:
        y += a * (x - y)
        out.append(y)
    return out


def smoke_alarm() -> list[float]:
    """The T3 pattern: three half-second beeps near 3 kHz, half a second apart."""
    out = []
    for i in range(int(RATE * 2.6)):
        t = i / RATE
        on = t < 2.5 and (t % 1.0) < 0.5
        out.append(0.35 * math.sin(2 * math.pi * 3100 * t) if on else 0.0)
    return out


def siren(near: bool) -> list[float]:
    """A wail sweeping 650 to 1450 Hz. Far: quiet and muffled under road noise. Near: louder and clearer."""
    rng, phase, out = random.Random(2 if near else 1), 0.0, []
    for i in range(RATE * 3):
        t = i / RATE
        f = 1050 + 400 * math.sin(2 * math.pi * t / 1.6)
        phase += 2 * math.pi * f / RATE
        out.append(math.sin(phase) + 0.15 * (rng.random() * 2 - 1))
    out = _lowpass(out, 0.5 if near else 0.12)
    return [x * (0.4 if near else 0.45) for x in out]


def car_road() -> list[float]:
    """Inside a parked car by a road: road rumble and an engine hum."""
    rng = random.Random(3)
    noise = _lowpass(_lowpass([rng.random() * 2 - 1 for _ in range(RATE * 3)], 0.25), 0.25)
    # the phone band starts near 300 Hz: the rumble and the engine's harmonics must sit above it to be heard
    return [
        0.9 * n + 0.05 * math.sin(2 * math.pi * 330 * i / RATE) + 0.04 * math.sin(2 * math.pi * 440 * i / RATE)
        for i, n in enumerate(noise)
    ]


CLIPS = {
    "smoke_alarm": smoke_alarm,
    "siren_far": lambda: siren(False),
    "siren_near": lambda: siren(True),
    "car_road": car_road,
}


def write(name: str, samples: list[float]) -> Path:
    path = OUT / f"{name}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, x)) * 32767)) for x in _fade(samples)))
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in CLIPS.items():
        p = write(name, make())
        print(f"{p.relative_to(OUT.parents[1])}: {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
