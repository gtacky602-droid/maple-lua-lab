// Freeze a real Lua frame in the normal Web client so the exact warning is legible.
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=fileURLToPath(new URL('../',import.meta.url));
const script=`
import sys,json
sys.path.insert(0,'tools')
from audit_boss_reaction_routes import start,step,C
from runtime import native
s,r,a=start('WM08',on_upper=True)
for _ in range(60): step(s)
f=native(C.frame(s,'rect','standard'))
assert f['weeklyBoss']['falseMoon']['tick']==60 and a.y==339
for node in f['storyGraph']['nodes']:
    if not node['exits']: node['exits']=[]
from coop_rooms import CoopRooms
f.update(session='geometry',lua_ms=0,lua_kb=0,coop=CoopRooms().view(dict(state=s,core=C,rank_player=False)))
print(json.dumps(f))
`;
const frame=execFileSync(process.env.PYTHON||'python',['-X','utf8','-c',script],{cwd:root,maxBuffer:16*1024*1024});
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1240,height:940}});
 await page.route('https://geometry.local/**', async route=>{
  const url=new URL(route.request().url());
  if(url.pathname==='/api/frame')return route.fulfill({contentType:'application/json',body:frame});
  let name=decodeURIComponent(url.pathname.slice(1))||'index.html';
  const resource=path.resolve(root,name);
  if(!resource.startsWith(root))return route.abort();
  try{await route.fulfill({path:resource});}catch{await route.fulfill({status:404,body:''});}
 });
 page.on('pageerror',error=>console.error(error.message));
 await page.goto('https://geometry.local/');
 const hint=page.locator('#weeklyFalseMoonHint');
 try{await hint.waitFor({state:'visible',timeout:10000});}
 catch(error){console.error(await page.locator('#status').textContent());throw error;}
 assert.match(await hint.innerText(),/床へ降りて左の柱の青い枠へ.*衝撃まで5(?:\.0)?秒/);
 const game=page.locator('.game');
 const box=await game.boundingBox(),cue=await hint.boundingBox();
 assert.ok(cue.x>=box.x&&cue.x+cue.width<=box.x+box.width+1&&cue.y>=box.y&&cue.y+cue.height<=box.y+box.height+1);
 await game.screenshot({path:path.join(root,'evidence/boss-geometry/WM08-upper-cue-t60.png')});
 console.log(await hint.innerText());
}finally{await browser.close();}
