---
name: neuronio-sprite-generation
description: Generate game sprites consistent with the Neurônio collection using Pixel Art XL and Aseprite.
---

# Generate Neurônio sprites

Use the workspace Pixel Art XL MCP and consult `profiles/neuronio-identity.json` and `PIXEL_ART.md` before creating game assets. Run `find_sprite_references` for the requested category and inspect candidate PNGs at native size and integer zoom with `view_sprite`. Select relevant approved references explicitly; do not substitute unrelated collections. Aseprite documents and sheets must be exported or cropped to individual reference PNGs before use.

Describe the subject, pose, orientation and intended size. Generate candidates with `generate_style_consistent_sprite` or `generate_sprite_from_reference`; use `generate_sprite_variations` for edits to an existing character. Preserve seed, prompts, references and generation parameters. Use `pixel_perfect_downscale` to compare grid, dominant and nearest methods when useful, and apply the extracted palette. Review silhouette, perspective, clusters, edges, alpha and margins at native size and nearest-neighbor zoom. `validate_sprite` is a measurement aid, not a substitute for visual review.

Refine pixels, layers or animation through Aseprite MCP when needed. Import a sequence member from a copy whose filename does not end in a number; save editable work as `.aseprite`. Follow the workspace export instructions; for the barbarian deliver only the `.aseprite` file. Never overwrite original reference assets.
