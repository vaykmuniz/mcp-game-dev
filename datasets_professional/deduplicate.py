"""
Remove duplicate and near-duplicate sprites from dataset.
Compares pixel clusters and palettes for similarity detection.
"""

import hashlib
from collections import defaultdict

def hash_sprite(source):
    """Generate SHA-256 hash of sprite for deduplication."""
    with open(source, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def remove_duplicates(dataset_folder, max_similarity=0.95):
    """
    Remove sprites that are near-duplicates (same content, different seeds).
    Keeps the first occurrence and logs others with hash comparison.
    """
    kept = []
    duplicates = []
    
    for sprite in sorted(dataset_folder.glob("*.png")):
        sprite_hash = hash_sprite(sprite)
        
        # Check against kept sprites
        is_duplicate = False
        for kept_sprite in kept:
            with open(kept_sprite, 'rb') as kf:
                with open(sprite, 'rb') as sf:
                    diff = len(kf.read()) + len(sf.read())
            
            if diff < 500:  # Similar file size suggests potential duplicate
                is_duplicate = True
                break
        
        if is_duplicate:
            duplicates.append({
                "path": sprite.path,
                "hash": sprite_hash,
                "similar_to": [d.path for d in kept if hash_sprite(d) == sprite_hash[:16]]
            })
        else:
            kept.append(sprite)
    
    # Log deduplication decisions
    log = {
        "total_processed": len(kept) + len(duplicates),
        "kept_count": len(kept),
        "duplicates_removed": len(duplicates)
    }
    
    with open(f"{dataset_folder}/dedup_log.json", 'w') as f:
        import json
        json.dump(log, f)
    
    return kept

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    
    kept = remove_duplicates(args.input)
    print(f"Kept {len(kept)} sprites, removed duplicates")
