#!/bin/bash
# Dataset Professional v1 - Extract Script
# Separates sprites from spritesheets and saves as individual PNGs

set -e

INPUT_DIR="${1:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/exemples/game-assets/raw}"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed"
mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Extract ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Use Pixel Art XL to extract sprites from spritesheets
python3 -m datasets_professional.extract_sprites --input "$INPUT_DIR" --output "$OUTPUT_DIR"

echo ""
echo "=== Extraction Complete ==="
ls -la "$OUTPUT_DIR/" | grep -E "\.(png|json)$" | wc -l | xargs echo "Sprites extracted:"

