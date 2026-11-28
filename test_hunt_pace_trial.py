"""Exercise the timed respawn and automatic patrol through the ordinary portal."""
import json
from math import ceil

from runtime import ROOT, runtime
from test_earned_hunts import CHASE
from tools.waypoint_test import TrailWalk


ENTRY = ROOT/'work/regional-hunt-pace/nod/winter-frontier-switchback-entry.json'
fixture = json.loads(ENTRY.read_bytes())
parent, stage = fixture['parent'], fixture['stage']
graph = json.loads((ROOT/'content/story-graph.json').read_bytes())['nodes']
exits = {node['id']:node['exits'] for node in graph}
edges = {(id,exit['to']):exit for id,ex in exits.items() for exit in ex}


def enter(mode):
    lua, core = runtime(hunt_pace_trial=mode)
    state = core.restore(lua.table_from(fixture['save'],recursive=True),12)
    assert state.story.node == parent
    trail = TrailWalk(lua,core,state,edges,exits)
    trail.cross(stage)
    return lua,core,state,trail


def respawn(mode):
    lua,core,state,trail = enter(mode)
    core.action(state,'hold_ally_fire')
    assert state.holdAllyFire
    enemy = min((e for e in state.enemies.values() if e.y==480),key=lambda e:abs(e.x-trail.actor.x))
    start_xp = state.progression.killXp
    assert lua.eval(CHASE)(core,state,enemy)
    assert enemy.hp == 0 and state.progression.killXp > start_xp
    xp = state.progression.killXp-start_xp
    spawn = enemy.spawnId
    seconds = enemy.respawn
    trail.cross(parent)
    trail.cross(stage)
    revisited = next(e for e in state.enemies.values() if e.spawnId==spawn)
    if mode == 'respawn':
        assert 0 < revisited.respawn < seconds
        assert revisited.hp == 0
        for _ in range(ceil(revisited.respawn*60)+1):
            core.step(state,1/60,trail.idle)
    assert revisited.hp == revisited.maxhp
    assert round(seconds) == (24 if mode else 6)
    return xp


assert respawn(None)==respawn('respawn')
lua,core,state,trail = enter('patrol')
core.action(state,'auto')
assert state.auto
bounds = core.frame(state,'sprite','legacy').huntPaceTrial
assert bounds.patrolLeft == 180 and bounds.patrolRight == 1510 and bounds.respawnSeconds is None
right, left = False, False
for _ in range(20*60):
    core.step(state,1/60,trail.idle)
    right |= trail.actor.x>=1400
    left |= right and trail.actor.x<=330
    if left:
        break
assert right and left and state.story.node==stage and state.returns==0
core.action(state,'auto')
x = trail.actor.x
for _ in range(60):
    core.step(state,1/60,trail.idle)
assert not state.auto and trail.actor.x==x and state.huntPatrol is None
print('Real kill and identical EXP; cooldown survived a portal round trip; patrol endpoints reached and auto stopped.')
