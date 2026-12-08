return function(owner, codec, text, config, restore, notice)
 local archive={}
 local parts,partCount={},0
 local ready,closed=false,false
 local revision,pending,last=0,nil,nil
 local readAge,readAttempts=0,0
 local readRevision=nil

 local function resetRead()
  readAge,readAttempts=0,0
  parts,partCount={},0
  readRevision=nil
  notice('保存データを確認中')
 end

 local function readFailed(message)
  closed=true
  notice(message..'　Xで再試行')
 end

 local function completeRead()
  if not readRevision or partCount~=config.records or ready or closed then return end
  local bytes=text.decode(parts,config.records,config.characters)
  local checkpoint=codec.decode(bytes)
  if not checkpoint or not restore(checkpoint) then
   return readFailed('保存データを復元できません')
  end
  revision,last=readRevision,bytes
  ready=true
  notice('保存した進行を復元しました')
 end

 owner:RegisterServerSignalHandler('Maple_ArchivePart',function(_,params)
  if ready or closed then return end
  local index=math.tointeger(params[1])
  if not index or index<0 or index>=config.records then return end
  local fragment=params[2]
  if type(fragment)~='string' or #fragment>config.characters*3 then return end
  if not parts[index+1] then partCount=partCount+1 end
  parts[index+1]=fragment
  completeRead()
 end)
 owner:RegisterServerSignalHandler('Maple_ArchiveLoaded',function(_,params)
  if ready or closed then return end
  local status,savedRevision=params[1],math.tointeger(params[2])
  if status==0 then
   ready=true
   notice('新規進行')
  elseif status==1 and savedRevision and savedRevision>0 then
   readRevision=savedRevision
   completeRead()
  else
   readFailed('保存データを読み取れません')
  end
 end)
 owner:RegisterServerSignalHandler('Maple_ArchiveSaved',function(_,params)
  if not pending or params[1]~=pending.revision then return end
  revision=pending.revision
  last=pending.bytes
  pending=nil
  notice('進行の保存を受け付けました')
 end)

 function archive.isReady() return ready end

 function archive.retryRead()
  if not ready and closed then
   closed=false
   resetRead()
  end
 end

 function archive.update(dt)
  if not ready then
   if closed then return end
   readAge=readAge+dt
   if readAge<(readAttempts==0 and 1 or 5) then return end
   if readAttempts>=4 then return readFailed('保存データへの接続を確認できません') end
   readAttempts=readAttempts+1
   readAge=0
   parts,partCount,readRevision={},0,nil
   game.ServerSignal('Maple_ArchiveLoad'):SendSignal()
   return
  end
  if not pending then return end
  pending.age=pending.age+dt
  if pending.next>=config.records then
   if pending.age<4 then return end
   pending.next=0
  end
  if pending.age<.18 then return end
  local signal=game.ServerSignal('Maple_ArchiveStore')
  signal:AddInt(pending.revision)
  signal:AddInt(pending.next)
  signal:AddString(pending.parts[pending.next+1])
  pending.next,pending.age=pending.next+1,0
  signal:SendSignal()
 end

 function archive.save(checkpoint)
  if not ready or pending or not checkpoint then return end
  local bytes,reason=codec.encode(checkpoint)
  if not bytes then
   print('MAPLE_ARCHIVE_ENCODE '..tostring(reason))
   return notice('進行の保存データを作れません')
  end
  if bytes==last then return end
  local fragments=text.encode(bytes,config.records,config.characters)
  if not fragments then return notice('今回の進行を保存できません　保存容量を確認してください') end
  if revision>=2147483647 then return notice('今回の進行を保存できません　保存番号が上限です') end
  pending={revision=revision+1,bytes=bytes,parts=fragments,next=0,age=0}
 end

 function archive.close()
  for _,name in ipairs({'Maple_ArchivePart','Maple_ArchiveLoaded','Maple_ArchiveSaved'}) do
   owner:UnregisterServerSignalHandler(name)
  end
 end

 resetRead()
 return archive
end
