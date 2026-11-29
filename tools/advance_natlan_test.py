"""Carry a browser-earned Natlan chapter into a verified Lua hunt and back to Chrome."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def prepare(browser, previous, output):
    stage = 'natlan-voyage-locked'
    incoming = read(browser / 'resume.json')
    history = incoming['milestones']
    end = next(index for index, row in enumerate(history) if row['id'] == stage)
    chapter = history[end]
    history = history[:end + 1]
    source = browser / f'checkpoint-{stage}.json'
    clock_path = browser / f'checkpoint-{stage}-time.json'
    save, clock = read(source), read(clock_path)
    earlier = read(previous / 'report.json')
    earlier_clock = read(previous / 'playtest-time.json')
    assert incoming['sourceSha256'] == earlier['destinationSha256'] == digest(previous / 'natlan-save.json')
    assert chapter['node'] == save['story']['node'] == 'natlan-hub'
    assert chapter['totalExp'] == save['progression']['total'] and chapter['level'] == 111
    assert clock['startedAt'] == earlier_clock['startedAt'] and clock['elapsedMs'] > earlier_clock['elapsedMs']
    assert sum(clock['totals'].values()) == clock['elapsedMs']

    output.mkdir(parents=True)
    lua_output = output / 'lua'
    root = Path(__file__).resolve().parent.parent
    subprocess.run(
        [sys.executable, str(root / 'test_natlan_fresh_route.py'), '--earned-start', str(source),
         '--output-root', str(lua_output)],
        cwd=root, check=True,
    )
    proof = read(lua_output / 'evidence' / 'earned-natlan-port-lua.json')
    ready = lua_output / 'work' / 'earned-natlan-port' / 'nod-ready-save.json'
    port = read(ready)
    receipt = proof['portReady']
    assert proof['sourceSha256'] == digest(source) and receipt['sha256'] == digest(ready)
    assert proof['partyWipes'] == 0 and proof['savedAndRestored']
    assert port['story']['node'] == 'natlan-port' and port['progression']['level'] == 120
    assert port['progression']['total'] == receipt['totalExp']
    for quest, status in save['story']['quests'].items():
        if status['status'] == 'complete':
            assert port['story']['quests'][quest] == status
    assert all(port['story']['quests'][quest]['status'] == 'complete' for quest in proof['completedQuests'])

    elapsed = round(chapter['luaSeconds'] + receipt['elapsedSeconds'], 2)
    name = 'checkpoint-lua-port-ready'
    history.append(dict(id='lua-port-ready', node='natlan-port', luaSeconds=elapsed,
                        level=120, totalExp=receipt['totalExp'], questXp=port['progression']['questXp'],
                        killExp=port['progression']['killXp'], kills=receipt['kills'], returns=0))
    (output / f'{name}.json').write_bytes(ready.read_bytes())
    (output / f'{name}-time.json').write_bytes(clock_path.read_bytes())
    data = {key: value for key, value in incoming['data'].items() if key != 'hunts'}
    data['luaHuntHandoff'] = dict(sourceSha256=proof['sourceSha256'], portReady=receipt,
                                  route=proof['route'], hunts=proof['hunts'], ferrySeconds=proof['ferrySeconds'],
                                  stopoverResumeSeconds=proof['stopoverResumeSeconds'],
                                  browserClockMs=clock['elapsedMs'], countsInBrowserClock=False)
    resume = dict(sourceSha256=incoming['sourceSha256'], hash=receipt['sha256'], clockHash=digest(clock_path),
                  name=name, milestones=history, data=data, node='natlan-port', elapsedLua=elapsed)
    (output / 'resume.json').write_text(json.dumps(resume, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Verified Lv120 port checkpoint. Browser-play time resumes at', clock['elapsedMs'], 'ms.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--browser', type=Path, required=True, help='Directory with the verified Natlan chapter save')
    parser.add_argument('--previous', type=Path, required=True, help='Directory with the earned Lv100 arrival')
    parser.add_argument('--output', type=Path, required=True, help='New directory for the Lua and browser junction')
    options = parser.parse_args()
    prepare(options.browser.resolve(), options.previous.resolve(), options.output.resolve())
