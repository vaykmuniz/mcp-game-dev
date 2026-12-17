"""
Pixel Art XL Professional Dataset v1

Pipeline para curadoria, avaliação e treinamento de sprites profissional.
Baseado em fundamentos artísticos de Saint11, Pixel Joint e Lospec.
"""

__version__ = "1.0.0"

from .extract import extract_sprites
from .normalize import normalize_sprite
from .deduplicate import remove_duplicates
from .captions import generate_artistic_caption
from .review import score_artistic_foundation
from .validate import validate_sprite_quality
from .lora import train_lora, benchmark_comparison
from .export_json import export_dataset

__all__ = [
    "extract_sprites", 
    "normalize_sprite",
    "remove_duplicates",
    "generate_artistic_caption",
    "score_artistic_foundation",
    "validate_sprite_quality",
    "train_lora",
    "benchmark_comparison",
    "export_dataset"
]
