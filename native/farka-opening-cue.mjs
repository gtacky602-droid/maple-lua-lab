import assert from 'node:assert/strict';

// Only transplant the three reviewed additions; retain every other packed view and combat rule.
export function installFarkaOpeningCue(source, battleSource, viewSource) {
  function once(needle, replacement) {
    assert.equal(source.split(needle).length, 2, 'unexpected packed FK01 layout: ' + needle);
    source = source.replace(needle, () => replacement);
  }
  function block(text, first, after) {
    const start = text.indexOf(first);
    assert.ok(start >= 0);
    const end = text.indexOf(after, start + first.length);
    assert.ok(end > start);
    return text.slice(start, end).split('\n').filter(line => !line.trim().startsWith('--')).join('\n');
  }
  const forecast = block(battleSource, '  if r.pendingStage and canShift', "  if r.phase=='enter' or r.phase=='phase' then\n   if r.age");
  const fixed = block(battleSource, "  if key=='FK01' and r.slashPreview", "  r.cast,r.phase=c,'cast'");
  const outline=block(viewSource,' local function slashOutline',' local function cues').replaceAll(',amber,',',E,').replaceAll(',white,',',u,');
  once('local function ak(e,r,c,v)',outline+'local function ak(e,r,c,v)');
  once('G.drawShape(e,g,m,false,c.t>=c.lock)','if z.preview then slashOutline(e,g) else G.drawShape(e,g,m,false,c.t>=c.lock) end');
  const draw = block(viewSource, '  if r.slashPreview then', '  f.commands=#f.draws');
  once("local function W(s,r,j)\nr.age=r.age+1\nlocal b=r.boss",
       "local function W(s,r,j)\nr.age=r.age+1\nlocal b=r.boss\n" + forecast.replaceAll('canShift(r)', 'F(r)').replace(/\bspec\b/g,'j'));
  once("r.cast,r.phase=c,'cast'", fixed.replace("if key=='FK01'", "if J=='FK01'")+"r.cast,r.phase=c,'cast'");
  once("if c.t<=c.lock then W(s,r,c)end", "if not c.fixedFacing and c.t<=c.lock then W(s,r,c)end");
  once("local X=(r.target or s.actors[s.active]).x-b.x\nif math.abs(X)>106 then",
       "local X=(r.target or s.actors[s.active]).x-b.x\n" + block(battleSource,'   if r.slashPreview then\n    local shift','   elseif math.abs(gap)>106 then') + "   elseif math.abs(X)>106 then");
  once("if c then ak(F(f,s.camera),r,c,v)end\nf.commands=#f.draws",
       "if c then ak(F(f,s.camera),r,c,v)end\n" + draw.replace('painter(f,s.camera)','F(f,s.camera)').replace('g,amber,','g,E,').replace('hints.FK01','aa.FK01') + "f.commands=#f.draws");
  return source;
}
