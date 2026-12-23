"""Render four short, low-volume, original PCM chimes for offline playback."""

from math import exp, sin, tau
from pathlib import Path
import struct
import wave

RATE = 24000
NOTES = {
    "start": (523, 784),
    "pause": (587, 440),
    "resume": (659, 880),
    "stop": (523, 659, 784, 1047),
}


def tone(t):
    return 0 if t < 0 else min(t / 0.007, 1) * exp(-24 * t)


def render(notes):
    samples = bytearray()
    for i in range(int(RATE * (0.085 * (len(notes) - 1) + 0.29))):
        sample = 0
        for j, hz in enumerate(notes):
            t = i / RATE - 0.085 * j
            sample += tone(t) * sin(tau * hz * t)
        samples.extend(struct.pack("<h", int(6500 * sample)))
    return samples


if __name__ == "__main__":
    assets = Path(__file__).resolve().parents[1] / "src" / "assets"
    for name, notes in NOTES.items():
        with wave.open(str(assets / f"{name}.wav"), "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(render(notes))
