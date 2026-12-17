#!/bin/bash
# Dataset Professional v1 - Validate Script

set -e

INPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/approved"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional"

echo "=== Pixel Art XL Professional Dataset - Validate ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Validate all approved sprites against professional standards
python3 -m datasets_professional.validate --input "$INPUT_DIR"

# Generate validation summary
validation_summary=$(ls /home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/*.json 2>/dev/null | head -1)
python3 -c "
import json
with open('$validation_summary') as f:
    data = json.load(f)
print(json.dumps(data, indent=2))
"

echo ""
echo "=== Validation Complete ==="
ls "$OUTPUT_DIR"/*.json 2>/dev/null | xargs echo "Validation files:"
