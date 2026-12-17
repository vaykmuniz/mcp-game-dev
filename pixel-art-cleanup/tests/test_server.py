import numpy as np
from PIL import Image
from pixel_art_cleanup.server import _run, _load, mcp

def test_server_identity_and_registered_tools():
    assert mcp.name == "pixel-art-cleanup"
    assert {"analyze_pixel_clusters","cleanup_pixel_art","compare_cleanup_variants"} <= set(mcp._tool_manager._tools)

def test_upstream_cleanup_roundtrip_with_alpha(tmp_path):
    image=np.zeros((24,24,4),dtype=np.uint8); image[:,:,:3]=[30,40,80]; image[:,:,3]=255
    image[4:20,4:20,:3]=[180,90,40]; image[0,0,3]=0
    src=tmp_path/"in.png"; dst=tmp_path/"out.png"; Image.fromarray(image).save(src)
    result=_run(str(src),str(dst),pitch=4)
    out=np.asarray(Image.open(dst).convert("RGBA"))
    assert result["method"]=="ai2pixelart classical Simple"
    assert out.shape[:2]==tuple(result["output_resolution"][::-1])
    assert out[:,:,3].min()<255
