"""Apply the selected audio preset and export Godot-compatible files."""
from dataclasses import dataclass
from math import gcd

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt
import soundfile as sf


@dataclass(frozen=True)
class Preset:
    prompt_suffix: str = ""
    sample_rate: int | None = None


PRESETS = {
    "clean": Preset(),
    "snes-sfx": Preset(),
}


def export(audio, rate, duration, preset, target):
    if audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError("A inferência retornou áudio vazio ou valores não finitos.")
    profile = PRESETS[preset]
    if profile.sample_rate is not None:
        audio = audio.mean(axis=1, keepdims=True)
        lowpass = butter(4, 10500, fs=rate, output="sos")
        audio = sosfilt(lowpass, audio, axis=0)
        divisor = gcd(rate, profile.sample_rate)
        audio = resample_poly(audio, profile.sample_rate // divisor, rate // divisor, axis=0)
        rate = profile.sample_rate

    # The decoder works in whole latent frames. Crop or pad to the requested sample count.
    frames = round(duration * rate)
    audio = audio[:frames]
    if len(audio) < frames:
        audio = np.pad(audio, ((0, frames - len(audio)), (0, 0)))
    if preset == "snes-sfx":
        fade_in = round(0.002 * rate)
        fade_out = round(0.015 * rate)
        audio[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
        audio[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    peak = np.max(np.abs(audio))
    if peak < 1e-6:
        raise ValueError("A inferência retornou áudio silencioso.")
    if preset == "snes-sfx" or peak > 0.85:
        audio = audio * (0.85 / peak)

    wav = target.with_suffix(".wav")
    ogg = target.with_suffix(".ogg")
    sf.write(wav, audio, rate, subtype="PCM_16")
    sf.write(ogg, audio, rate, subtype="VORBIS", compression_level=0.6)
    return wav, ogg


def validate(wav, ogg, duration, rate, channels):
    for path, container, codec in ((wav, "WAV", "PCM_16"), (ogg, "OGG", "VORBIS")):
        info = sf.info(path)
        audio, _ = sf.read(path, always_2d=True)
        if (info.format, info.subtype, info.samplerate, info.channels) != (container, codec, rate, channels):
            raise ValueError(f"Formato inesperado em {path}.")
        if len(audio) != round(duration * rate):
            raise ValueError(f"Duração inesperada em {path}.")
        if not np.isfinite(audio).all() or not 1e-5 < np.max(np.abs(audio)) < 1:
            raise ValueError(f"Sinal inválido em {path}.")
