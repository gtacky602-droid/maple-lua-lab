const section = document.getElementById('chapter-boss-art');
const bossSelect = section.querySelector('[name="chapterBoss"]');
const poseSelect = section.querySelector('[name="chapterPose"]');
const split = section.querySelector('[type="range"]');
const wipe = section.querySelector('[data-wipe]');
const delta = section.querySelector('[data-delta]');
const status = section.querySelector('[role="status"]');
const figures = section.querySelector('.chapter-figures');
const evidence = section.querySelector('[data-report]');

// Tile positions follow the two checked-in Lua replay/pose contact sheets.
const bosses = {
  canopy: {
    image: 'evidence/canopy-regional-r476/comparison.png',
    metrics: 'evidence/canopy-regional-r476/combat-cost.json',
    report: 'evidence/canopy-ordered-r487/README.md',
    versions: ['標準画質の従来版', 'R487'],
    note: '顔・傘の芯・輪郭・足元は、実戦中の38通りの位置と大きさで保護画素の差が0でした。',
    poses: [
      ['idle', '待機', 1], ['sporeWarning', '胞子の予兆', 2], ['sporeRelease', '胞子の放出', 3],
      ['jump', '跳躍', 4], ['landing', '着地', 0], ['recover', '反撃の隙', 5],
    ],
    crop(row) { return {x: 0, y: row * 199 + 19, width: 240, height: 178}; },
    counts(data, pose) { return [data['R476/base'].poses[pose].body, data['R476/screen'].poses[pose].body]; },
  },
  lantern: {
    image: 'evidence/lantern-protected-r491/combat-poses.png',
    metrics: 'evidence/lantern-protected-r491/native-order.json',
    report: 'evidence/lantern-protected-r491/README.md',
    versions: ['R490', 'R491'],
    note: '収録Luaの戦闘3,300コマで、火袋・外周・接地の保護画素の差は0でした。',
    poses: [
      ['idle', '待機', 0], ['fold', '折りたたみ', 1], ['swayLeft', '左に揺れる', 2],
      ['swayRight', '右に揺れる', 3], ['cracked', '決勝のひび割れ', 4], ['settled', '撃破後', 5],
    ],
    crop(tile) { return {x: (tile % 2) * 340, y: Math.floor(tile / 2) * 202 + 23, width: 170, height: 177}; },
    counts(data, pose) { return [data.parent[pose].h48c32.count, data.candidate[pose].h48c32.count]; },
  },
};

const loads = new Map();
let current = null;
let revision = 0;

function loadBoss(boss) {
  if (!loads.has(boss)) {
    const image = new Image();
    image.src = boss.image;
    const metrics = fetch(boss.metrics).then(response => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    });
    loads.set(boss, Promise.all([image.decode(), metrics]).then(([, data]) => ({image, data})).catch(error => {
      loads.delete(boss);
      throw error;
    }));
  }
  return loads.get(boss);
}

function drawWipe() {
  if (!current) return;
  const {image, x, y, width, height} = current;
  const boundary = Math.round(width * Number(split.value) / 100);
  const brush = wipe.getContext('2d');
  brush.drawImage(image, x + width, y, width, height, 0, 0, width, height);
  if (boundary) brush.drawImage(image, x, y, boundary, height, 0, 0, boundary, height);
  section.querySelector('[data-boundary]').style.left = split.value + '%';
  section.querySelector('[data-boundary]').hidden = boundary === 0 || boundary === width;
  split.setAttribute('aria-valuetext', '従来版 ' + split.value + '%');
}

async function showPose() {
  const request = ++revision;
  const boss = bosses[bossSelect.value];
  const [pose, label, tile] = boss.poses[poseSelect.selectedIndex];
  current = null;
  figures.hidden = true;
  status.textContent = '比較画像を読み込み中…';
  evidence.href = boss.report;
  try {
    const {image, data} = await loadBoss(boss);
    if (request !== revision) return;
    const {x, y, width, height} = boss.crop(tile);
    for (const canvas of [wipe, delta]) { canvas.width = width; canvas.height = height; }
    const brush = delta.getContext('2d', {willReadFrequently: true});
    brush.drawImage(image, x, y, width, height, 0, 0, width, height);
    const before = brush.getImageData(0, 0, width, height);
    brush.drawImage(image, x + width, y, width, height, 0, 0, width, height);
    const after = brush.getImageData(0, 0, width, height);
    let changed = 0;
    for (let i = 0; i < after.data.length; i += 4) {
      const different = before.data[i] !== after.data[i] || before.data[i + 1] !== after.data[i + 1] ||
        before.data[i + 2] !== after.data[i + 2];
      if (different) changed++;
      after.data[i] = different ? 255 : 35;
      after.data[i + 1] = different ? 145 : 42;
      after.data[i + 2] = different ? 73 : 49;
    }
    brush.putImageData(after, 0, 0);
    const [oldCount, newCount] = boss.counts(data, pose);
    const reduction = ((1 - newCount / oldCount) * 100).toFixed(1);
    status.textContent = label + 'の本体　' + oldCount.toLocaleString('ja-JP') + ' → ' +
      newCount.toLocaleString('ja-JP') + ' 矩形（' + reduction + '%減）';
    section.querySelector('[data-versions]').textContent = '左 ' + boss.versions[0] + ' ／ 右 ' + boss.versions[1];
    section.querySelector('[data-pixels]').textContent = '色が変わった画素　' + changed.toLocaleString('ja-JP') + ' px';
    section.querySelector('[data-note]').textContent = boss.note;
    current = {image, x, y, width, height};
    drawWipe();
    figures.hidden = false;
  } catch {
    if (request === revision) status.textContent = '比較資料を読み込めませんでした。下の検証記録から確認できます。';
  }
}

function selectBoss() {
  poseSelect.replaceChildren(...bosses[bossSelect.value].poses.map(([key, label]) => new Option(label, key)));
  showPose();
}

bossSelect.addEventListener('change', selectBoss);
poseSelect.addEventListener('change', showPose);
split.addEventListener('input', drawWipe);
selectBoss();
