import assert from 'node:assert/strict';

export function installBossSoloCapture(view, seeds, driver) {
  function once(before,after) {
    assert.equal(view.split(before).length,2,'capture view anchor changed');
    view=view.replace(before,()=>after);
  }
  const swap="bind('KeyboardDropKeyDown',function()if hud.wasd then swapParty() else attack() end end)";
  once(swap,seeds+'\n'+driver+"\nbind('KeyboardDropKeyDown',function()bossCaptureSelect((ctx.bossCaptureIndex or 0)%#bossCaptureCases+1) end)");
  once("listen('Preset',function()\n if workshop then return end",
    "listen('Preset',function()\n if ctx.bossCaptureSelect then ctx.bossCaptureSelect(ctx.bossCaptureIndex or 1);return end\n if workshop then return end");
  const archiveStart="archive=ArchiveClient(ctx.owner,ArchiveCodec,ArchiveText,{records=9,characters=500},restoreCheckpoint,function(value)";
  const begin=view.indexOf(archiveStart);
  assert.ok(begin>=0);
  const end=view.indexOf('\nend)\n',begin);
  assert.ok(end>begin);
  once(view.slice(begin,end+6),"archive={isReady=function()return true end,update=function()end,retryRead=function()end,close=function()end,save=function()end}\nsaveAt=math.huge");
  once('ctx.owner:EnableUpdate(true);redraw()', "ctx.owner:EnableUpdate(true);redraw()\nctx.owner.object:GetChild('Guide2').text='ボス撮影 23戦　Xで第1戦　　進行セーブへの書き込みなし'");
  return view;
}
