"""Capture the ordinary campaign's earned equipment before each timed hunt."""
import json

from runtime import native
from savegame import validate_save


def write_checkpoint(folder, stage, parent, start_x, core, state):
    assert state.story.node == parent and not state.auto
    save = validate_save(native(core.checkpoint(state)))
    fixture = dict(stage=stage, parent=parent, startX=start_x, save=save)
    (folder/f'{stage}-entry.json').write_text(
        json.dumps(fixture, ensure_ascii=False, sort_keys=True)+'\n', encoding='utf8',
    )
