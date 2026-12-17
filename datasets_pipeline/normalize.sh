#!/bin/bash
# Dataset Professional v1 - Normalize Script

set -e

INPUT_DIR="${1:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/exemples/game-assets/raw}"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed"
mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Normalize ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Use Python to process all sprites through normalization pipeline
python3 -m datasets_professional.normalize --input "$INPUT_DIR" --output "$OUTPUT_DIR"

# Process each sprite individually
for png in "$INPUT_DIR"/*.png; do
    if [ -f "$png" ]; then
        base=$(basename "$png")
        output="${OUTPUT_DIR}/${base}.normalized.png"
        python3 -m datasets_professional.normalize --source "$png" --output "$output"
    fi
done

echo ""
echo "=== Normalization Complete ==="
ls "${OUTPUT_DIR}"/*.png 2>/dev/null | wc -l | xargs echo "Sprites normalized:"
