#!/bin/bash
# Dataset Professional v1 - Caption Generation Script

set -e

INPUT_DIR="${1:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/categorized}"
OUTPUT_DIR="${2:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/captions}"
mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Caption Generation ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Generate captions for all sprites in categorized folder
python3 -m datasets_professional.captions \
   --input "$INPUT_DIR" \
   --output "$OUTPUT_DIR/sprite_captions.json"

echo ""
echo "=== Caption Generation Complete ==="
ls "$OUTPUT_DIR/" 2>/dev/null | wc -l | xargs echo "Caption files generated:"
