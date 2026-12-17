import fs from 'node:fs';

const [recipePath, atlasPath, outputPath, seedText] = process.argv.slice(2);
if (!recipePath || !atlasPath || !outputPath) throw new Error('Usage: write_pixelbolt_metadata.mjs <recipe.json> <atlas.json> <output.json> [seed]');
const recipe = JSON.parse(fs.readFileSync(recipePath, 'utf8'));
const atlas = JSON.parse(fs.readFileSync(atlasPath, 'utf8'));
const frames = Object.values(atlas.frames || {});
const animations = Object.entries(atlas.animations || {}).map(([name, animation]) => {
  const durations = animation.frames.map((frameName) => atlas.frames[frameName]?.duration ?? 100);
  const durationMs = durations.reduce((sum, value) => sum + value, 0);
  return {
    name,
    frame_count: durations.length,
    duration_ms: durationMs,
    fps_average: durationMs ? Number((durations.length * 1000 / durationMs).toFixed(4)) : null,
    loop: Boolean(animation.loop),
    frame_durations_ms: durations,
  };
});
const metadata = {
  generator: 'Pixelbolt',
  recipe: recipe.name,
  seed: Number.isInteger(Number(seedText)) ? Number(seedText) : null,
  resolution: { width: recipe.width, height: recipe.height, unit: 'pixels per frame' },
  frame_count: frames.length,
  fps_average: animations.length === 1 ? animations[0].fps_average : null,
  loop: animations.length === 1 ? animations[0].loop : null,
  origin: { x: 0, y: 0, convention: 'top-left canvas origin' },
  animations,
  palette: recipe.palette,
  spritesheet: atlas.meta?.image,
};
fs.writeFileSync(outputPath, `${JSON.stringify(metadata, null, 2)}\n`);
console.log(`Wrote delivery metadata: ${outputPath}`);
