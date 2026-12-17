"""Load reusable project settings."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .weights import ROOT


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    palette: str | list[str] | None = None
    width: Annotated[int, Field(ge=1, le=256)] = 64
    height: Annotated[int, Field(ge=1, le=256)] = 64
    perspective: str = ""
    lighting: str = ""
    proportions: str = ""
    reference_images: list[str] = Field(default_factory=list, max_length=4)
    prompt: str = (
        "single isolated pixel art game sprite, centered, entire silhouette visible, "
        "clear bold pixel clusters, flat solid white background"
    )
    negative_prompt: str = (
        "photograph, 3d render, blur, smooth vector art, gradients, noise, text, watermark, "
        "multiple subjects, busy scenery, floor, cast shadow, cropped"
    )
    lora_strength: float = Field(default=1.1, ge=0, le=2)
    reference_strength: float = Field(default=0.5, gt=0, le=1)
    seeds: list[Annotated[int, Field(ge=0, lt=2**53)]] = Field(default_factory=list)


def load_profile(name: str | None) -> Profile:
    if name is None:
        return Profile()
    if not name.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Supply a profile name from examples/profiles/ without the .json suffix.")
    return Profile.model_validate_json((ROOT / "examples" / "profiles" / f"{name}.json").read_text())
