"""Compatibility helpers for the local audio synthesizer."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "pixel-art-workspace/procedural-16bit"
SPECS = {MODEL: ("local-v1", ())}


def check_files():
    return None
