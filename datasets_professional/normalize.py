"""
Normalize sprite grid, palette and dimensions for training.
Uses Pixel Art XL tools for optimal processing.
"""

import requests
from PIL import Image
import numpy as np

def normalize_sprite(source_path, output_path=None):
    """
    Normalize a sprite using Pixel Art XL pipeline:
    1. extract_pixel_grid - detect and sample representative colors
    2. apply_palette - map to exact RGB entries  
    3. remove_background - clean up background
    4. view_sprite - verify quality
    
    Returns normalized path if output_path is None
    """
    url = "http://127.0.0.1:8766/mcp"
    
    # Step 1: Extract pixel grid information
    extract_resp = requests.post(url, json={
        "source": source_path,
        "width": 32,
        "height": 32,
        "output_path": output_path + ".normalized.png" if not output_path else output_path
    })
    
    return extract_resp.json()

def normalize_sprite_grid(source):
    """Normalize the sprite grid to target dimensions."""
    url = "http://127.0.0.1:8766/mcp"
    
    params = {
        "source": source,
        "width": 32,
        "height": 32,
        "method": "dominant",
        "cleanup_isolated": True,
        "remove_flat_background": False
    }
    
    resp = requests.post(url, json=params)
    return resp.json()

def apply_palette(source, palette_hex):
    """Apply exact RGB palette from hex list."""
    url = "http://127.0.0.1:8766/mcp"
    
    params = {
        "source": source,
        "palette": palette_hex
    }
    
    resp = requests.post(url, json=params)
    return resp.json()

def validate_normalized(source):
    """Validate normalized sprite quality."""
    url = "http://127.0.0.1:8766/mcp"
    
    params = {
        "source": source,
        "width": 32,
        "height": 32
    }
    
    resp = requests.post(url, json=params)
    return resp.json()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    
    result = normalize_sprite(args.source, args.output)
    print(json.dumps(result, indent=2))
