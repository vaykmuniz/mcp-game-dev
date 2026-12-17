#!/bin/bash
# Dataset Professional v1 - LoRA Training Script

set -e

DATASET_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/categorized"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/outputs/lores"

echo "=== Pixel Art XL Professional Dataset - LoRA Training ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Check if approved sprites exist
approved_count=$(ls "$DATASET_DIR/approved/"/*.png 2>/dev/null | wc -l)
echo "Approved sprites for training: $approved_count"

if [ $approved_count -lt 10 ]; then
    echo "ERROR: Insufficient approved sprites (minimum 10 required)"
    exit 1
fi

# Create training config based on Saint11, Pixel Joint guidelines
cat > "$OUTPUT_DIR/training_config.json" << TRAINING_EOF
{
    "base_model": "stabilityai/stable-diffusion-xl-base-1.0",
    "lora_target_modules": ["text_encoder", "transformer"],
    "lora_rank": 64,
    "training_steps": $approved_count * 5,
    "validation_split": 0.2,
    "learning_rate": 1e-4,
    "dataset_folder": "$DATASET_DIR",
    "reference_materials": [
        "https://twitter.com/Saint_11/status/1796389456294190852",
        "https://pixelartjoints.xyz/",
        "https://lospec.com/blog/pixel-art-guide/"
    ]
}
TRAINING_EOF

# Execute training via MCP
python3 -m datasets_professional.train_lora \
   --dataset "$DATASET_DIR" \
   --output_dir "$OUTPUT_DIR"

echo ""
echo "=== LoRA Training Complete ==="
ls "$OUTPUT_DIR/" 2>/dev/null | grep -E "\.(safetensors|json)$" | xargs echo "Trained models:"
