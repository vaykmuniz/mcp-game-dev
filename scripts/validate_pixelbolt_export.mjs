import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const root = path.resolve(process.argv[2] || 'outputs/pixelbolt/validation-effect');
if (!fs.existsSync(root)) throw new Error(`Export directory missing: ${root}`);
const files = [];
function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full);
    else files.push(full);
  }
}
walk(root);
const pngs = files.filter((file) => file.toLowerCase().endsWith('.png'));
const gifs = files.filter((file) => file.toLowerCase().endsWith('.gif'));
const jsons = files.filter((file) => file.toLowerCase().endsWith('.json'));
const sheets = pngs.filter((file) => !file.split(path.sep).includes('frames'));
if (!sheets.length) throw new Error('Pixelbolt did not export a PNG sheet.');
if (!gifs.length) throw new Error('Pixelbolt did not export a GIF preview.');
if (!jsons.length) throw new Error('Pixelbolt did not export atlas or recipe metadata JSON.');
const frameDir = path.join(root, 'frames');
const frameFiles = fs.existsSync(frameDir)
  ? fs.readdirSync(frameDir).filter((name) => name.toLowerCase().endsWith('.png')).map((name) => path.join(frameDir, name)).sort()
  : [];
if (!frameFiles.length) throw new Error('Pixelbolt did not export individual PNG frames.');

function decodeRgbaPng(file) {
  const bytes = fs.readFileSync(file);
  if (bytes.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a') throw new Error(`Invalid PNG signature: ${file}`);
  let width, height, bitDepth, colorType, interlace;
  const idat = [];
  for (let offset = 8; offset < bytes.length;) {
    const length = bytes.readUInt32BE(offset);
    const type = bytes.toString('ascii', offset + 4, offset + 8);
    const chunk = bytes.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = chunk.readUInt32BE(0); height = chunk.readUInt32BE(4);
      bitDepth = chunk[8]; colorType = chunk[9]; interlace = chunk[12];
    } else if (type === 'IDAT') idat.push(chunk);
    else if (type === 'IEND') break;
    offset += length + 12;
  }
  if (bitDepth !== 8 || colorType !== 6 || interlace !== 0) throw new Error(`Expected non-interlaced RGBA8 Pixelbolt PNG: ${file}`);
  const stride = width * 4;
  const filtered = zlib.inflateSync(Buffer.concat(idat));
  const pixels = Buffer.alloc(height * stride);
  const paeth = (a, b, c) => {
    const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
    return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
  };
  for (let y = 0; y < height; y++) {
    const filter = filtered[y * (stride + 1)];
    const src = y * (stride + 1) + 1, dst = y * stride;
    for (let x = 0; x < stride; x++) {
      const raw = filtered[src + x], left = x >= 4 ? pixels[dst + x - 4] : 0;
      const up = y ? pixels[dst + x - stride] : 0, upperLeft = y && x >= 4 ? pixels[dst + x - stride - 4] : 0;
      const predictor = filter === 0 ? 0 : filter === 1 ? left : filter === 2 ? up
        : filter === 3 ? Math.floor((left + up) / 2) : filter === 4 ? paeth(left, up, upperLeft) : NaN;
      if (!Number.isFinite(predictor)) throw new Error(`Unsupported PNG filter ${filter}: ${file}`);
      pixels[dst + x] = (raw + predictor) & 255;
    }
  }
  return { width, height, pixels };
}

let frameWidth, frameHeight, partialAlpha = false;
const colors = new Set();
for (const file of frameFiles) {
  const image = decodeRgbaPng(file);
  frameWidth ??= image.width; frameHeight ??= image.height;
  if (image.width !== frameWidth || image.height !== frameHeight) throw new Error(`Frame dimensions differ: ${file}`);
  for (let i = 0; i < image.pixels.length; i += 4) {
    const alpha = image.pixels[i + 3];
    if (alpha > 0 && alpha < 255) partialAlpha = true;
    if (alpha) colors.add(`${image.pixels[i]},${image.pixels[i + 1]},${image.pixels[i + 2]}`);
  }
}
if (partialAlpha) throw new Error('Frame PNGs contain partial alpha; expected binary transparency.');
if (colors.size > 12) throw new Error(`Validation effect palette exceeds 12 opaque colors (${colors.size}).`);

const atlasFile = jsons.find((file) => file.endsWith('.atlas.json'));
if (!atlasFile) throw new Error('Pixelbolt atlas JSON is missing.');
const atlas = JSON.parse(fs.readFileSync(atlasFile, 'utf8'));
const sheetPath = path.join(root, atlas.meta?.image || '');
if (!fs.existsSync(sheetPath)) throw new Error('Atlas-referenced spritesheet PNG is missing.');
const sheet = decodeRgbaPng(sheetPath);
if (sheet.width % frameWidth !== 0 || sheet.height % frameHeight !== 0) throw new Error('Spritesheet is not aligned to its frame dimensions.');
if (Object.keys(atlas.frames || {}).length !== frameFiles.length) throw new Error('Atlas frame count does not match exported PNG frames.');
if (!files.some((file) => file.endsWith('.tres'))) throw new Error('Godot SpriteFrames resource was not exported.');
if (!files.some((file) => file.includes(`${path.sep}animations${path.sep}`) && file.endsWith('.png'))) throw new Error('Animated PNG export is missing.');
const deliveryMetadata = files.find((file) => path.basename(file) === 'pixelbolt.metadata.json');
if (!deliveryMetadata) throw new Error('Delivery metadata JSON is missing.');
const metadata = JSON.parse(fs.readFileSync(deliveryMetadata, 'utf8'));
if (metadata.frame_count !== frameFiles.length || metadata.resolution.width !== frameWidth || metadata.resolution.height !== frameHeight || !metadata.origin) {
  throw new Error('Delivery metadata does not match exported frame size/count/origin.');
}
console.log(`${frameFiles.length} frames at ${frameWidth}x${frameHeight}; sheet ${sheet.width}x${sheet.height}; ${colors.size} shared opaque colors; binary alpha.`);
console.log(`Pixelbolt export present: ${pngs.length} PNG, ${gifs.length} GIF, ${jsons.length} JSON, Godot SpriteFrames.`);
