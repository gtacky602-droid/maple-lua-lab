import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const manifestPath = process.argv[2] || 'evidence/standard-campaign-checkpoints.json';
const output = process.argv[3] || 'work/standard-campaign-checkpoints-browser.json';
const report = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(report.profile, 'standard');
assert.ok(report.checkpoints.length > 0 && report.checkpoints.every(checkpoint => checkpoint.saveFile),
  'Run the Lua campaign replay before checking its checkpoints in Chrome.');
assert.equal(report.worldGraphSha256, digest(await fs.readFile('content/story-graph.json')));

const browser = await chromium.launch({ headless: true, channel: 'chrome' });
const page = await browser.newPage({ viewport: { width: 1240, height: 920 } });
const errors = [];
const verified = [];
page.on('pageerror', error => errors.push(error.message));

async function waitForCheckpoint({ level, arrival, totalExp }) {
  await page.waitForFunction(({ level, arrival, totalExp }) => {
    const { progression, story } = window.lab?.frame || {};
    return progression?.level === level && progression.total === totalExp && story?.node === arrival;
  }, { level, arrival, totalExp });
}

async function readThroughSaveButton() {
  await page.locator('#saveProgress').click();
  await page.waitForFunction(() => document.getElementById('saveStatus').textContent.includes('保存しました'));
  return page.evaluate(() => JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
}

try {
  await page.goto(process.env.LAB_URL || 'http://127.0.0.1:8971/');
  await page.waitForFunction(() => window.lab?.frame);
  for (const checkpoint of report.checkpoints) {
    const { saveFile, saveSha256, level, arrival, completedQuests } = checkpoint;
    const input = await fs.readFile(saveFile);
    assert.equal(digest(input), saveSha256, saveFile);
    const earned = JSON.parse(input);
    await page.locator('#importSave').setInputFiles(saveFile);
    await waitForCheckpoint(checkpoint);
    await page.reload();
    await page.waitForFunction(() => window.lab?.frame);
    await page.locator('#loadProgress').click();
    await waitForCheckpoint(checkpoint);
    assert.match(await page.locator('#progressionStatus').textContent(), new RegExp(`共通Lv ${level}(?![0-9])`));

    const reloaded = await readThroughSaveButton();
    for (const key of ['progression', 'inventory', 'weapons', 'endgame', 'companion']) {
      assert.deepEqual(reloaded[key], earned[key], `Lv${level} ${key}`);
    }
    assert.deepEqual(reloaded.story.quests, earned.story.quests, `Lv${level} quests`);
    const reports = Object.values(reloaded.story.quests).filter(quest => quest.status === 'complete').length;
    assert.equal(reports, completedQuests, `Lv${level} completed reports`);
    verified.push({ level, arrival, saveSha256, completedQuests: reports,
      equippedArtifacts: reloaded.inventory.items.filter(item => item.owner > 0).length,
      companion: reloaded.companion });
    console.log(`Chrome restored Lv${level} at ${arrival}, with ${reports} completed reports.`);
  }
  assert.deepEqual(errors, []);
  await fs.mkdir(path.dirname(output), { recursive: true });
  await fs.writeFile(output, JSON.stringify({
    worldGraphSha256: report.worldGraphSha256, browser: browser.version(), checkpoints: verified, errors,
    checks: ['JSON import', 'page reload and Load button', 'level and EXP HUD', 'progression', 'inventory and weapons',
      'endgame records', 'active companion', 'all quest states']
  }, null, 2) + '\n');
} finally {
  await browser.close();
}
