import assert from 'node:assert/strict';

export const tierValues=[4096,4608,5120,5632,6144];

export function backgroundAt(source,tier){
 const stem=source.replace(/-background-v1\.png$/,'');
 if(!tier||tier===6144)return {file:tier?stem+'-native-preview-v1.png':source,crop:null};
 const index=tierValues.indexOf(tier);
 assert.ok(index>=0);
 return {file:stem+'-native-tiers-v1.webp',crop:[512*(index%2),288*Math.floor(index/2),512,288]};
}

export async function instrumentSceneryDraws(page){
 await page.addInitScript(()=>{
  const original=CanvasRenderingContext2D.prototype.drawImage;
  window.sceneryDraws={};
  CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
   original.call(this,image,...args);
   const id=this.canvas.id;
   if(['game','png','rect','duelPng','duel32','duel16'].includes(id)&&image.src&&args.at(-2)===1160&&args.at(-1)===540){
    window.sceneryDraws[id]={file:new URL(image.src).pathname.split('/').pop(),crop:args.length===8?args.slice(0,4):null};
   }
  };
 });
}

export async function waitForDraw(page,canvas,expected){
 await page.waitForFunction(({canvas,expected})=>{
  const draw=window.sceneryDraws[canvas];
  return draw?.file===expected.file&&JSON.stringify(draw.crop)===JSON.stringify(expected.crop);
 },{canvas,expected});
}
