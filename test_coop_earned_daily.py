"""Verify personal daily credit and rollover through two browser clients."""
from argparse import ArgumentParser
from datetime import timedelta
import json
from pathlib import Path
from uuid import uuid4

from daily_store import DAILY_QUESTS, period_at
from runtime import runtime
from test_earned_daily_rollover import (
    MOND_EXTRA, MOND_MAIN, RESET, hunt, make_hunt_space, run_browser, write_json,
)
from test_earned_survey_itineraries import SurveyJourney


def prepare(source, output, day):
    for name in ('host', 'guest'):
        trip = SurveyJourney(source.resolve(), runtime(), select_traveler=True)
        assert trip.state.progression.level == 200
        trip.warp('mond-town')
        make_hunt_space(trip)
        trip.core.dailyBind(trip.state, uuid4().hex, day, None)
        for id in (MOND_MAIN, MOND_EXTRA):
            trip.act('daily_accept:'+id)
        rows = trip.state.daily.ledger.activeSlots
        if name == 'host':
            goal = DAILY_QUESTS[MOND_EXTRA]['goal']-1
            hunt(trip, 'mond-road', lambda: rows[2].count >= goal, 120, step_ticks=1)
            assert rows[2].count == goal
            trip.warp('mond-town')
        save = trip.snapshot()
        assert len(save['story']['quests']) == 276
        assert all(row['status'] == 'complete' for row in save['story']['quests'].values())
        write_json(output/f'{name}.json', save)
    return trip.source


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    moments = [RESET-timedelta(seconds=1), RESET]
    periods = [period_at(moment.timestamp()) for moment in moments]
    assert periods[1] == periods[0]+1
    source = prepare(args.from_save, output, periods[0])
    write_json(output/'clock.json', periods)
    run_browser(output, moments, script='test_coop_earned_daily.mjs')
    result = {
        'sourceSha256': source,
        'clockJst': [moment.isoformat() for moment in moments],
        'chrome': json.loads((output/'browser.json').read_text(encoding='utf-8')),
    }
    write_json(output/'verification.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
