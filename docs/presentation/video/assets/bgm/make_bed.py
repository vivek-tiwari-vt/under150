# Synthesized music bed: 150 s, 100 bpm, A minor. Deterministic (seeded noise).
import numpy as np
import soundfile as sf
import sys

sr, dur, beat = 44100, 150.0, 0.6
t = np.arange(int(sr * dur)) / sr
rng = np.random.default_rng(150)


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


out = np.zeros_like(t)


def place(sig, at, gain):
    i = int(at * sr)
    n = min(len(sig), len(out) - i)
    if n > 0:
        out[i : i + n] += gain * sig[:n]


def env(n, a, r):
    e = np.ones(n)
    na, nr = int(a * sr), int(r * sr)
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def pad(notes, secs):
    n = int(secs * sr)
    tt = np.arange(n) / sr
    s = np.zeros(n)
    for m in notes:
        for det in (-0.07, 0.07):
            f = hz(m + det)
            s += np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)
    return s / (2 * len(notes)) * env(n, 0.5, 0.9)


def kick():
    n = int(0.28 * sr)
    tt = np.arange(n) / sr
    return np.sin(2 * np.pi * (45 * tt + 60 * (1 - np.exp(-tt * 30)) / 30)) * np.exp(-tt * 14)


def tick():
    n = int(0.05 * sr)
    tt = np.arange(n) / sr
    return rng.standard_normal(n) * np.exp(-tt * 90) * 0.5 + np.sin(2 * np.pi * 2200 * tt) * np.exp(-tt * 120)


def pluck(m, secs=0.5):
    n = int(secs * sr)
    tt = np.arange(n) / sr
    f = hz(m)
    return (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 7)


bar = 4 * beat
K, T = kick(), tick()
# A: 0-90 s, dark: A minor drone, clock tick every beat, kick on 1
for b in range(int(90 / bar)):
    at = b * bar
    place(pad([45, 52, 57] if b % 4 < 2 else [41, 48, 57], bar + 0.8), at, 0.5)
    place(K, at, 0.55)
    for q in range(4):
        place(T, at + q * beat, 0.16)
# B: 90-139 s, brighter: Am F C G, four on the floor, arpeggio
prog = [[57, 60, 64], [53, 57, 60], [48, 55, 64], [55, 59, 62]]
for b in range(int(49.2 / bar) + 1):
    at = 90 + b * bar
    ch = prog[b % 4]
    if at >= 139:
        break
    place(pad([c - 12 for c in ch] + ch, bar + 0.8), at, 0.55)
    for q in range(4):
        place(K, at + q * beat, 0.6)
        place(T, at + q * beat + beat / 2, 0.12)
    arp = ch + [ch[0] + 12]
    for e in range(8):
        place(pluck(arp[e % 4] + 12), at + e * beat / 2, 0.16)
# End: 139-150, held A major-less open fifth, fade
place(pad([45, 52, 57, 64], 11.0), 139, 0.6)
place(K, 139, 0.7)
# Level automation: full in the open, low under the call, medium under narration
pts = [(0, 1.0), (5.6, 1.0), (6.4, 0.28), (59.4, 0.28), (60.2, 0.8), (89.5, 0.8), (90, 0.95), (146, 0.9), (150, 0.0)]
out *= np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
out = np.tanh(out * 1.4)
out *= 0.7 / np.abs(out).max()
sf.write(sys.argv[1], np.stack([out, out], 1), sr)
