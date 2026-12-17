#!/bin/bash
# Dataset Professional v1 - Deduplicate Script

set -e

INPUT_DIR="${1:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed}"
OUTPUT_DIR="${2:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/categorized}"
mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Deduplicate ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Use Python to find and remove duplicates
python3 -m datasets_professional.deduplicate --input "$INPUT_DIR"

# Move deduplicated sprites to categorized folder with tags
cp /home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed/*.png \
   /home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/categorized/

echo ""
echo "=== Deduplication Complete ==="
ls /home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/preprocessed/*.png 2>/dev/null | wc -l | xargs echo "Sprites in categorized folder:"
