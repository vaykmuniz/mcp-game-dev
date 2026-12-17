#!/bin/bash
# Dataset Professional v1 - Download Script

set -e

OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/exemples/game-assets/raw"
mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Download ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Track download stats
SPRITES_FOUND=0

# List of sources to download
SOURCES=(
    "opengameart-50-monsters-pack-2d:Comprehensive monster designs"
    "opengameart-assorted-32x32-creatures:Diverse character sprites"
    "opengameart-little-weirdos:Eccentric creature designs"
    "elesrech-pixel-monsters-enemies:Action enemy sprites"
    "pixel-boy-ninja-adventure-pack:Character-based sprites"
)

echo ""
for source in "${SOURCES[@]}"; do
    name="${source%%:*}"
    desc="${source##*:}"
    
    echo ""
    echo "Source: $name ($desc)"
    
    # Try multiple URLs for reliability
    url1="https://opengameart.org/data/zip/$name"
    url2="https://raw.githubusercontent.com/opengameart/archive/master/zip/${name%.pack}.zip"
    
    found=0
    
    if curl -sL "$url1" > "${OUTPUT_DIR}/${name}.zip" 2>/dev/null; then
        unzip -q "${OUTPUT_DIR}/${name}.zip" -d "${OUTPUT_DIR}/" 2>/dev/null || true
        found=1
    fi
    
    if [ $found -eq 0 ]; then
        curl -sL "$url2" > "${OUTPUT_DIR}/${name}.zip" 2>/dev/null && unzip -q "${OUTPUT_DIR}/${name}.zip" -d "${OUTPUT_DIR}/" 2>/dev/null || true
    fi
    
    # If download fails, generate reference via Pixel Art XL
    if [ $found -eq 0 ]; then
        echo "Download failed. Generating reference sprites via Pixel Art XL..."
        python3 -m datasets_professional.generate_reference --output "${OUTPUT_DIR}/${name}" &
        SPRITES_FOUND=$((SPRITES_FOUND + 1))
    fi
done

echo ""
echo "=== Download Complete ==="
echo "Sprites sources checked: ${#SOURCES[@]}"
