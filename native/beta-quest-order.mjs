import assert from 'node:assert/strict';

export function orderBetaQuests(source) {
  const lf = source.includes('\r\n') ? '\r\n' : '\n';
  const anchor = 'local quests=ctx.refs[78].quests';
  assert.equal(source.split(anchor).length, 2, 'Unexpected native quest catalogue');
  return source.replace(anchor, () => [
    'local quests=(function()',
    '  local regions={MON=0,LIY=1,INA=2,SUM=3}',
    '  local ordered,other={},{}',
    '  for _,quest in ipairs(ctx.refs[78].quests) do',
    "    local region,kind,number=(quest.designId or ''):match('^Q%-(%u%u%u)%-([MS])(%d%d)$')",
    '    local position=nil',
    '    local chapter,index=regions[region],tonumber(number)',
    '    if chapter and index and index>0 then',
    "      if kind=='M' and index<=3 then position=chapter*3+index end",
    "      if kind=='S' and index<=5 then position=12+chapter*5+index end",
    '    end',
    '    if position and not ordered[position] then ordered[position]=quest',
    '    else other[#other+1]=quest end',
    '  end',
    '  local result={}',
    '  for i=1,32 do if ordered[i] then result[#result+1]=ordered[i] end end',
    '  for _,quest in ipairs(other) do result[#result+1]=quest end',
    '  return result',
    'end)()',
  ].join(lf));
}
