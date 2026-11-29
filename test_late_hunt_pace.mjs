import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs/promises';
import { chromium } from 'playwright';
import { waypointDriver } from './tools/browser_waypoint_test.mjs';

const work = 'work/late-hunt-pace';
const output = work + '/browser';
const standardUrl = process.env.LAB_URL || 'http://127.0.0.1:51614/';
const trialUrl = process.env.LAB_LATE_TRIAL_URL || 'http://127.0.0.1:51615/';
const seeds = JSON.parse(await fs.readFile(process.argv[2], 'utf8'));
const proof = JSON.parse(await fs.readFile(work + '/standard.json', 'utf8'));
const graph = JSON.parse(await fs.readFile('content/story-graph.json', 'utf8'));
const nodes = Object.fromEntries(graph.nodes.map(node => [node.id, node]));
const trial = JSON.parse(await fs.readFile('content/hunt-pace-trial.json', 'utf8')).lateFields;
await fs.mkdir(output, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-accelerated-2d-canvas'] });

async function sample(field, seed, mode) {
  const combined = mode === 'combined';
  const url = combined ? trialUrl : standardUrl;
  const page = await browser.newPage({ viewport: { width: 1240, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const drive = waypointDriver(page, nodes, { walkTimeout: 25000 });
  const live = () => page.evaluate(() => {
    const f = window.lab.frame;
    const a = f.actors.find(a => a.id === f.active);
    return { t: f.t, level: f.progression.level, kills: f.kills, exp: f.progression.killXp,
      atk: f.actors.map(a => a.atk), x: a.x, active: f.active, auto: f.auto,
      node: f.story.node, placed: f.total, returns: f.returns };
  });
  const holdUntil = tick => page.waitForFunction(t => window.lab.frame.t >= t, tick, { timeout: 30000 });

  try {
    await page.goto(url);
    await page.waitForFunction(() => window.lab?.frame);
    const info = await (await page.request.get(new URL('api/lab-info', url).href)).json();
    assert.equal(info.huntPaceTrial || null, combined ? 'late-combined' : null);
    await page.locator('#importSave').setInputFiles(seed.file);
    await page.waitForFunction(({ node, level, total }) => {
      const f = window.lab.frame;
      return f.story.node === node && f.progression?.level === level && f.progression.total === total;
    }, { node: seed.node, level: seed.level, total: seed.total });
    const note = page.locator('#huntPaceTrial');
    if (combined) {
      assert.match(await note.innerText(), /終盤の狩りの比較試作・再出現間隔と自動巡回.*対象は氷の切通し・凍てた坑口・稜線の段丘/);
    }
    for (const stage of field.entryRoute) await drive.cross(stage);
    await drive.walk(265);
    const entry = await live();
    assert.equal(entry.level, seed.level);
    assert.equal(entry.node, field.stage);
    assert.equal(entry.placed, 28);
    assert.equal(entry.auto, false);

    if (combined) {
      assert.match(await note.innerText(), /終盤の狩りの比較試作・再出現間隔と自動巡回.*再出現 24秒.*自動戦闘で狩場を往復/);
      assert.ok(await page.locator('#expRanking').isHidden());
      const rejected = await page.request.post(new URL('api/frame', url).href, { data: { rankedStart: true, steps: 0 } });
      assert.equal(rejected.status(), 400);
    } else {
      assert.ok(await note.isHidden());
    }

    await page.locator('#game').click();
    if (mode !== 'normal') {
      await page.locator('#auto').click();
      await page.waitForFunction(() => window.lab.frame.auto);
    }
    const start = await live();
    let end, east, returned;
    if (combined) {
      const [left, right] = trial[field.stage].patrol;
      await page.waitForFunction(x => {
        const f = window.lab.frame;
        return f.auto && f.actors.find(a => a.id === f.active).x >= x - 15;
      }, right, { timeout: 60000 });
      east = await live();
      await page.locator('.game').screenshot({ path: `${output}/${field.stage}-combined-east.png` });
      await page.waitForFunction(x => {
        const f = window.lab.frame;
        return f.auto && f.actors.find(a => a.id === f.active).x <= x + 22;
      }, left, { timeout: 60000 });
      returned = await live();
      await holdUntil(start.t + 20);
      end = await live();
    } else if (mode === 'auto') {
      await holdUntil(start.t + 20);
      end = await live();
      await page.locator('.game').screenshot({ path: `${output}/${field.stage}-standard-auto.png` });
    } else {
      let direction = 'KeyD';
      await page.keyboard.down('KeyJ');
      await page.keyboard.down(direction);
      try {
        do {
          end = await live();
          const next = end.x >= 1480 ? 'KeyA' : end.x <= 230 ? 'KeyD' : direction;
          if (next !== direction) {
            await page.keyboard.up(direction);
            await page.keyboard.down(next);
            direction = next;
          }
          await holdUntil(end.t + 0.2);
        } while (end.t < start.t + 20);
      } finally {
        await page.keyboard.up(direction);
        await page.keyboard.up('KeyJ');
      }
      await page.locator('.game').screenshot({ path: `${output}/${field.stage}-normal.png` });
    }
    assert.equal(end.node, field.stage);
    assert.equal(end.returns, start.returns);
    assert.ok(end.kills > start.kills && end.exp > start.exp);
    assert.equal(end.auto, mode !== 'normal');
    if (combined) {
      await page.locator('#auto').click();
      await page.waitForFunction(() => !window.lab.frame.auto);
    }
    assert.deepEqual(errors, []);
    return { start, end, ...(combined ? { east, returned } : {}),
      kills: end.kills - start.kills, exp: end.exp - start.exp };
  } finally {
    await page.close();
  }
}

try {
  const fields = [];
  for (const field of proof.fields) {
    const seed = seeds.find(row => row.level === field.start.level);
    const raw = await fs.readFile(seed.file);
    assert.equal(createHash('sha256').update(raw).digest('hex'), field.seedSha256);
    assert.equal(seed.sha256, field.seedSha256);
    seed.total = JSON.parse(raw).progression.total;
    const [normal, auto, combined] = await Promise.all(['normal', 'auto', 'combined'].map(mode => sample(field, seed, mode)));
    for (const key of ['atk', 'level', 'active', 'placed']) {
      assert.deepEqual(normal.start[key], auto.start[key], field.stage + ' ' + key);
      assert.deepEqual(auto.start[key], combined.start[key], field.stage + ' ' + key);
    }
    fields.push({ stage: field.stage, seedSha256: field.seedSha256, normal, auto, combined });
    console.log(field.stage + ' Chrome: regular input, auto combat and experimental patrol passed.');
  }
  await fs.writeFile(output + '/results.json', JSON.stringify({ seconds: 20, fields }, null, 2) + '\n');
} finally {
  await browser.close();
}
