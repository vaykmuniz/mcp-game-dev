import fs from 'node:fs';

const [sourcePath, outputPath, seedText] = process.argv.slice(2);
const seed = Number(seedText);
if (!sourcePath || !outputPath || !Number.isInteger(seed)) throw new Error('Usage: prepare_pixelbolt_validation.mjs <source.fx.json> <output.fx.json> <seed>');
const source = JSON.parse(fs.readFileSync(sourcePath, 'utf8'));
if (source.format !== 'pixelforge-fx' || !source.effects || !Object.keys(source.effects).length) {
  throw new Error('Expected a Pixelbolt pixelforge-fx source with at least one effect.');
}
for (const effect of Object.values(source.effects)) effect.seed = seed;
fs.writeFileSync(outputPath, `${JSON.stringify(source, null, 2)}\n`);
console.log(`Prepared ${source.name || 'effect'} with seed ${seed}`);
