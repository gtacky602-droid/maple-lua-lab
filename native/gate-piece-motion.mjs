import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export function installGatePieceMotion(source){
  const web=readFileSync(new URL('../weekly-gate.lua',import.meta.url),'utf8');
  const start=web.indexOf(' local function stepBoots(');
  const end=web.indexOf(' local function piece(',start);
  assert.ok(start>=0 && end>start);
  const helpers=web.slice(start,end);
  function insert(anchor,rep){
    assert.equal(source.split(anchor).length,2,anchor);
    source=source.replace(anchor,()=>rep);
  }
  insert('local function bm(A,x,y,az,bN)',helpers+'local function bm(A,x,y,az,bN)');
  insert("else bm(aY,x,e.y,az,w.phase=='active')end","else stepBoots(aY,c,e,x,e.y);bm(aY,x,e.y,az,w.phase=='active')end");
  const prepend='table.move(f.draws,1,#f.draws,#aX.draws+1,aX.draws);f.draws=aX.draws';
  insert(prepend,'chessEscort(aY,c,w,spec)\n'+prepend);
  return source;
}
