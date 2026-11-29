"""Play day-one dailies on the completed campaign and verify rollover in Chrome."""
from argparse import ArgumentParser
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4

from daily_store import DAILY_QUESTS, period_at
from runtime import ROOT, runtime
from server import Handler, LabServer
from test_earned_survey_itineraries import SurveyJourney


MOND_MAIN = 'daily-mond-safety'
MOND_EXTRA = 'daily-mond-slimes'
LIYUE_MAIN = 'daily-liyue-cargo'
LIYUE_EXTRA = 'daily-liyue-route'
RESET = datetime.fromisoformat('2026-11-30T04:00:00+09:00')


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def hunt(trip, node, done, limit_seconds, *, step_ticks=30):
    trip.travel(node)
    assert trip.core.canAttack(trip.state)
    trip.act('auto')
    ticks = 0
    try:
        while not done() and ticks < limit_seconds * 60:
            trip.tick(step_ticks)
            ticks += step_ticks
            assert trip.state.story.node == node and trip.core.canAttack(trip.state)
        assert done(), node
    finally:
        if trip.state.auto:
            trip.act('auto')
    return ticks / 60


def make_hunt_space(trip):
    bag = trip.state.inventory
    spare = sorted((item for item in bag['items'].values() if item.owner == 0 and not item.locked),
                   key=lambda item: (item.rarity, item.itemLv, item.id))
    to_sell = max(0, len(bag['items']) + len(bag.ground) - 64)
    assert len(spare) >= to_sell
    retained = {item.id for item in bag['items'].values() if item.owner != 0 or item.locked}
    for item in spare[:to_sell]:
        trip.act('artifact_sell:'+str(item.id))
    trip.act('artifact_recover')
    assert not len(bag.ground)
    return retained


def prepare(source, output, day):
    trip = SurveyJourney(source.resolve(), runtime(), select_traveler=True)
    before = trip.snapshot()
    assert trip.state.progression.level == 200
    assert len(before['story']['quests']) == 276
    assert all(q['status'] == 'complete' for q in before['story']['quests'].values())
    profile = uuid4().hex
    trip.core.dailyBind(trip.state, profile, day, None)
    trip.warp('mond-town')
    retained = make_hunt_space(trip)

    ledger = trip.state.daily.ledger
    for quest in (MOND_MAIN, MOND_EXTRA):
        trip.act('daily_accept:'+quest)
    trip.warp('liyue-harbor')
    trip.act('daily_accept:'+LIYUE_MAIN)
    assert len(ledger.activeSlots) == 2
    trip.act('daily_accept:'+LIYUE_EXTRA)
    trip.act('daily_accept:daily-liyue-treasure-hoarders')
    slots = {row.id: row for row in ledger.activeSlots.values()}
    assert set(slots) == {MOND_MAIN, MOND_EXTRA, LIYUE_EXTRA}
    liyue_time = hunt(trip, 'liyue-loading-yard', lambda: slots[LIYUE_EXTRA].count > 0, 60)
    assert 0 < slots[LIYUE_EXTRA].count < DAILY_QUESTS[LIYUE_EXTRA]['goal']
    assert slots[MOND_MAIN].count == slots[MOND_EXTRA].count == 0

    trip.warp('mond-town')
    mond_time = hunt(
        trip, 'mond-road',
        lambda: all(slots[id].count == DAILY_QUESTS[id]['goal'] for id in (MOND_MAIN, MOND_EXTRA)),
        480,
    )
    ready = trip.snapshot()
    assert trip.state.returns == 0
    assert ready['story']['quests'] == before['story']['quests']
    for key in ('fieldBosses', 'weeklyBosses', 'endgame', 'weapons'):
        assert ready[key] == before[key], key
    assert retained <= {item['id'] for item in ready['inventory']['items']}
    write_json(output/'ready.json', ready)

    # Keep both completed rewards unclaimed in this branch and cross both boundaries.
    trip.core.dailyBind(trip.state, profile, day+1, None)
    assert [row.id for row in ledger.carrySlots.values()] == [MOND_MAIN, MOND_EXTRA]
    assert not len(ledger.activeSlots)
    trip.core.dailyBind(trip.state, profile, day+2, None)
    assert not len(ledger.carrySlots)
    trip.warp('mond-town')
    trip.act('daily_carry:'+MOND_EXTRA)
    trip.core.dailySettle(trip.state)
    assert ledger.earnedXp == ledger.earnedMora == 0
    return {
        'sourceSha256': trip.source,
        'startingPermanentReports': len(before['story']['quests']),
        'activeSlots': {row['id']: row['count'] for row in ready['daily']['ledger']['activeSlots']},
        'combatSeconds': {'mond-road': mond_time, 'liyue-loading-yard': liyue_time},
        'equippedOrLockedItemsPreserved': len(retained),
        'permanentReportsAndBossRecordsPreserved': True,
        'unclaimedExpiryRejectsClaim': True,
    }


def run_browser(output, moments, script='test_earned_daily_rollover.mjs'):
    with TemporaryDirectory() as directory:
        scratch = Path(directory)

        def daily_period():
            index = int((scratch/'day1').exists()) + int((scratch/'day2').exists())
            return period_at(moments[index].timestamp())

        with LabServer(('127.0.0.1', 0), Handler, daily_path=scratch/'daily.sqlite3',
                       ranking_path=':memory:', daily_period=daily_period) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                subprocess.run(
                    ['node', str(ROOT/script), str(output), str(scratch)],
                    env={**os.environ, 'LAB_URL': f'http://127.0.0.1:{server.server_port}/'},
                    cwd=ROOT, check=True, timeout=120,
                )
            finally:
                server.shutdown()
                worker.join()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    moments = [RESET-timedelta(seconds=1), RESET, RESET+timedelta(days=1)]
    periods = [period_at(date.timestamp()) for date in moments]
    assert periods[1:] == [periods[0]+1, periods[0]+2]
    lua = prepare(args.from_save, output, periods[0])
    write_json(output/'lua.json', lua)
    write_json(output/'clock.json', periods)
    run_browser(output, moments)
    result = {
        'lua': lua,
        'clockJst': [moment.isoformat() for moment in moments],
        'chrome': json.loads((output/'browser.json').read_text(encoding='utf-8')),
    }
    write_json(output/'verification.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
