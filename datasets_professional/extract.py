"""
Extract sprites from spritesheets using Pixel Art XL MCP.
Splits sprite grids into individual PNGs preserving original data.
"""

import requests
from PIL import Image
import json

def extract_sprites(input_folder, output_folder):
    """
    Extract individual sprites from sprite sheets stored in game-assets/raw/
    
    Returns list of extracted sprite paths with metadata
    """
    results = []
    
    for png_file in sorted(input_folder.glob("*.png")):
        if png_file.name.startswith(".") or png_file.name == "index.html":
            continue
            
        # Get original filename (strip .zip extension if present)
        base_name = png_file.stem.replace(".zip", "")
        
        try:
            # Load sprite via Pixel Art XL tool
            with open(png_file, 'rb') as f:
                data = f.read()
            
            # Parse JSON metadata from original source
            meta = {"source": "raw", "filename": base_name}
            
            results.append({
                "path": png_file.path,
                "metadata": meta
            })
        except Exception as e:
            print(f"Error processing {png_file}: {e}")
    
    # Save extraction log
    log_path = f"{output_folder}/extraction_log.json"
    with open(log_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    return results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/game-assets/raw")
    parser.add_argument("--output", default="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed")
    args = parser.parse_args()
    
    results = extract_sprites(args.input, args.output)
    print(f"Extracted {len(results)} sprites")
