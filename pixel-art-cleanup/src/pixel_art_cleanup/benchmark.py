"""Benchmark the upstream ai2pixelart classical cleaner on project PNGs."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw
from ai2pixelart.pipeline import clean

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"outputs"/"pixel-art-cleanup"

def main():
    picks=[]; seen=set()
    for folder in (ROOT/"exemples"/"game-assets",ROOT/"outputs"):
        for p in folder.rglob("*.png"):
            if "pixel-art-cleanup" in p.parts or "validation" in p.parts: continue
            try:
                with Image.open(p) as im:
                    key=(im.size,im.mode)
                    if key not in seen and im.width*im.height<=100_000:
                        picks.append(p); seen.add(key)
                if len(picks)>=6: break
            except Exception: pass
        if len(picks)>=6: break
    rows=[]
    for idx,srcpath in enumerate(picks):
        source=np.asarray(Image.open(srcpath).convert("RGBA"),dtype=np.uint8); rgb=source[:,:,:3]
        dest=OUT/f"asset-{idx+1:02d}"; dest.mkdir(parents=True,exist_ok=True)
        variants=[("simple-default",{}),("fine-detail",{"granularity":1.5,"denoise":False,"smooth":False}),("coarser",{"granularity":0.75})]
        tiles=[Image.fromarray(source)]; results=[]
        for name,params in variants:
            result=clean(rgb,**params); out=result.image
            alpha=Image.fromarray(source[:,:,3]).resize((out.shape[1],out.shape[0]),Image.Resampling.NEAREST)
            rgba=np.dstack((out,np.asarray(alpha))); path=dest/f"{name}.png"; Image.fromarray(rgba).save(path); tiles.append(Image.fromarray(rgba))
            results.append({"variant":name,"path":str(path.relative_to(ROOT)),"dimensions":[int(out.shape[1]),int(out.shape[0])],"palette_size":int(len(result.palette)),"grid_detected":result.grid is not None})
        scale=max(1,min(10,640//max(source.shape[:2]))); size=(source.shape[1]*scale,source.shape[0]*scale)
        sheet=Image.new("RGBA",(size[0]*4,size[1]+24),(28,28,28,255)); draw=ImageDraw.Draw(sheet)
        for i,(tile,label) in enumerate(zip(tiles,["original"]+[v[0] for v in variants])):
            enlarged=tile.resize(size,Image.Resampling.NEAREST); sheet.alpha_composite(enlarged,(i*size[0],24)); draw.text((i*size[0]+4,5),label,fill="white")
        gallery=dest/"comparison.png"; sheet.save(gallery)
        rows.append({"source":str(srcpath.relative_to(ROOT)),"source_dimensions":[int(rgb.shape[1]),int(rgb.shape[0])],"gallery":str(gallery.relative_to(ROOT)),"variants":results})
    OUT.mkdir(parents=True,exist_ok=True)
    report={"backend":"ai2pixelart classical Simple; upstream grid detection and palette cleanup","source_count":len(rows),"assets":rows}
    (OUT/"benchmark.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (OUT/"README.md").write_text("# ai2pixelart benchmark\n\nFontes preservadas. Cada galeria compara o original com variantes da pipeline clássica upstream em nearest-neighbor. Métricas de resolução, paleta e detecção de grid em `benchmark.json`.\n",encoding="utf-8")
    print(json.dumps({"report":str((OUT/"benchmark.json").relative_to(ROOT)),"assets":len(rows)},indent=2))

if __name__=="__main__": main()
