"""Command line interface for the local procedural audio generator."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
import soundfile as sf

from .engine import MUSIC, RATE, SFX, make_music, make_sfx
from .weights import ROOT, check_files


def generate(args):
    target = Path(args.output_dir).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    folder = target / f"audio-{uuid4().hex[:12]}"
    folder.mkdir()
    entries = []
    for seed in range(args.seed, args.seed + args.variations):
        if args.kind == "sfx":
            audio = make_sfx(args.preset, seed, args.duration)
            rate, channels, duration = RATE, 1, args.duration
        else:
            audio, rate = make_music(args.preset, seed, args.bpm, args.bars)
            channels, duration = 2, args.bars * 4 * 60 / args.bpm
        stem = folder / f"seed-{seed}"
        sf.write(stem.with_suffix(".wav"), audio, rate, subtype="PCM_16")
        sf.write(stem.with_suffix(".ogg"), audio, rate, subtype="VORBIS", compression_level=.6)
        entries.append({"seed": seed, "wav": str(stem.with_suffix(".wav")),
                        "ogg": str(stem.with_suffix(".ogg"))})
    manifest = {"generator": "procedural-16bit-v1", "kind": args.kind, "preset": args.preset,
                "seed": args.seed, "variations": entries, "sample_rate": rate,
                "channels": channels, "duration": duration}
    manifest["manifest"] = str(folder / "manifest.json")
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    gen = sub.add_parser("generate")
    gen.add_argument("--kind", choices=("sfx", "music"), default="sfx")
    gen.add_argument("--preset", default="impact")
    gen.add_argument("--seed", type=int, default=0)
    gen.add_argument("--variations", type=int, default=1)
    gen.add_argument("--duration", type=float, default=2)
    gen.add_argument("--bpm", type=int, default=120)
    gen.add_argument("--bars", type=int, default=4)
    gen.add_argument("--output-dir", default="outputs/audio")
    args = parser.parse_args()
    if args.action == "check":
        check_files()
        print("Sintetizador procedural disponível localmente.")
        return 0
    if not 1 <= args.variations <= 16 or args.seed < 0:
        parser.error("Use de 1 a 16 variações e uma seed não negativa.")
    if args.kind == "sfx" and (args.preset not in SFX or not .25 <= args.duration <= 11):
        parser.error("Preset ou duração de efeito inválidos.")
    if args.kind == "music" and (args.preset not in MUSIC or not 60 <= args.bpm <= 180 or not 1 <= args.bars <= 16):
        parser.error("Preset, BPM ou número de compassos inválidos.")
    generate(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
