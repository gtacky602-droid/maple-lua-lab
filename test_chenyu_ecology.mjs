import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const lua=JSON.parse(await fs.readFile('evidence/chenyu-ecology-lua.json','utf8'));
const out='work/chenyu-ecology';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chrome',headless:true});
const page=await browser.newPage({viewport:{width:1240,height:900}});
const drive=waypointDriver(page,nodes);
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const proof={};
try{
  await page.goto(process.env.LAB_URL||'http://127.0.0.1:51398/');
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#importSave').setInputFiles('work/chenyu-west-terrain-fixture.json');
  await drive.waitNode('chenyu-camp');
  for(const number of [64827,64828,64829]){
    const host='liyue-wp-'+number, stage='branch-hunt-'+number;
    const expected=lua.visits.find(row=>row.stage===stage).arts;
    await drive.warp(host);
    await drive.cross(stage);
    await page.locator('#game').click();
    await page.keyboard.press('KeyM');
    const link=page.locator('#atlasFieldEnemyGuide');
    await link.waitFor();
    assert.match(await link.innerText(),/36体/);
    const [guide]=await Promise.all([page.waitForEvent('popup'),link.click()]);
    try{
      guide.on('pageerror',error=>errors.push(error.message));
      await guide.locator('#scope').waitFor();
      const options=guide.locator('#species option');
      await options.first().waitFor({state:'attached'});
      const shown=Object.fromEntries(await options.evaluateAll(rows=>
        rows.map(row=>[row.value,Number(row.textContent.match(/入場時 (\d+)体/)?.[1])])));
      assert.deepEqual(shown,expected);
      const renders={};
      for(const [art,count] of Object.entries(expected)){
        await guide.selectOption('#species',art);
        await guide.waitForFunction(art=>document.getElementById('source').dataset.art===art,art);
        assert.match(await guide.locator('#count').innerText(),new RegExp('入場時に'+count+'体出現'));
        const painted=await guide.locator('.art canvas').evaluateAll(layers=>layers.map(canvas=>{
          const pixels=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
          return pixels.some((alpha,i)=>i%4===3&&alpha>0);
        }));
        assert.deepEqual(painted,[true,true,true]);
        renders[art]=await guide.locator('#drawCost').innerText();
        if(number===64828&&art==='hydro-slime'){
          await guide.locator('main').screenshot({path:`${out}/ferry-sprite-comparison.png`});
        }
      }
      assert.equal(await guide.locator('#error').innerText(),'');
      proof[stage]={population:shown,comparison:renders};
    }finally{await guide.close();}
    await page.keyboard.press('Escape');
    await page.locator('#worldAtlas').waitFor({state:'hidden'});
    await drive.cross(host);
  }
  assert.deepEqual(errors,[]);
  await fs.writeFile('evidence/chenyu-ecology-browser.json',JSON.stringify({fields:proof,errors},null,2)+'\n');
  console.log('Chrome opened three ordinary hunt guides from the live M map and drew every listed sprite.');
}finally{await browser.close();}
