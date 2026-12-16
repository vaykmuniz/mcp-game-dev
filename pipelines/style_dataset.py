"""Create a reviewable, untrained dataset snapshot from curated PNG candidates."""
import argparse
import json
import shutil
from pixel_art_xl.collection import inventory
from pixel_art_xl.images import asset_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, help='new directory under outputs/')
    args = parser.parse_args()
    if not args.out.startswith('outputs/'):
        parser.error('--out must be under outputs/')
    directory = asset_path(args.out)
    directory.mkdir(parents=True, exist_ok=False)
    records = []
    for record in inventory()['records']:
        if record['kind'] != 'sprite_candidate' or record['duplicate_of']:
            continue
        name = f"{len(records):04d}.png"
        shutil.copyfile(asset_path(record['path']), directory / name)
        caption = f"pixel art game sprite, {record['category']}, {record['path'].rsplit('/', 1)[-1].rsplit('.', 1)[0].replace('_', ' ')}"
        (directory / (name[:-4] + '.txt')).write_text(caption + '\n', encoding='utf-8')
        records.append({'image': name, 'caption': caption, 'source': record['path'], 'sha256': record['sha256'],
                        'caption_status': 'unreviewed', 'rights_status': 'unverified'})
    (directory / 'manifest.json').write_text(json.dumps({'items': records, 'training_performed': False}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'{len(records)} candidates in {directory}; review captions and rights before training.')


if __name__ == '__main__':
    main()
