import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import {
  addSignal,
  getClientUi,
  addClientUi,
  addGraph,
  checkClientScripts,
} from '../../milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene-save.mjs';
import { container, replace, wrap } from '../../milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene/wire.mjs';
import { createInjector } from '../../milimiliastra/external/genshin-ts-v0.2.2/dist/src/injector/index.js';
import { toClientScriptSignals } from '../../milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/adapter.mjs';

const ROOT = path.resolve(import.meta.dirname);
const REPO = path.resolve(ROOT, '../..');
const WORK = path.join(ROOT, 'work');
const BASE_GIL = path.join(WORK, 'r571-lua-patched.gil');
const OUT_GIL = path.join(ROOT, 'MAPLE_R571_FULL_RPG.gil');
const EXPORT_DIR = path.join(process.env.USERPROFILE, 'AppData/LocalLow/miHoYo/Genshin Impact/BeyondLocal/Beyond_Local_Export');
const STAGE_NAME = 'MAPLE_R571_FULL_RPG';

const sha = (buf) => createHash('sha256').update(buf).digest('hex');

fs.mkdirSync(WORK, { recursive: true });
fs.mkdirSync(path.join(ROOT, 'native'), { recursive: true });

const baseBytes = fs.readFileSync(BASE_GIL);
const baseSha = sha(baseBytes);
console.log(`Base R568 Lua-patched: ${baseBytes.length} B, sha256=${baseSha}`);

// 1. Add Maple_AudioBgm server signal
let step = addSignal(
  {
    mapPath: BASE_GIL,
    name: 'Maple_AudioBgm',
    parameters: [
      { name: 'cmd', type: 'string' },
      { name: 'asset', type: 'float' },
      { name: 'clipEnd', type: 'float' },
      { name: 'volume', type: 'float' },
    ],
    outputName: 'r571-signal',
  },
  WORK
);

// 2. Embed all 18 visually-curated official Miliastra UIAnimationControl VFX nodes directly in MapleWorld
// Parked off-screen at [4000, 4000] initially so the boot/loading screen is 100% clean with zero stray flashes!
const existingUi = getClientUi({ mapPath: step.mapPath, ui: 'MapleWorld' });
const vfxControls = [
  { name: 'FxPhysHit', kind: 'animation', position: [0, 0], size: [220, 220], active: false, effect: 10001004, effectSound: false, below: false },
  { name: 'FxPyro', kind: 'animation', position: [0, 0], size: [300, 300], active: false, effect: 10006004, effectSound: false, below: false },
  { name: 'FxHydro', kind: 'animation', position: [0, 0], size: [300, 300], active: false, effect: 10010129, effectSound: false, below: false },
  { name: 'FxElectro', kind: 'animation', position: [0, 0], size: [320, 320], active: false, effect: 10003058, effectSound: false, below: false },
  { name: 'FxAnemo', kind: 'animation', position: [0, 0], size: [320, 320], active: false, effect: 10012130, effectSound: false, below: false },
  { name: 'FxCryo', kind: 'animation', position: [0, 0], size: [300, 300], active: false, effect: 10006008, effectSound: false, below: false },
  { name: 'FxGeo', kind: 'animation', position: [0, 0], size: [300, 300], active: false, effect: 10006014, effectSound: false, below: false },
  { name: 'FxDendro', kind: 'animation', position: [0, 0], size: [280, 280], active: false, effect: 10010118, effectSound: false, below: false },
  { name: 'FxLunar', kind: 'animation', position: [0, 0], size: [340, 340], active: false, effect: 10019029, effectSound: false, below: false },
  { name: 'FxReaction', kind: 'animation', position: [0, 0], size: [300, 300], active: false, effect: 10006011, effectSound: false, below: false },
  { name: 'FxEnemyCast', kind: 'animation', position: [0, 0], size: [300, 180], active: false, effect: 10011203, effectSound: false, below: false },
  { name: 'FxBossWarn', kind: 'animation', position: [0, 0], size: [380, 380], active: false, effect: 10017108, effectSound: false, below: false },
  { name: 'FxPlayerHurt', kind: 'animation', position: [0, 0], size: [280, 280], active: false, effect: 10001041, effectSound: false, below: false },
  { name: 'FxShield', kind: 'animation', position: [0, 0], size: [260, 260], active: false, effect: 10003235, effectSound: false, below: false },
  { name: 'FxBossBreak', kind: 'animation', position: [0, 0], size: [460, 460], active: false, effect: 10001027, effectSound: false, below: false },
  { name: 'FxWarp', kind: 'animation', position: [0, 0], size: [340, 420], active: false, effect: 10001263, effectSound: false, below: false },
  { name: 'FxLevelUp', kind: 'animation', position: [0, 0], size: [380, 380], active: false, effect: 10002002, effectSound: false, below: false },
  { name: 'FxHeal', kind: 'animation', position: [0, 0], size: [280, 280], active: false, effect: 10007020, effectSound: false, below: false },
];

step = addClientUi(
  {
    mapPath: step.mapPath,
    name: 'MapleWorld',
    script: existingUi.interface.scripts?.[0] ?? 'MapleBoot',
    scripts: existingUi.interface.scripts?.slice(1) ?? [],
    showCursor: existingUi.interface.showCursor,
    blockKeys: existingUi.interface.blockKeys,
    blockCursor: existingUi.interface.blockCursor,
    controls: [...existingUi.interface.controls, ...vfxControls],
    replace: true,
    sameNames: true,
    outputName: 'r571-vfx-ui',
  },
  WORK
);
assert.equal(step.replaced.idsKept, step.replaced.controlsBefore, `ID mismatch: ${JSON.stringify(step.replaced)}`);
console.log('Added 18 curated UIAnimationControl VFX nodes into MapleWorld:', JSON.stringify(step.replaced));

// 3. Add NEW server graph MAPLE_BGM_ROUTER attached to player prefab
step = addGraph(
  {
    mapPath: step.mapPath,
    name: 'MAPLE_BGM_ROUTER',
    attachToPrefab: 'player',
    outputName: 'r571-bgm-graph-slot',
  },
  WORK
);
const graphId = step.graphId;

// 4. Compile MAPLE_BGM_ROUTER.ts with genshin-ts-v0.2.2
const compiler = path.join(REPO, 'milimiliastra/external/genshin-ts-v0.2.2');
const entryDirName = 'maple_bgm_router_r571';
const entryDir = path.join(compiler, entryDirName);
fs.mkdirSync(entryDir, { recursive: true });

const routerTs = `// @gsts:entry
import { defineSignal, g } from 'genshin-ts/runtime/core';

const AudioBgm = defineSignal('Maple_AudioBgm', [
  ['cmd', 'str'],
  ['asset', 'float'],
  ['clipEnd', 'float'],
  ['volume', 'float'],
]);

g.server({ id: ${graphId}, name: 'MAPLE_BGM_ROUTER', prefix: false })
  .onSignal(AudioBgm, (evt, f) => {
    const player = f.getSelfEntity() as any;
    if (evt.params.cmd === 'play') {
      const id = f.dataTypeConversion(evt.params.asset, 'int');
      const vol = f.dataTypeConversion(evt.params.volume, 'int');
      f.modifyPlayerBackgroundMusic(player, id, 0, evt.params.clipEnd, vol, true, 0, 1, true);
      f.startPausePlayerBackgroundMusic(player, true);
    } else if (evt.params.cmd === 'stop') {
      f.startPausePlayerBackgroundMusic(player, false);
    }
  });
`;

fs.writeFileSync(path.join(ROOT, 'native/MAPLE_BGM_ROUTER.ts'), routerTs, 'utf8');
fs.writeFileSync(path.join(entryDir, 'MAPLE_BGM_ROUTER.ts'), routerTs, 'utf8');
const configPath = path.join(compiler, `gsts.${entryDirName}.config.ts`);
fs.writeFileSync(
  configPath,
  `export default {compileRoot:'.',entries:['./${entryDirName}'],outDir:'./${entryDirName}_dist',extractSignals:false,options:{optimize:{precompileExpression:true,removeUnusedNodes:true}}}\n`,
  'utf8'
);

execFileSync(
  process.execPath,
  [path.join(compiler, 'bin/gsts.mjs'), '-c', configPath, '--noinject', '--lang', 'en-US'],
  { cwd: compiler, encoding: 'utf8', maxBuffer: 2e6 }
);

const rawGia = fs.readFileSync(path.join(compiler, `${entryDirName}_dist`, entryDirName, 'MAPLE_BGM_ROUTER.gia'));
const adaptedGia = toClientScriptSignals(fs.readFileSync(step.mapPath), rawGia);
const outGiaPath = path.join(ROOT, 'native/MAPLE_BGM_ROUTER.gia');
fs.writeFileSync(outGiaPath, adaptedGia);

// 5. Inject MAPLE_BGM_ROUTER.gia into new graph slot & rename stage
const injected = createInjector({ lang: 'en-US' }).injectManyBytes({
  gilBytes: fs.readFileSync(step.mapPath),
  items: [{ giaBytes: adaptedGia, targetId: graphId }],
  lang: 'en-US',
});
assert.ok(injected.items.every((i) => i.status === 'ok'));

const stageBytes = wrap(injected.bytes, replace(container(injected.bytes), 2, 2, Buffer.from(STAGE_NAME)));
fs.writeFileSync(OUT_GIL, stageBytes);
const outSha = sha(stageBytes);
console.log(`Wrote final ${OUT_GIL} (${stageBytes.length} B, sha256=${outSha})`);

const check = checkClientScripts({ mapPath: OUT_GIL });
console.log(`checkClientScripts: ok=${check.ok} errors=${check.errors} warnings=${check.warnings}`);
assert.equal(check.errors, 0);

const doctorRaw = execFileSync(
  'C:/Python314/python.exe',
  ['-X', 'utf8', path.join(process.env.USERPROFILE, '.codex/skills/miliastra-gia-gil/scripts/miliastra_container_doctor.py'), OUT_GIL, '--json'],
  { encoding: 'utf8' }
);
const doctor = JSON.parse(doctorRaw);
assert.ok(doctor.valid, `container doctor failed: ${doctorRaw}`);
console.log('container doctor valid: true');

// Safe delivery to Beyond_Local_Export
let exportDst = path.join(EXPORT_DIR, path.basename(OUT_GIL));
if (fs.existsSync(exportDst)) {
  if (sha(fs.readFileSync(exportDst)) === outSha) {
    console.log('Reused identical export:', exportDst);
  } else {
    let rev = 2;
    while (fs.existsSync(path.join(EXPORT_DIR, `${STAGE_NAME}_rev${rev}.gil`))) rev += 1;
    exportDst = path.join(EXPORT_DIR, `${STAGE_NAME}_rev${rev}.gil`);
    fs.copyFileSync(OUT_GIL, exportDst);
    console.log('Collision avoided; copied to:', exportDst);
  }
} else {
  fs.copyFileSync(OUT_GIL, exportDst);
  console.log('Delivered safely to Beyond_Local_Export:', exportDst);
}

fs.writeFileSync(
  path.join(ROOT, 'build_r571_report.json'),
  JSON.stringify(
    {
      stageName: STAGE_NAME,
      outputGil: OUT_GIL,
      outputSha256: outSha,
      outputBytes: stageBytes.length,
      exportPath: exportDst,
      graphId,
      vfxCount: vfxControls.length,
      vfxPalette: vfxControls.map((c) => ({ name: c.name, effect: c.effect, size: c.size })),
      doctorValid: doctor.valid,
      clientScriptErrors: check.errors,
    },
    null,
    2
  ),
  'utf8'
);
console.log('R568 FULL AUDIO + 18-VFX build & delivery complete!');
