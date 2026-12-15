-- Same edits as patch_graph.py, applied to the decoded story graph so that everything else keeps its exact value.
return function(graph)
 local nodes,log={},{}
 for _,n in ipairs(graph.nodes) do nodes[n.id]=n end
 local function drop(node,to)
  local exits,hit=nodes[node].exits,0
  for i=#exits,1,-1 do if exits[i].to==to then table.remove(exits,i);hit=hit+1 end end
  assert(hit==1,node..' -> '..to)
  log[#log+1]='remove '..node..' -> '..to
 end
 local function add(node,edge,first)
  local exits=nodes[node].exits
  for _,e in ipairs(exits) do assert(e.to~=edge.to,node..' already leads to '..edge.to) end
  if first then table.insert(exits,1,edge) else exits[#exits+1]=edge end
  log[#log+1]='add '..node..' -> '..edge.to..' x='..edge.x
 end
 drop('mond-road','dvalin-sky-arena')
 drop('dvalin-sky-arena','mond-road')
 add('dvalin-sky-arena',{to='sites-hunt-7111',x=795,arrivalX=2590,arrivalY=480,rideLabel='風龍廃墟・中央塔周辺へ戻る'})
 add('sites-hunt-7111',{to='dvalin-sky-arena',x=2590,arrivalX=772,arrivalY=480,rideLabel='中央塔の上段から風龍の空域へ'})
 drop('mond-road','anemo-approach')
 drop('anemo-approach','mond-road')
 add('anemo-approach',{to='mond-wp-8',x=60,arrivalX=760,arrivalY=480,rideLabel='望風山地の岩棚へ戻る'},true)
 add('mond-wp-8',{to='anemo-approach',x=760,arrivalX=60,arrivalY=480,rideLabel='岩棚の奥から無相の風へ'})
 drop('sumeru-field','tunigi-camp')
 drop('tunigi-camp','sumeru-field')
 drop('nod-field','nod-special-camp')
 drop('nod-special-camp','nod-field')
 drop('nod-quiet-rim','nod-town')
 for _,q in ipairs(graph.quests) do
  if q.id=='dvalin-weekly-commission' then
   local old='南の街道から風龍の空域へ。'
   assert(q.note:sub(1,#old)==old)
   q.note='風龍廃墟・中央塔周辺の東端から風龍の空域へ。'..q.note:sub(#old+1)
   log[#log+1]='quest note '..q.id
  elseif q.id=='anemo-commission' then
   assert(q.note=='風鳴りの広場、または本編入口の挑戦碑での討伐が対象。')
   q.note='望風山地の岩棚の奥にある風鳴りの広場、または挑戦入口の挑戦碑での討伐が対象。'
   log[#log+1]='quest note '..q.id
  end
 end
 return log
end
