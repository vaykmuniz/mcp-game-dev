#!/bin/bash
# Dataset Professional v1 - Review Script

set -e

INPUT_DIR="${1:-/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/categorized}"
OUTPUT_DIR="/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional"

echo "=== Pixel Art XL Professional Dataset - Review ==="
echo "Timestamp: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# Score all sprites on artistic foundation criteria
python3 -m datasets_professional.review --input "$INPUT_DIR"

# Separate by category (approved/review/rejected)
for sprite in "$INPUT_DIR"/*.png; do
    if [ -f "$sprite" ]; then
        base=$(basename "$sprite")
        
        # Get score from cached results or regenerate
        if [ ! -f "${base}_scores.json" ]; then
            python3 -m datasets_professional.review --input "$sprite"
        fi
        
        # Copy to appropriate category folder
        score_file="${base}.json"
        score_value=$(python3 -c "import json; d=json.load(open('$score_file')); print(d.get('scores',{}).get('average',0))")
        
        case $score_value in
            *[8-9]*|*[9]+*) cat "$sprite" "/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/approved/" ;;
            *[5-7]*) cat "$sprite" "/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/review/" ;;
            *) cat "$sprite" "/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/rejected/" ;;
        esac
        
        # Copy scores file with category tag
        score_category_file="${base}_scores.json"
        cp "${base}.json" "/home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/approved/" &
    fi
done

echo ""
echo "=== Review Complete ==="
ls /home/vayk/projects/games-saudades/pixel-art-generate-workflow/dataset-professional/*/ 2>/dev/null | xargs -I {} dirname {} | sort
