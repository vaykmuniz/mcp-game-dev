import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

function pngHashes(root) {
  const result = new Map();
  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (full.toLowerCase().endsWith('.png')) {
        result.set(path.relative(root, full), crypto.createHash('sha256').update(fs.readFileSync(full)).digest('hex'));
      }
    }
  }
  walk(root);
  return result;
}
const first = pngHashes(path.resolve(process.argv[2]));
const second = pngHashes(path.resolve(process.argv[3]));
if (!first.size || first.size !== second.size) throw new Error(`PNG export count differs (${first.size} vs ${second.size}).`);
for (const [file, hash] of first) if (second.get(file) !== hash) throw new Error(`Deterministic render mismatch: ${file}`);
console.log(`Determinism verified: ${first.size} PNG files match byte-for-byte.`);
