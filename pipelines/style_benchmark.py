"""Benchmark one subject with reference configurations and finishing methods via MCP."""
import argparse
import asyncio
import json
from pathlib import Path

from PIL import Image
from pipelines.check import session_at
from pipelines.validate import call
from pixel_art_xl.images import asset_path, read_image, save


async def run(out, prompt, category, seed, width, height, refs):
    directory = asset_path(out)
    directory.mkdir(parents=True, exist_ok=False)
    manifest = {'prompt': prompt, 'category': category, 'seed': seed, 'references': refs, 'runs': []}
    async with session_at(8766) as (session, _):
        if not refs:
            found = await call(session, 'find_sprite_references', {'category': category, 'query': prompt, 'limit': 2})
            refs = [r['path'] for r in found['references']]
            manifest['references'] = refs
        if len(refs) < 2:
            raise ValueError('At least two reference PNGs are required for the comparison.')
        for index, selected in enumerate(([refs[0]], refs[:2])):
            result = await call(session, 'generate_sprite_from_reference', {'prompt': prompt, 'category': category,
                'references': selected, 'seed': seed, 'width': width, 'height': height, 'sampler': 'lcm',
                'output_path': f'{out}/reference-{index+1}.png'})
            for method in ('nearest', 'dominant', 'grid'):
                reduced = await call(session, 'pixel_perfect_downscale', {'source': result['original_path'], 'width': width,
                    'height': height, 'method': method, 'remove_flat_background': True,
                    'output_path': f'{out}/reference-{index+1}-{method}.png'})
                paletted = await call(session, 'apply_sprite_palette', {'source': reduced['path'], 'palette': result['palette'],
                    'output_path': f'{out}/reference-{index+1}-{method}-palette.png'})
                image = read_image(paletted['path'])
                enlarged = save(image.resize((width*4, height*4), Image.Resampling.NEAREST),
                                f'{out}/reference-{index+1}-{method}-zoom.png', 'zoom')
                manifest['runs'].append({'generation': result, 'method': method, 'reduced': reduced['path'],
                                         'paletted': paletted['path'], 'zoom': enlarged})
            (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
        sheet = await call(session, 'compare_sprite_variations', {'sources': [r['paletted'] for r in manifest['runs']],
            'references': refs, 'output_path': f'{out}/comparison.png'})
        manifest['comparison'] = sheet['path']
        (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
        print(json.dumps({'manifest': f'{out}/manifest.json', 'comparison': sheet['path']}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, help='new directory under outputs/')
    parser.add_argument('--prompt', required=True)
    parser.add_argument('--category', default='character')
    parser.add_argument('--seed', type=int, default=19437)
    parser.add_argument('--width', type=int, default=32)
    parser.add_argument('--height', type=int, default=48)
    parser.add_argument('--reference', action='append', default=[])
    args = parser.parse_args()
    if not args.out.startswith('outputs/'):
        parser.error('--out must be under outputs/')
    asyncio.run(run(args.out, args.prompt, args.category, args.seed, args.width, args.height, args.reference))


if __name__ == '__main__':
    main()
