import assert from 'node:assert/strict';
import {checkpointRecords,fragmentCharacters} from './checkpoint-server.mjs';

export function addCheckpointView(source, codec, text, client) {
  const config = `{records=${checkpointRecords},characters=${fragmentCharacters}}`;
  const setup = `
local archive,saveMessage=nil,''
local archiveAge,saveAt,noticeUntil=0,0,0
local ArchiveCodec=(function()
${codec}
end)()
local ArchiveClient=(function()
${client}
end)()
local ArchiveText=(function()
${text}
end)()
`;
  const connect = `
local function slotsValid(values,count,allowItems)
 if type(values)~='table' or #values~=count then return false end
 for i=1,count do
  local key=values[i]
  if not (math.type(key)=='integer' and key>=1 and key<=#skillMenu)
    and not (allowItems and (key=='small' or key=='large' or key=='macro')) then return false end
 end
 return true
end
local function restoreCheckpoint(checkpoint)
 if checkpoint.version~=1 or type(checkpoint.story)~='table' or checkpoint.story.active~=true
  or type(checkpoint.progression)~='table' then return false end
 local options=checkpoint.nativeOptions
 if options then
  if type(options)~='table' or math.type(options.small)~='integer' or options.small<0
   or math.type(options.large)~='integer' or options.large<0 or not slotsValid(options.slots,8,true)
   or (options.sequence and not slotsValid(options.sequence,3,false))
   or (options.packDay and math.type(options.packDay)~='integer') then return false end
 end
 local ok,restored=pcall(C.restore,checkpoint,8)
 if not ok or not restored or not restored.progression or not C.setContentLevelCap(restored,80) then return false end
 s=restored
 if options then
  potionCounts.small,potionCounts.large=options.small,options.large
  hud.slots,hud.sequence,hud.packDay=options.slots,options.sequence,options.packDay
  hud.wasd=options.wasd==true
  guide()
 end
 pendingBackground=nil
 return true
end
archive=ArchiveClient(ctx.owner,ArchiveCodec,ArchiveText,${config},restoreCheckpoint,function(value)
 saveMessage=value
 noticeUntil=archiveAge+3
end)
`;
  const capture = `
archiveAge=archiveAge+dt
archive.update(dt)
if not archive.isReady() then
 paintClock=paintClock+dt
 if paintClock>=.1 then paintClock=0;redraw()end
 return
end
if archiveAge>=saveAt and not hud.practiceReturn then
 saveAt=archiveAge+2
 local checkpoint=C.checkpoint(s)
 if checkpoint then
  checkpoint.nativeOptions={
   small=potionCounts.small,large=potionCounts.large,slots=hud.slots,sequence=hud.sequence,
   packDay=hud.packDay,wasd=hud.wasd==true,
  }
  archive.save(checkpoint)
 end
end
`;

  const edits = [
    ['local s,input,ui=nil,{},{}','local s,input,ui=nil,{},{}\n'+setup],
    ['ctl:AddCursorEventListener(Enum.CursorEventType.CursorClick,fn)',
     'ctl:AddCursorEventListener(Enum.CursorEventType.CursorClick,function(...)\n if archive and archive.isReady() then return fn(...) end\nend)'],
    ['ctx.owner.object:AddKeyEventListener(Enum.KeyEventType[event],function()fn();return true end)',
     `ctx.owner.object:AddKeyEventListener(Enum.KeyEventType[event],function()
 if archive and archive.isReady() then fn()
 elseif archive and event=='KeyboardDropKeyDown' then archive.retryRead() end
 return true
end)`],
    ['local function openSection(target)','local function openSection(target)\n if not archive or not archive.isReady() then return end'],
    ['local function slot(i)','local function slot(i)\n if not archive or not archive.isReady() then return end'],
    ["if not workshop and not hud.config and s.t<potionUntil then say('Notice',potionMessage)end",
     "if not workshop and not hud.config and s.t<potionUntil then say('Notice',potionMessage)end\nif archive and (not archive.isReady() or (archiveAge<noticeUntil and not menuOpen)) then say('Notice',saveMessage)end"],
    ["s=C.new(8);C.action(s,'story_start');C.setContentLevelCap(s,80);ctx.owner:EnableUpdate(true);redraw()",
     "s=C.new(8);C.action(s,'story_start');C.setContentLevelCap(s,80)\n"+connect+"\nctx.owner:EnableUpdate(true);redraw()"],
    ["if not s or type(dt)~='number'or dt<=0 then return end",
     "if not s or type(dt)~='number'or dt<=0 then return end\n"+capture],
    ['ctx.start=start;ctx.update=update','ctx.start=start;ctx.update=update\nctx.destroy=function() if archive then archive.close() end end'],
  ];
  for (const [before,after] of edits) {
    assert.equal(source.split(before).length,2,'Unrecognized MapleView anchor '+before);
    source=source.replace(before,after);
  }
  return source;
}
