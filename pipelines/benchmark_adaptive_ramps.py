"""Compare spatially clustered Adaptive Ramps on archived PNGs; no inference."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pixel_art_xl.artistic_finish import PROFILES, _background_mask, analyze_result, finish_sprite

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "adaptive-color-ramps-spatial"
SOURCES = (
    "exemples/game-assets/neuronio-game/minions/coragem.png",
    "exemples/game-assets/neuronio-game/minions/sabedoria.png",
    "exemples/game-assets/neuronio-game/enemy/ansiedade.png",
    "exemples/game-assets/neuronio-game/enemy/bat.png",
    "exemples/game-assets/neuronio-game/boss/ego.png",
)


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    records=[]
    for relative in SOURCES:
        source=ROOT/relative
        with Image.open(source) as original:
            original=original.convert("RGBA")
            for profile,spec in PROFILES.items():
                budget=spec["budget"]
                result,metrics=finish_sprite(original,64,64,budget,2,True,profile=profile,return_metrics=True)
                path=OUT/"sprites"/source.stem/f"{profile}.png"
                path.parent.mkdir(parents=True,exist_ok=True); result.save(path)
                record={"source":relative,"source_sha256":digest(source),"profile":profile,
                        "budget":budget,"output":str(path.relative_to(ROOT)),**metrics}
                if source.stem == "coragem":
                    before=np.asarray(original.resize((64,64),Image.Resampling.NEAREST).convert("RGBA"))
                    after=np.asarray(result)
                    magenta=lambda p: (p[...,0]>p[...,1]*1.35)&(p[...,2]>p[...,1]*1.25)&(p[...,0]>100)&(p[...,3]>=128)
                    record["magenta_diagnostic"]={"source_magenta_opaque_pixels":int(magenta(before).sum()),
                        "result_magenta_opaque_pixels":int(magenta(after).sum()),
                        "source_transparent_magenta_pixels_excluded":int((magenta(before)&(before[...,3]<128)).sum())}
                records.append(record)
            # Side-by-side native and 8x nearest galleries, one row per profile.
            for scale,suffix in ((1,"native"),(8,"8x-nearest")):
                cell=64*scale; label_h=20*scale; margin=5*scale
                sheet=Image.new("RGBA",(3*cell+4*margin,3*(cell+label_h)+4*margin),"#47474a")
                draw=ImageDraw.Draw(sheet)
                for row,profile in enumerate(PROFILES):
                    image=Image.open(OUT/"sprites"/source.stem/f"{profile}.png").convert("RGBA")
                    image=image.resize((cell,cell),Image.Resampling.NEAREST)
                    x=margin; y=margin+row*(cell+label_h+margin)
                    draw.text((x,y),f"{profile} · {PROFILES[profile]['budget']} colors",fill="white")
                    tile=Image.new("RGBA",(cell,cell),"#777777"); tile.alpha_composite(image)
                    sheet.alpha_composite(tile,(x,y+label_h))
                gallery=OUT/"galleries"/f"{source.stem}-{suffix}.png"
                gallery.parent.mkdir(parents=True,exist_ok=True); sheet.save(gallery)
    report={"purpose":"archived assets only; no model inference",
            "resolution":"64x64","profiles":PROFILES,
            "steps":["connected-border background removal and alpha decontamination",
                     "opaque-only OKLab ramp extraction","4-connected spatial pixel clustering"],
            "sources":[{"path":p,"sha256":digest(ROOT/p)} for p in SOURCES],
            "records":records,
            "reference_base":"exemples/game-assets/neuronio-game; five existing sprites from the game collection",
            "aesthetic_validation":"pending human review; palette caps alone are insufficient"}
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"output":str(OUT.relative_to(ROOT)),"variants":len(records),
                      "galleries":len(SOURCES)*2},indent=2))


if __name__=="__main__": main()
