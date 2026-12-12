"""Build word list 1 of the native checkpoint codec (native/checkpoint-codec.lua).

The list names content ids that checkpoints use as keys and values: every story node and
quest, field and weekly bosses (and the weekly rank keys), weapons (SW01-SW10), and every id-like string found in
the checkpoints of the lab's saved fixtures (evidence/*save*.json, restored through core).

Saved checkpoints refer to words by index, so the list in the codec is append-only. This
tool wrote list 1 once (python tools/checkpoint_words.py --write, at main 867456b8 with the
evidence saves checked out); test_native_checkpoint_codec.py pins it. To add words later,
append them at the end of the list in the codec by hand and keep the pinned prefix.
Appended by hand since: SW11 (2026-12-12, the Lv94 sword).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WORD = re.compile(r'[A-Za-z0-9_:.\-]{2,64}')
CODEC = ROOT / 'native' / 'checkpoint-codec.lua'


def content_words():
    read = lambda name: json.loads((ROOT / 'content' / name).read_text(encoding='utf-8'))
    graph = read('story-graph.json')
    words = {n['id'] for n in graph['nodes']} | {q['id'] for q in graph['quests']}
    words |= {b['id'] for b in read('field-boss-spawns.json')['fieldBosses']}
    words |= {w['id'] for w in read('weapon-settings.json')['items']}
    for boss in read('weekly-boss-spawns.json')['weeklyBosses']:
        words.add(boss['id'])
        words |= {f"{boss['id']}:{rank}" for rank in ('entry', 'standard', 'advanced', 'expert')}
    return words


def save_words(files):
    from runtime import native, runtime
    lua, core = runtime()
    found = set()

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if isinstance(key, str):
                    found.add(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            found.add(value)

    for path in files:
        try:
            state = core.restore(lua.table_from(json.loads(path.read_bytes()), recursive=True), 8)
            if state:
                walk(native(core.checkpoint(state)))
        except Exception as error:  # a fixture the current core cannot checkpoint adds no words
            print('skipped', path.name, str(error).splitlines()[0][:80])
    return found


def build(files):
    words = sorted(w for w in content_words() | save_words(files) if WORD.fullmatch(w))
    assert all(a < b for a, b in zip(words, words[1:]))
    return words


def front_coded(words):
    lines, previous = [], ''
    for word in words:
        shared = 0
        while shared < min(len(word), len(previous), 94) and word[shared] == previous[shared]:
            shared += 1
        lines.append(chr(32 + shared) + word[shared:])
        previous = word
    return '\n'.join(lines)


if __name__ == '__main__':
    files = sorted((ROOT / 'evidence').rglob('*save*.json'))
    words = build(files)
    print(len(words), 'words from', len(files), 'saves')
    if '--write' in sys.argv:
        source = CODEC.read_text(encoding='utf-8')
        assert source.count('@WORDS@') == 1, 'word list 1 is already written; append by hand'
        CODEC.write_text(source.replace('@WORDS@', front_coded(words)), encoding='utf-8', newline='\n')
