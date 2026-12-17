"""
Export final dataset as structured JSON for API use.
Organizes sprites by category, score and validation status.
"""

import json
from collections import defaultdict

def export_dataset(dataset_folder, output_path):
    """
    Export curated dataset to structured JSON format:
    
    Structure:
    {
        "dataset": "pixel-art-professional-v1",
        "metadata": {...},
        "sprites": [
            {
                "id": <hash>,
                "path": ...,
                "category": <approved/review/rejected>,
                "scores": {...},
                "validation": {...}
            }
        ],
        "summary": {...}
    }
    """
    
    # Load categorized sprites
    sprites = []
    approved = []
    review = [] 
    rejected = []
    
    for sprite in dataset_folder.glob("*.approved"):
        scores_path = f"{dataset_folder}/{sprite.stem}_scores.json"
        
        with open(sprite, 'rb') as sf:
            data = json.load(sf)
        
        sprites.append({
            "id": sprite.name.replace(".png", ""),
            "path": sprite.path,
            "category": "approved",
            "scores": {
                "silhouette": data.get("scores", {}).get("silhouette", 0),
                "volume": data.get("scores", {}).get("volume", 0),
                "lighting": data.get("scores", {}).get("lighting", 0),
                "pixel_clusters": data.get("scores", {}).get("pixel_clusters", 0),
                "palette": data.get("scores", {}).get("palette", 0),
                "edges": data.get("scores", {}).get("edges", 0),
                "materials": data.get("scores", {}).get("materials", 0)
            },
            "validation": {
                "status": "pass" if sprite.name.endswith(".approved") else "fail"
            }
        })
    
    # Add validation status to rejected/review sprites
    for sprite in dataset_folder.glob("*.rejected"):
        scores_path = f"{dataset_folder}/{sprite.stem}_scores.json"
        with open(sprite, 'rb') as sf:
            data = json.load(sf)
        
        sprites.append({
            "id": sprite.name.replace(".png", ""),
            "path": sprite.path, 
            "category": "rejected",
            "scores": {k: v for k, v in data.get("scores", {}).items()},
            "validation": {"status": "fail"}
        })
    
    dataset = {
        "name": "pixel-art-professional-v1",
        "version": "1.0.0",
        "dataset_folder": str(dataset_folder),
        "total_sprites": len(sprites),
        "approved_count": len([s for s in sprites if s["category"] == "approved"]),
        "review_count": len([s for s in sprites if s["category"] == "review"]),
        "rejected_count": len([s for s in sprites if s["category"] == "rejected"]),
        "metadata": {
            "source_sources": [
                "opengameart.org/content/50-monsters-pack-2d",
                "opengameart.org/content/assorted-32x32-creatures",
                "opengameart.org/content/little-weirdos",
                "elesrech.itch.io/pixel-monsters-enemies-asset-pack",
                "pixel-boy.itch.io/ninja-adventure-asset-pack"
            ],
            "curated_by": "Neuronio/Projects",
            "license_check": "Required for each pack before import"
        },
        "sprites": sprites
    }
    
    # Save dataset
    with open(output_path, 'w') as f:
        json.dump(dataset, f, indent=2)
    
    print(f"Dataset exported: {output_path}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="dataset-professional")
    parser.add_argument("--output", default="outputs/datasets/pixel-art-professional-v1.json")
    args = parser.parse_args()
    
    export_dataset(args.input, args.output)
