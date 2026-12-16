"""Seeded procedural synthesis for retro game audio."""
import numpy as np
from scipy.signal import butter, sosfilt

RATE = 32000
SFX = ("laser", "pickup", "jump", "impact", "explosion")
MUSIC = ("adventure", "battle", "dungeon")


def _envelope(count, attack, release):
    env = np.ones(count)
    a, r = min(round(attack * RATE), count), min(round(release * RATE), count)
    if a:
        env[:a] = np.linspace(0, 1, a)
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    return env


def make_sfx(preset, seed, duration):
    if preset not in SFX:
        raise ValueError(f"Preset de efeito inválido: {preset}")
    rng = np.random.default_rng(seed)
    count = round(duration * RATE)
    t = np.arange(count) / RATE
    noise = rng.uniform(-1, 1, count)
    sweep = np.linspace(1, 0.25, count)
    if preset in ("impact", "explosion"):
        sound = noise * np.exp(-t * (5 if preset == "explosion" else 16))
        if preset == "explosion":
            sound += .55 * np.sin(2 * np.pi * (75 - 45 * t) * t) * np.exp(-t * 3)
    else:
        start, end = {"laser": (900, 180), "pickup": (520, 1250), "jump": (240, 680)}[preset]
        freq = np.linspace(start, end, count)
        phase = 2 * np.pi * np.cumsum(freq) / RATE
        sound = np.sign(np.sin(phase)) * np.exp(-t * 3.2)
        if preset == "pickup":
            sound += .35 * np.sin(phase * 2) * np.exp(-t * 4)
    sound *= _envelope(count, .003, min(.04, duration / 5))
    peak = np.max(np.abs(sound))
    return np.clip(sound * (.85 / max(peak, 1e-8)), -1, 1)


def make_music(preset, seed, bpm, bars):
    if preset not in MUSIC:
        raise ValueError(f"Preset musical inválido: {preset}")
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    steps = bars * 16
    length = bars * 4 * beat
    count = round(length * RATE)
    sound = np.zeros(count)
    scales = {"adventure": [0, 2, 4, 7, 9], "battle": [0, 3, 5, 7, 10], "dungeon": [0, 2, 3, 7, 8]}
    scale = scales[preset]
    root = {"adventure": 55, "battle": 48, "dungeon": 43}[preset]
    melody = [root + 12 + scale[int(rng.integers(len(scale)))] for _ in range(steps)]
    for i in range(steps):
        start = round(i * length / steps * RATE)
        end = round((i + 1) * length / steps * RATE)
        n = end - start
        t = np.arange(n) / RATE
        env = _envelope(n, .004, min(.045, n / RATE / 4))
        f = 440 * 2 ** ((melody[i] - 69) / 12)
        note = np.sign(np.sin(2 * np.pi * f * t)) * .17
        beat_index = i % 16
        bass_freq = 440 * 2 ** ((root - 12 + scale[(i // 4) % len(scale)] - 69) / 12)
        bass = np.sin(2 * np.pi * bass_freq * t) * .22
        sound[start:end] += (note + bass) * env
        if i % 4 == 0:
            kick = np.sin(2 * np.pi * (90 - 40 * t) * t) * np.exp(-t * 20)
            sound[start:end] += kick * .24
        if i % 8 == 4 and preset == "battle":
            sound[start:end] += rng.uniform(-1, 1, n) * env * .06
    sound = np.tile(sound, (2, 1)).T
    sound[:, 1] *= .92
    peak = np.max(np.abs(sound))
    return np.clip(sound * (.8 / max(peak, 1e-8)), -1, 1), RATE
