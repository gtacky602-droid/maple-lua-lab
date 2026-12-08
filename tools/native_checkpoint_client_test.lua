return function(codec, text, newClient, checkpoint)
 local recordCount=9
 local cfg={records=recordCount,characters=1000}
 local calls={}
 game={ServerSignal=function(name)
  local args={}
  return {
   AddInt=function(_,v) args[#args+1]=v end,
   AddString=function(_,v) args[#args+1]=v end,
   SendSignal=function() calls[#calls+1]={name=name,args=args} end,
  }
 end}
 local function open()
  local scene={hooks={},messages={},restored=nil}
  function scene:RegisterServerSignalHandler(name,fn) self.hooks[name]=fn end
  function scene:UnregisterServerSignalHandler(name) self.hooks[name]=nil end
  local client=newClient(scene,codec,text,cfg,function(value) scene.restored=value;return true end,
   function(value) scene.messages[#scene.messages+1]=value end)
  client.update(1)
  assert(calls[#calls].name=='Maple_ArchiveLoad')
  return client,scene
 end

 local source,first=open()
 source.save(checkpoint)
 assert(#calls==1)
 first.hooks.Maple_ArchiveLoaded('',{0,0})
 assert(source.isReady())
 source.save(checkpoint)
 local packets={}
 for _=1,recordCount do
  source.update(.2)
  local call=calls[#calls]
  assert(call.name=='Maple_ArchiveStore')
  packets[#packets+1]=call.args
  assert(call.args[1]==1 and call.args[2]==#packets-1)
  assert(type(call.args[3])=='string' and utf8.len(call.args[3])<=cfg.characters)
 end
 source.update(4.2)
 assert(calls[#calls].args[1]==1 and calls[#calls].args[2]==0,'lost acknowledgement must resend same revision')
 first.hooks.Maple_ArchiveSaved('',{0})
 source.update(.2)
 assert(calls[#calls].args[2]==1,'wrong acknowledgement must not stop retry')
 first.hooks.Maple_ArchiveSaved('',{1})
 source.save(checkpoint)
 local sent=#calls
 source.update(2)
 assert(#calls==sent,'unchanged checkpoint must not be uploaded')

 local function deliver(target,packet)
  local args={}
  for i=2,#packet do args[#args+1]=packet[i] end
  target.hooks.Maple_ArchivePart('',args)
 end
 local receiver,second=open()
 second.hooks.Maple_ArchiveLoaded('',{1,1})
 for i=#packets,2,-1 do deliver(second,packets[i]) end
 deliver(second,packets[2])
 assert(not receiver.isReady(),'duplicate part cannot fill a missing part')
 deliver(second,packets[1])
 assert(receiver.isReady() and second.restored)
 assert(codec.encode(checkpoint)==codec.encode(second.restored))

 local rejected,third=open()
 third.hooks.Maple_ArchiveLoaded('',{1,1})
 packets[1][3]=packets[1][3]:sub(1,-4)..'xyz'
 for _,packet in ipairs(packets) do deliver(third,packet) end
 assert(not rejected.isReady() and not third.restored)
 sent=#calls
 rejected.save(checkpoint)
 rejected.update(8)
 assert(#calls==sent,'invalid data must not allow a new save')
 rejected.retryRead()
 rejected.update(1)
 assert(#calls==sent+1 and calls[#calls].name=='Maple_ArchiveLoad')
 rejected.close()
 assert(next(third.hooks)==nil)
 return true
end
