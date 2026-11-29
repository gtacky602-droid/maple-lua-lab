import assert from 'node:assert/strict';

export async function captureRectTransfer(page, profile, packed, change) {
  const pending = page.waitForResponse(response => {
    if (!response.url().endsWith('/api/frame')) return false;
    const request = response.request().postDataJSON();
    return request?.profile === profile && request.packRectArt === packed;
  });
  const [response] = await Promise.all([pending, change()]);
  assert.ok(response.ok());
  assert.equal(response.headers()['content-encoding'], 'gzip');
  const snapshot = await response.json();
  // Paused requests may share a draw count across profiles or packed batches.
  // Read the canvas in the same callback that observes the requested geometry.
  const signature = JSON.stringify([snapshot.t, snapshot.draws, snapshot.rectBatches]);
  const rendered = await page.waitForFunction(expected => {
    const current = window.lab.frame;
    if (current && JSON.stringify([current.t, current.draws, current.rectBatches]) === expected) {
      return document.querySelector('#game').toDataURL();
    }
    return false;
  }, signature);
  const raster = await rendered.jsonValue();
  await rendered.dispose();
  return {snapshot, raster, gzipBytes:Number(response.headers()['content-length'])};
}

export async function compareFieldRectTransfer(page, label) {
  const initial = await page.evaluate(() => window.lab.frame);
  assert.ok(initial.paused);
  const quality = page.locator('#renderMode');
  const pack = page.locator('#packRectArt');
  const wasPacked = await pack.isChecked();
  const comparison = {};
  for (const profile of ['h48c32', 'h32c16']) {
    const raw = await captureRectTransfer(page, profile, false, async () => {
      await quality.selectOption(profile);
      await pack.uncheck();
    });
    const packed = await captureRectTransfer(page, profile, true, () => pack.check());
    assert.ok(raw.raster === packed.raster, label + ' ' + profile + ' changed pixels');
    assert.equal(raw.snapshot.t, initial.t);
    assert.equal(packed.snapshot.t, initial.t);
    assert.ok(packed.snapshot.fieldBoss.drawCount < raw.snapshot.fieldBoss.drawCount && packed.gzipBytes < raw.gzipBytes);
    comparison[profile] = {
      rawDraws: raw.snapshot.fieldBoss.drawCount, packedDraws: packed.snapshot.fieldBoss.drawCount,
      rawGzip: raw.gzipBytes, packedGzip: packed.gzipBytes, identicalPixels: true
    };
  }
  if (!wasPacked) await pack.uncheck();
  await quality.selectOption('sprite');
  return {move: initial.fieldBoss.move, tick: initial.fieldBoss.tick, comparison};
}
