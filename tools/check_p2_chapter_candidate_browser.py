"""Play a selected chapter trial through the town, road and arena in a private Web lab."""
import argparse
import json
import sys
import threading
from pathlib import Path
from unittest.mock import patch

from check_p2_chapter_browser import play

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server
from runtime import runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    experiment = json.loads(args.report.read_bytes())
    assert experiment['holdout']['trials'] == 30
    hp, damage = experiment['fixedHp'], experiment['holdout']['contactDamage']

    def trial_runtime(**options):
        assert options['p2_trial']
        vm, core = runtime(**options)
        chief, = [e for e in core.enemySpawns['mond-watchtower'].values() if e.id=='mond-watchtower-1']
        assert (chief.hp, chief.contactDamage) == (86600, 67)
        chief.hp, chief.contactDamage = hp, damage
        return vm, core

    class Quiet(server.Handler):
        def log_message(self, *_):
            pass

    with patch.object(server,'runtime',trial_runtime), server.LabServer(('127.0.0.1',0),Quiet,p2_trial=True) as lab:
        thread = threading.Thread(target=lab.serve_forever, daemon=True)
        thread.start()
        try:
            play(f'http://127.0.0.1:{lab.server_port}', ROOT/'evidence/p2-chapter-control/earned-lv16.json',
                 args.output, expected_hp=hp)
        finally:
            lab.shutdown()
            thread.join()


if __name__ == '__main__':
    main()
