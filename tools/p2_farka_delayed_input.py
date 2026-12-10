"""Route approach, retreat, attack, button release and role swap through the same input delay."""
from pathlib import Path


def delayed_driver(script, reaction, lag, interval, *, stop_at_edge=False):
    here = Path(__file__).parent
    anchor = '    if(elapsedTicks%reactions[skill]===0) plan(f,v,a); else actions=[];'
    assert script.count(anchor) == 1
    controller = (here/'p2_farka_delayed_input.js').read_text(encoding='utf8')
    if stop_at_edge:
        motion = '      input={left:warning.direction<0,right:warning.direction>0,attack:true};'
        assert controller.count(motion)==1
        controller = controller.replace(motion,(here/'p2_farka_safe_edge.js').read_text(encoding='utf8'))
    script = script.replace(anchor, controller)
    # The plan's dodge check must read the same delayed phase as the movement.
    marker = 'phase.toLowerCase()'
    assert script.count(marker) == 1
    script = script.replace(marker, 'String(boss.phase??"").toLowerCase()')
    decl = '  const responseLog = [];'
    assert script.count(decl) == 1
    script = script.replace(decl, decl+' const screens=[], plans=[], releases=[]; let nextPlan=0;')
    mark = '    const nextPhase = String(v.phase??"");'
    assert script.count(mark) == 1
    # These are retrospective display measurements, never inputs to the policy.
    script = script.replace(mark, mark+"""
    const latest=responseLog.at(-1);
    if(latest && !latest.firstActive && latest.move===current && Object.values(v.areas??{}).some(z=>z.active))
      latest.firstActive=elapsedTicks;""")
    ret = '{timingProfile,responseLog}'
    assert script.count(ret) == 1
    script = script.replace(ret, '{timingProfile,responseLog,plans,releases,interval,allKeysDelayed:true}')
    transport = (here/'andrius_delay_transport.js').read_text(encoding='utf8')
    tag = 'held=command.input;actions=command.actions;'
    assert transport.count(tag) == 1
    # Keep actual delivery timestamps even if the next screen is already terminal.
    transport = transport.replace(tag, 'arrival.set(now, {left:!!command.input.left,right:!!command.input.right,submitted:command.submitted});'+tag)
    driver = ('async opts=>{const lag='+str(lag)+',reaction='+str(reaction)+',interval='+str(interval)
            +';const arrival=new Map();'+transport+';const r=await ('+script+')(opts);'
             'for(const row of r.responseLog){const press=arrival.get(row.due);if(press){'
             'if(press.submitted!==row.decision||press.left!==(row.direction<0)||press.right!==(row.direction>0))'
             'throw Error("Queued escape did not match the displayed warning");row.delivered=row.due;}}'
             'return {...r,deliveries,deliveredActions};}')

    if stop_at_edge:
        driver=driver.replace('press.left!==(row.direction<0)||press.right!==(row.direction>0)',
                              'press.left!==(row.firstDirection<0)||press.right!==(row.firstDirection>0)')
    return driver
