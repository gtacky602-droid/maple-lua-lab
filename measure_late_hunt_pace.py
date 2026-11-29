"""Measure matched normal input and automatic combat on three earned late-game fields."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from measure_regional_hunt_pace import MODES, kill_counter, measure, read
from runtime import HUNT_PACE_TRIALS, ROOT, runtime

LATE_ROUTE = (
    'aurora-ice-cut',
    'aurora-ice-shelf',
    'aurora-steam-channel',
    'aurora-mineral-terraces',
    'dawn-vein-mine',
    'dawn-vein-deep',
    'dawn-glass-ridge',
    'dawn-glass-divide',
)
FIELDS = ((160, 'aurora-ice-cut'), (180, 'dawn-vein-mine'), (195, 'dawn-glass-divide'))


def main(manifest_path, output, duration, trial):
    manifest = {row['level']: row for row in read(manifest_path)}
    graph_payload = (ROOT / 'content/story-graph.json').read_bytes()
    graph = {node['id']: node for node in json.loads(graph_payload)['nodes']}
    lua, core = runtime(hunt_pace_trial=trial)
    begin_kills, end_kills = kill_counter(lua, core)
    result = []
    for level, node in FIELDS:
        seed = manifest[level]
        raw = Path(seed['file']).read_bytes()
        digest = sha256(raw).hexdigest()
        assert digest == seed['sha256'], (level, digest)
        saved = json.loads(raw)
        assert (saved['progression']['level'], saved['story']['node']) == (level, 'white-pass-station')
        assert sum(item['owner'] > 0 for item in saved['inventory']['items']) == 10
        index = LATE_ROUTE.index(node)
        parent = LATE_ROUTE[index-1] if index else saved['story']['node']
        fixture = dict(save=saved, stage=node, parent=parent, startX=265, entryRoute=LATE_ROUTE[:index+1])
        measured = {}
        initial = None
        for mode in MODES:
            entry, stats = measure(lua, core, graph, fixture, mode, duration, begin_kills, end_kills)
            if initial is not None:
                assert entry == initial, (node, mode)
            assert stats['elapsedSeconds'] == duration, (node, mode, stats['elapsedSeconds'])
            assert stats['kills'] > 0 and stats['killExp'] > 0, (node, mode, stats)
            stats['killExpPerMinute'] = round(stats['killExp'] * 60 / stats['elapsedSeconds'])
            measured[mode] = stats
            initial = entry
        result.append(dict(name=graph[node]['name'], stage=node, seedSha256=digest, entryRoute=fixture['entryRoute'],
                           start=initial, samples=measured))
        print(level, node, {mode: (m['killsPerMinute'], m['killExpPerMinute']) for mode,m in measured.items()}, flush=True)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        'worldGraphSha256Lf': sha256(graph_payload.replace(b'\r\n', b'\n')).hexdigest(),
        'targetSecondsPerRun': duration,
        'trial': trial,
        'sameEarnedSavePerField': True,
        'scope': 'Lua time after the first entry. Recovery, re-entry and inventory trips count. Normal input uses scripted movement, jumps and basic attacks with the companion AI enabled.',
        'fields': result,
    }, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'work/late-hunt-pace/lua.json')
    parser.add_argument('--duration', type=int, default=300)
    parser.add_argument('--trial', choices=[mode for mode in HUNT_PACE_TRIALS if mode.startswith('late-')])
    args=parser.parse_args()
    if args.duration <= 0:
        parser.error('--duration must be positive')
    main(args.seeds, args.output, args.duration, args.trial)
