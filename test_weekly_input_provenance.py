"""Shared weekly input records: unsupported_provenance never punishes, a resent requestId applies once."""
from experience import LEVELS
from runtime import runtime

lua,core=runtime()
hub,outer='nod-town','nod-false-moon-court'
advance=lua.eval('function(C,s,n,input) for i=1,n do C.step(s,1/60,input) end end')
records=lua.eval('function(s) return s.inputLog and #s.inputLog or 0 end')
last=lua.eval('function(s) return s.inputLog[#s.inputLog] end')
seen_ids=lua.eval('function(s) return #s.encounterRequests.order end')


def step(s,n,**keys):
    advance(core,s,n,lua.table(**keys))


def place(a,x,y=480):
    a.x,a.y,a.vy,a.ground=x,y,0,True


def start():
    s=core.new(12)
    core.action(s,'story_start')
    core.grantExp(s,LEVELS[131]['maple_reference_total_exp_to_reach'],'quest')
    core.enterStoryNode(s,hub)
    core.enterStoryNode(s,outer)
    s.actors[2].hp=0
    place(s.actors[1],246)
    w,spec=core.currentWeeklyBoss(s)
    return s,w,spec


def events(s,kind):
    return [e for e in s.events.values() if e.kind==kind]


def choose(s,w,spec,key):
    w.rest,w.cast=0,None
    w.index=list(spec.order.values()).index(key)+1
    step(s,1)
    assert w.cast.key==key
    return w.cast


# WM09: a jump whose input was not kept is recorded and not punished; the same jump with a known input is.
s,w,spec=start()
a=s.actors[1]
c=choose(s,w,spec,'WM09')
step(s,130)
a.buffer,a.jumpInputAt=.1,None
step(s,1)
assert not a.ground and not c.players[s].violation
found=events(s,'unsupported_provenance')
assert len(found)==1 and found[0].skill=='WM09:jump' and found[0].missing=='acceptedTick'
assert found[0].reason=='unsupported_provenance' and found[0].trialId==spec.id
row=last(s)
assert row.reason=='unsupported_provenance' and row.accepted is False and row.origin is False
assert row.actionId=='WM09:jump' and row.actorId==1 and row.realPlayerId==1 and row.requestId is False
step(s,60)
assert a.ground
a.buffer,a.jumpInputAt=.1,None
step(s,1)
assert len(events(s,'unsupported_provenance'))==1 and records(s)==1  # one record per cast, not one per tick
step(s,420-c.t)
assert not c.players[s].violation and len(events(s,'false-moon:WM09:success'))==1
assert not events(s,'false-moon:WM12')

s,w,spec=start()
a=s.actors[1]
c=choose(s,w,spec,'WM09')
step(s,130)
core.action(s,'jump')
step(s,1,jump=True)
assert c.players[s].violation.kind=='jump' and not events(s,'unsupported_provenance')

# Before the rule window an unknown jump is outside the rule, so nothing is recorded.
s,w,spec=start()
a=s.actors[1]
c=choose(s,w,spec,'WM09')
step(s,60)
a.buffer,a.jumpInputAt=.1,None
step(s,1)
assert not a.ground and not events(s,'unsupported_provenance') and not c.players[s].violation

# The AI's own jump is a known origin: not punished and not reported as unknown.
s,w,spec=start()
a=s.actors[1]
c=choose(s,w,spec,'WM09')
step(s,130)
core.action(s,'auto')
core.action(s,'jump')
step(s,1)
assert not events(s,'unsupported_provenance') and not c.players[s].violation

# WM10: a walk without its logical facing is recorded and not punished.
s,w,spec=start()
a=s.actors[1]
a.dir=-1
c=choose(s,w,spec,'WM10')
place(a,310)
step(s,124)
away=1 if c.ruleTarget>a.x else -1
core.onPlayerMotion(s,a,'walk',s.t,None)
assert not c.players[s].violation
found=events(s,'unsupported_provenance')
assert len(found)==1 and found[0].skill=='WM10:facing' and found[0].missing=='logicalFacing'
core.onPlayerMotion(s,a,'walk',s.t,away)
assert c.players[s].violation.kind=='facing'

# press: one request id gives one result, a resend is ignored and recorded.
s,w,spec=start()
a=s.actors[1]
c=choose(s,w,spec,'WM13')
step(s,120)
place(a,480,339)
core.encounterRequest(s,'encounter_interact','r0')
row=last(s)
assert row.accepted is False and row.reason=='condition_unmet' and row.requestId=='r0' and c.confirm is None
place(a,480)
core.encounterRequest(s,'encounter_interact','r1')
row=last(s)
assert c.confirm==210 and row.accepted is True and row.requestId=='r1' and row.origin=='manual'
assert row.trialId==spec.id and row.actionId=='encounter_interact' and row.sceneEpoch==0
assert row.acceptedTick==round(s.t*60) and row.actorGeneration is False and row.token is False
core.encounterRequest(s,'encounter_cancel','r2')
assert c.confirm is None and last(s).accepted is True and len(events(s,'false-moon:WM13:cancel'))==1
core.encounterRequest(s,'encounter_interact','r1')
row=last(s)
assert c.confirm is None and row.accepted is False and row.reason=='duplicate_request' and row.requestId=='r1'
assert len(events(s,'false-moon:WM13:confirm'))==1
core.encounterRequest(s,'encounter_cancel','r2')
assert last(s).reason=='duplicate_request' and len(events(s,'false-moon:WM13:cancel'))==1
assert s.encounterRequestId is None and seen_ids(s)==3
core.encounterRequest(s,'encounter_interact','r3')
assert c.confirm==210 and last(s).accepted is True
core.action(s,'encounter_cancel')  # hosts without ids keep the old behaviour, recorded without an id
assert c.confirm is None and last(s).requestId is False and last(s).accepted is True
core.action(s,'auto')
core.encounterRequest(s,'encounter_interact','r4')
row=last(s)
assert c.confirm is None and row.accepted is False and row.reason=='auto' and row.origin=='ai'
core.action(s,'auto')
core.action(s,'pause')
core.encounterRequest(s,'encounter_interact','r5')
assert last(s).reason=='paused'
core.action(s,'pause')
core.encounterRequest(s,'encounter_interact','r5')
assert last(s).reason=='duplicate_request' and c.confirm is None
try:
    core.encounterRequest(s,'encounter_interact',None)
    raise AssertionError('a request without an id must be refused')
except Exception as error:
    assert 'requestId' in str(error)

# Casts carry their origin: a press, a held repeat and the AI are told apart.
s=core.new(12)
a=s.actors[1]
core.action(s,'normal')
assert s.pending[len(s.pending)].inputOrigin=='manual'
a.lock,a.cd.normal=0,0
step(s,1,attack=True)
origins=[(cast.id,cast.inputOrigin) for cast in s.pending.values()]
assert origins[:2]==[(1,'manual'),(1,'manual_repeat')] and s.heldAttack is None
assert all(origin=='ai' for actor,origin in origins if actor==2)
assert core.playerInputOrigin(s,s.actors[2])=='ai'
core.action(s,'auto')
assert core.playerInputOrigin(s,a)=='ai'

print('Weekly input provenance: unknown jump/facing recorded without penalty, requestId applied once, origins tagged')
