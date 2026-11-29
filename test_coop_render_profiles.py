"""Measure frame delivery and Canvas rendering with four Chrome players."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess

from runtime import ROOT
from savegame import validate_save
from test_coop_local import lab


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = args.from_save.read_bytes()
    save = validate_save(json.loads(source))
    assert len(save['story']['quests']) == 276
    assert all(row['status'] == 'complete' for row in save['story']['quests'].values())
    assert save['progression']['level'] == 200
    save.pop('daily', None)  # Four distinct profiles use the same earned campaign.
    (output/'campaign.json').write_text(json.dumps(save, ensure_ascii=False), encoding='utf-8')
    with lab() as url:
        subprocess.run(
            ['node', str(ROOT/'test_coop_render_profiles.mjs'), str(output)],
            env={**os.environ, 'LAB_URL': url+'/'}, cwd=ROOT, timeout=240, check=True,
        )
    result = json.loads((output/'browser.json').read_text(encoding='utf-8'))
    result.update({
        'sourceSha256': sha256(source).hexdigest(),
        'system': platform.platform(),
        'processor': platform.processor(),
        'logicalCores': os.cpu_count(),
    })
    (output/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: result[key] for key in ('field', 'players', 'profiles')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
