import assert from 'node:assert/strict';
import {poseChunks,installPoseReference,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// Primal Fire's twelve body poses (#536) and the swords held at each pose's sigil orbs (#546)
// for the packed stage. The pictures are main's assets/primal-weekly-<pose>-sprites-v1.json.
// WG01/WG02 and the wings pose draw the body from h32c16 (foreground budget), the rest from h48c32.
// Hit timing, zones, damage and the attack-colour drawing are not touched.

export const PRIMAL_POSES=['ready','swing','raise','thrust','spread','cross','wings','mist','join','swallow','collapse','rise'];

export function primalPoseChunks(lab) {
  return poseChunks(lab,'primalWeeklyPoseArt',Object.fromEntries(PRIMAL_POSES.map(p=>[p,`primal-weekly-${p}-sprites-v1.json`])),-44001);
}

// MapleInit005: C.primalWeeklyArt keeps idle (the wings are sized from it) and gains the poses.
export function installPrimalPoseReference(source) {
  return installPoseReference(source,'refs[530]={["idle"]=art[784]}\n','primalWeeklyPoseArt',PRIMAL_POSES);
}

// MapleLogic011, packed weekly-primal-fire: main's poseSteps/primalBodyPose (#536) and handAnchors/
// primalHand (#546). The packed body has no lean or dip shear (main's drawBracedBoss with lean=dip=0
// is the plain draw the packed module already uses), so a hand is the anchor scaled from the coil
// bottom. Names: bl=blade, F=rect, aW=slump, ab=wing height, bc=lift, J=ember, A=violet.
export function installPrimalPoseController(source, canonical) {
  return editModule(source,'weekly-primal-fire',module=>{
  let s=module;
  assert(!s.includes('primalBodyPose'));
  const start=' local poseSteps={', stop=' function C.primalBodyPose(c)';
  assert.equal(canonical.split(start).length,2);
  const tableEnd=canonical.indexOf(' function C.primalOpeningWings(spec)');
  assert(tableEnd>canonical.indexOf(start));
  const helpers=canonical.slice(canonical.indexOf(start),tableEnd)
    .replace(/  local sx,sy=C\.stygianGrip\(lean,dip,h,-dy\)\n  return x\+dx\+sx,y\+dy\+sy\n/,'  return x+dx,y+dy\n')
    .replace('function C.primalHand(pose,side,x,y,h,lean,dip)','function C.primalHand(pose,side,x,y,h)')
    .replace(' -- Screen point of one hand of `pose` drawn by drawBracedBoss at (x,y) with box height h:\n -- the same pixel scale, pivot and lean/dip shear as the body picture.\n',
      ' -- Screen point of one hand of `pose` drawn at (x,y) with box height h: the same pixel scale\n -- and pivot as the body picture (the packed body is drawn without a lean or dip shear).\n');
  assert(!helpers.includes('drawBracedBoss'));
  assert(helpers.includes(stop) && helpers.includes(' local handAnchors={') && helpers.includes('return x+dx,y+dy\n'));
  assert(!helpers.includes('stygianGrip'));
  const edit=(a,b)=>{s=replaceOnce(s,a,b);};
  // #546: the sheet draws the sigil orb, so the blade loses its hilt and starts 20 px out.
  edit('local function bl(F,x,y,bw,bc,K,bm,S)\nF(x-10,y-5,20,11,bm);F(x-3,y-7,7,15,K)\nfor n=1,S do\nlocal a,b=x+bw*n*5,y-bc*n*4\n',
    'local function bl(F,x,y,bw,bc,K,bm,S)\nlocal gap=20/math.sqrt(25+16*bc*bc)-1\nfor n=1,S do\nlocal a,b=x+bw*(n+gap)*5,y-bc*(n+gap)*4\n');
  edit(' local function wings(rect,art,x,y,h,tick,lift,opacity,camera,c)\n',helpers+' local function wings(rect,art,x,y,h,tick,lift,opacity,camera,c)\n');
  // WG01/WG02 keep drawing the body from h32c16, now the h32c16 of the pose shown. The open-wing
  // pose (WG12, WG14) is the widest; it is drawn from h32c16 too so that the arena's grid width
  // stays within one step of R538 (432 px at h48c32 fell to 384 px).
  edit(' local orbArt\n local function orbBody(art)\n  if orbArt then return orbArt end\n  local src=art.profiles.h32c16\n  orbArt={profiles={legacy=src}}\n  return orbArt\n end\n',
    ' local orbArt={}\n local function orbBody(art)\n  if orbArt[art] then return orbArt[art] end\n  local src=art.profiles.h32c16\n  orbArt[art]={profiles={legacy=src}}\n  return orbArt[art]\n end\n');
  edit("C.drawFieldDisplayArt(aV,wingArt,e.x-s.camera,e.y,ab,bQ,bd,false,nil,nil,wingOpacity)\nif c and (c.key=='WG01' or c.key=='WG02') and bQ~='rect' then\n local d=aV.draws[#aV.draws]\n C.nativeWeeklyPoseTiles[d]=orbBody(wingArt)\nend\nbl(bu,e.x-82,e.y-125+36*aW,-1,bc,J,'#af4f38',13)\n",
    "-- All twelve poses share the sheet's coil bottom and pixel scale, so each is drawn at its own\n"
    +"-- box height relative to the flame-sword stance and is not squashed by the slump (main #536).\n"
    +"local pose=C.primalBodyPose(c)\nlocal body=C.primalWeeklyArt[pose]\n"
    +"local bodyHeight=(314+(not c and math.floor(3*math.sin(w.clock/16)) or 0))*body.box[4]/C.primalWeeklyArt.ready.box[4]\n"
    +"C.drawFieldDisplayArt(aV,body,e.x-s.camera,e.y,bodyHeight,bQ,bd,false,nil,nil,wingOpacity)\n"
    +"if bQ~='rect' then\n local d=aV.draws[#aV.draws]\n C.nativeWeeklyPoseTiles[d]=(pose=='wings' or (c and (c.key=='WG01' or c.key=='WG02'))) and orbBody(body) or body\nend\n"
    +"-- Swords follow the sigil orbs of the pose drawn this tick (main #546).\n"
    +"local hx,hy=C.primalHand(pose,-1,e.x,e.y,bodyHeight)\nbl(bu,hx,hy,-1,bc,J,'#af4f38',13)\n");
  edit('bl(bu,e.x+46,e.y-108+32*aW,1,bc,A,\'#7047b2\',S)\n',
    'local vx,vy=C.primalHand(pose,1,e.x,e.y,bodyHeight)\nbl(bu,vx,vy,1,bc,A,\'#7047b2\',S)\n');
  return s;
  });
}
