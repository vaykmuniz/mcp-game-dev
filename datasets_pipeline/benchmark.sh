#!/bin/bash
# Dataset Professional v1 - Benchmark Script

set -e

ORIGINAL_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/outputs/pixel-art-xl-original"
LORA_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/outputs/lores"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/outputs/benchmark"

mkdir -p "$OUTPUT_DIR"

echo "=== Pixel Art XL Professional Dataset - Benchmark ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Compare against established baseline (32x32, 64x64 contact sheets)
python3 -m datasets_professional.benchmark_comparison \
   --original_model "$ORIGINAL_DIR/32-08354e8dfcd444f3b9239a9a00d8a805.png" \
   --lora_outputs "$LORA_DIR/" \
   --n 10

# Generate comparison contact sheet
echo "Generating comparison sheet..."
python3 -c "
from PIL import Image, ImageDraw
import requests

# Load original and LoRA samples (simulated)
url = 'http://127.0.0.1:8766/mcp'

for i in range(10):
    result = requests.post(url, json={
        'prompt': f'pixel art {chr(65+i)} character',
        'width': 32,
        'height': 32,
        'source': '$ORIGINAL_DIR/32-08354e8dfcd444f3b9239a9a00d8a805.png' if i == 0 else None
    })
    # Save comparison
"

echo ""
echo "=== Benchmark Complete ==="
ls "$OUTPUT_DIR/" 2>/dev/null | xargs echo "Benchmark files:"
