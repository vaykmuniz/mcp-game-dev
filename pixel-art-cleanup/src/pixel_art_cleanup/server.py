"""FastMCP adapter for the upstream ai2pixelart classical pipeline."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from PIL import Image
from mcp.server.fastmcp import FastMCP
from ai2pixelart.pipeline import clean
from ai2pixelart.grid import estimate_grid
from ai2pixelart.palette import extract_palette

mcp=FastMCP("pixel-art-cleanup",host="127.0.0.1",port=8768,streamable_http_path="/mcp")

def _load(path: str):
    p=Path(path).expanduser().resolve()
    if not p.is_file() or p.suffix.lower()!=".png": raise ValueError("image_path must refer to an existing PNG")
    rgba=np.asarray(Image.open(p).convert("RGBA"),dtype=np.uint8)
    return p,rgba,rgba[:,:,:3]

def _save(path: str, rgb: np.ndarray, alpha: np.ndarray):
    p=Path(path).expanduser().resolve()
    if p.suffix.lower()!=".png": raise ValueError("output_path must end in .png")
    p.parent.mkdir(parents=True,exist_ok=True)
    # ai2pixelart currently operates on RGB and may infer a new grid resolution.
    # Resample alpha with BOX on downscale so tiny transparent regions contribute
    # to their destination cell instead of silently disappearing.
    resample=Image.Resampling.BOX if rgb.shape[1] <= alpha.shape[1] and rgb.shape[0] <= alpha.shape[0] else Image.Resampling.NEAREST
    a=Image.fromarray(alpha).resize((rgb.shape[1],rgb.shape[0]),resample)
    Image.fromarray(np.dstack((rgb,np.asarray(a))),"RGBA").save(p)
    return str(p)

def _run(path, output, *, max_colors=None, palette=None, pitch=None, granularity=1.0,
         merge_de=3.0, denoise=True, smooth=True, consensus=False):
    p,rgba,rgb=_load(path)
    pal=None
    if palette:
        from ai2pixelart.palettefile import load_palette_spec
        pal=load_palette_spec(palette)
    pitch_pair=(pitch,pitch) if pitch else None
    result=clean(rgb,merge_de=merge_de,max_colors=max_colors,palette=pal,pitch=pitch_pair,
                 granularity=granularity,denoise=denoise,smooth=smooth,consensus=consensus)
    out=_save(output,result.image,rgba[:,:,3])
    return {"input":str(p),"output":out,"method":"ai2pixelart classical Simple","input_resolution":[int(rgb.shape[1]),int(rgb.shape[0])],
            "output_resolution":[int(result.image.shape[1]),int(result.image.shape[0])],"palette_size":int(len(result.palette)),
            "grid":None if result.grid is None else {"pitch_x":round(float(result.grid.x.pitch),3),"pitch_y":round(float(result.grid.y.pitch),3),"score_x":round(float(result.grid.x.score),3),"score_y":round(float(result.grid.y.score),3)}}

@mcp.tool()
def analyze_pixel_clusters(image_path: str) -> str:
    """Inspect an image using ai2pixelart grid detection and palette extraction."""
    p,rgba,rgb=_load(image_path); grid=estimate_grid(rgb)
    palette=extract_palette(rgb)
    return json.dumps({"image":str(p),"width":int(rgb.shape[1]),"height":int(rgb.shape[0]),"alpha_pixels":int(np.count_nonzero(rgba[:,:,3]<255)),
      "palette_size":int(len(palette)),"palette_rgb":np.asarray(palette).tolist(),"detected_grid":None if grid is None else {"pitch_x":float(grid.x.pitch),"pitch_y":float(grid.y.pitch),"score_x":float(grid.x.score),"score_y":float(grid.y.score)}})

@mcp.tool()
def cleanup_pixel_art(image_path: str, output_path: str, max_colors: int=0, pitch: float=0.0, granularity: float=1.0,
                      merge_de: float=3.0, denoise: bool=True, smooth: bool=True, consensus: bool=False,
                      palette: str="") -> str:
    """Run upstream ai2pixelart's classical, CPU-only grid and palette cleanup."""
    return json.dumps(_run(image_path,output_path,max_colors=max_colors or None,palette=palette or None,pitch=pitch or None,
      granularity=granularity,merge_de=merge_de,denoise=denoise,smooth=smooth,consensus=consensus))

@mcp.tool()
def compare_cleanup_variants(image_path: str, output_dir: str) -> str:
    """Generate three ai2pixelart parameter variants with nearest-neighbor comparison gallery."""
    from PIL import ImageDraw
    p,rgba,rgb=_load(image_path); root=Path(output_dir).expanduser().resolve(); root.mkdir(parents=True,exist_ok=True)
    configs=[("detail",1.5,False), ("default",1.0,True), ("smooth",1.0,True)]
    rows=[]; images=[Image.fromarray(rgba,"RGBA")]
    for name,gran,smooth in configs:
        out=_run(str(p),str(root/f"{name}.png"),granularity=gran,smooth=smooth,denoise=(name!="detail"))
        rows.append({"variant":name,**out}); images.append(Image.open(out["output"]).convert("RGBA"))
    scale=max(1,min(10,640//max(rgb.shape[:2]))); sz=(rgb.shape[1]*scale,rgb.shape[0]*scale)
    sheet=Image.new("RGBA",(sz[0]*len(images),sz[1]+24),(30,30,30,255)); draw=ImageDraw.Draw(sheet)
    for i,(im,label) in enumerate(zip(images,["original"]+[c[0] for c in configs])):
        sheet.alpha_composite(im.resize(sz,Image.Resampling.NEAREST),(i*sz[0],24)); draw.text((i*sz[0]+4,5),label,fill="white")
    gallery=root/"comparison.png"; sheet.save(gallery)
    return json.dumps({"gallery":str(gallery),"variants":rows,"preview_scale":scale})

def main(): mcp.run(transport="streamable-http")
if __name__=="__main__": main()
