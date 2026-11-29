const ACTIVITIES = {
  travel: '探索・移動',
  combat: '戦闘',
  quest: '会話・依頼',
  gear: '装備整理',
};
const categories = Object.keys(ACTIVITIES);
const BANDS = [1, 20, 40, 60, 80, 100, 120, 140, 160, 180, 200];
const STORAGE_KEY = 'maple-lab.playtest-time.v1';
const MAX_FRAME_GAP = 2000;
const movementKeys = ['KeyA', 'KeyD', 'KeyW', 'KeyS', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Space', 'KeyF'];
const attackKeys = ['KeyJ', 'KeyK', 'KeyL', 'KeyI', 'KeyN', 'KeyQ', 'Digit1', 'Digit2', 'Digit3', 'Digit4', 'Digit5', 'Digit6', 'Digit7', 'Digit8'];
const MAX_FILE_BYTES = 2 * 1024 * 1024;

function emptyTimes() {
  return { travel: 0, combat: 0, quest: 0, gear: 0 };
}

function levelBand(level) {
  return level < 20 ? 1 : Math.floor(level / 20) * 20;
}

function segmentKey({ band, node }) {
  return band + ':' + node;
}

export function createPlaytestClock(imported) {
  const rows = new Map();
  const totals = emptyTimes();
  let startedAt = null, elapsedMs = 0, previous = null, running = false;
  if (imported) {
    startedAt = imported.startedAt;
    for (const row of imported.segments) {
      rows.set(segmentKey(row), { ...row, milliseconds: { ...row.milliseconds } });
      for (const kind of categories) {
        totals[kind] += row.milliseconds[kind];
        elapsedMs += row.milliseconds[kind];
      }
    }
  }

  function observe(now, sample) {
    const ms = Math.floor(now);
    if (previous && ms < previous.time) return;
    const delta = previous ? ms - previous.time : 0;
    if (running && previous && delta > 0 && delta <= MAX_FRAME_GAP) {
      const { activity, time, ...stage } = previous;
      const key = segmentKey(stage);
      let row = rows.get(key);
      if (!row) {
        row = { ...stage, milliseconds: emptyTimes() };
        rows.set(key, row);
      }
      row.milliseconds[activity] += delta;
      totals[activity] += delta;
      elapsedMs += delta;
    }
    previous = running && sample ? { ...sample, time: ms } : null;
  }

  return {
    get running() { return running; },
    get startedAt() { return startedAt; },
    get elapsedMs() { return elapsedMs; },
    start(now, sample) {
      running = true;
      startedAt ??= new Date().toISOString();
      observe(now, sample);
    },
    pause(now) {
      observe(now, null);
      running = false;
    },
    observe,
    report() {
      return { version: 1, startedAt, elapsedMs, totals: { ...totals },
        segments: Array.from(rows.values(), r => ({ ...r, milliseconds: { ...r.milliseconds } })) };
    },
  };
}

export function readPlaytestTime(raw) {
  const data = JSON.parse(raw);
  const invalid = () => new Error('試遊時間の記録JSONを選んでください。');
  if (data?.version !== 1 || typeof data.startedAt !== 'string' || !Number.isFinite(Date.parse(data.startedAt)) ||
      !Array.isArray(data.segments)) throw invalid();
  const keys = new Set();
  let elapsed = 0;
  const segments = data.segments.map(row => {
    if (!row || !BANDS.includes(row.band) || typeof row.node !== 'string' || !/^[\w-]{1,120}$/.test(row.node) ||
        typeof row.label !== 'string' || !row.label.length || row.label.length > 160) throw invalid();
    const key = segmentKey(row);
    if (keys.has(key)) throw invalid();
    keys.add(key);
    const milliseconds = emptyTimes();
    for (const kind of categories) {
      const value = row.milliseconds?.[kind];
      if (!Number.isSafeInteger(value) || value < 0) throw invalid();
      elapsed += value;
      milliseconds[kind] = value;
    }
    return { band: row.band, node: row.node, label: row.label, milliseconds };
  });
  if (!Number.isSafeInteger(elapsed)) throw invalid();
  return { startedAt: data.startedAt, segments };
}

function formatTime(ms) {
  const seconds = Math.floor(ms / 1000);
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map(value => String(value).padStart(2, '0')).join(':');
}

export function initPlaytestTiming() {
  const panel = document.getElementById('playtestTiming');
  const $ = id => panel.querySelector('#' + id);
  const toggle = $('playtestToggle'), mode = $('playtestActivity'), status = $('playtestStatus');
  const exportButton = $('playtestExport'), input = $('playtestImport'), clearButton = $('playtestClear');
  const table = $('playtestBands');
  let clock = createPlaytestClock(), liveFrame = null, context = null, recentCombat = -Infinity;
  let previousHits = null, lastRefresh = -Infinity, lastWrite = -Infinity, storedMs = -1;
  let storageNotice = '';
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw) clock = createPlaytestClock(readPlaytestTime(raw));
  } catch {
    storageNotice = 'このタブの保存記録を読み込めませんでした。';
  }

  function sample(now) {
    const frame = liveFrame;
    if (!frame?.story?.active || !frame.progression?.level || !frame.story.node ||
        frame.paused || document.hidden || !document.hasFocus()) return null;
    const activity = mode.value === 'auto'
      ? (frame.worldMap ? 'travel' : context ?? (frame.auto || now < recentCombat ? 'combat' : 'travel'))
      : mode.value;
    return { activity, band: levelBand(frame.progression.level), node: frame.story.node,
      label: frame.location?.replace(/（本編試作）$/, '') ?? frame.story.node };
  }

  function persist() {
    if (!clock.startedAt) return;
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(clock.report()));
      storedMs = clock.elapsedMs;
    } catch {
      storageNotice = 'タブに記録を保存できません。JSONを書き出してください。';
    }
  }

  function refresh() {
    const canStart = Boolean(liveFrame?.story?.active);
    toggle.disabled = !clock.running && !canStart;
    toggle.textContent = clock.running ? '記録を一時停止' : clock.startedAt ? '記録を再開' : '記録を開始';
    const current = clock.running ? sample(performance.now()) : null;
    const state = clock.running ? (current ? '記録中 ｜ ' + ACTIVITIES[current.activity] : '待機中') :
      clock.startedAt ? '一時停止中' : canStart ? '記録を開始できます' : '本編ルートを開始すると記録できます';
    const message = storageNotice || state;
    if (status.textContent !== message) status.textContent = message;
    const elapsed = $('playtestElapsed');
    const formatted = formatTime(clock.elapsedMs);
    if (elapsed.textContent !== formatted) elapsed.textContent = formatted;
    exportButton.disabled = !clock.startedAt;
    clearButton.hidden = !clock.startedAt;
    if (!panel.open) return;

    const data = clock.report();
    const entries = [['合計', data.totals]];
    const bands = new Map();
    for (const row of data.segments) {
      if (!bands.has(row.band)) bands.set(row.band, emptyTimes());
      const total = bands.get(row.band);
      for (const kind of categories) total[kind] += row.milliseconds[kind];
    }
    for (const [band, amounts] of [...bands].sort(([a], [b]) => a-b)) {
      const label = band === 200 ? 'Lv200' : `Lv${band}〜${band === 1 ? 19 : band + 19}`;
      entries.push([label, amounts]);
    }
    const rows = entries.map(([label, amounts]) => [label, ...categories.map(kind => formatTime(amounts[kind]))]);
    const values = JSON.stringify(rows);
    if (table.dataset.values === values) return;
    table.dataset.values = values;
    table.replaceChildren(...rows.map(([label, ...times]) => {
      const row = document.createElement('tr'), heading = document.createElement('th');
      heading.scope = 'row'; heading.textContent = label; row.append(heading);
      for (const time of times) {
        const cell = row.insertCell(); cell.textContent = time;
      }
      return row;
    }));
  }

  function focusCategory(event) {
    if (!clock.running || mode.value !== 'auto') return;
    const element = event.target instanceof Element ? event.target : null;
    if (!element) return;
    const area = element.closest('[data-playtest-activity], [data-quest], #questJournal, #game, [data-hold]');
    if (!area) return;
    const now = performance.now();
    context = area.dataset.playtestActivity ?? (area.matches('[data-quest], #questJournal') ? 'quest' : null);
    if (area.dataset.hold === 'attack') recentCombat = now + 1500;
    clock.observe(now, sample(now));
  }

  toggle.onclick = () => {
    const now = performance.now();
    storageNotice = '';
    if (clock.running) clock.pause(now);
    else if (liveFrame?.story?.active) clock.start(now, sample(now));
    persist();
    refresh();
    toggle.blur();
  };
  clearButton.onclick = () => {
    if (!confirm('このタブの試遊記録を消して、新しい記録を始めますか？')) return;
    clock = createPlaytestClock();
    storedMs = -1;
    try { sessionStorage.removeItem(STORAGE_KEY); } catch {}
    storageNotice = '';
    refresh();
  };
  exportButton.onclick = () => {
    const now = performance.now();
    clock.observe(now, sample(now));
    const url = URL.createObjectURL(new Blob([JSON.stringify(clock.report(), null, 2) + '\n'], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url; link.download = 'maple-lab-playtest-time.json'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    try {
      if (file.size > MAX_FILE_BYTES) throw new Error('試遊記録は2 MiB以下にしてください。');
      const next = readPlaytestTime(await file.text());
      if (clock.startedAt && !confirm('このタブの試遊記録を、読み込む記録に差し替えますか？')) return;
      clock = createPlaytestClock(next);
      storageNotice = '';
      persist();
    } catch (error) {
      storageNotice = error instanceof SyntaxError ? '記録JSONを読み取れません。' : error.message;
    } finally {
      input.value = '';
      refresh();
    }
  };
  mode.onchange = () => {
    const now = performance.now();
    clock.observe(now, sample(now));
  };
  panel.addEventListener('toggle', refresh);
  document.addEventListener('click', focusCategory, true);
  document.addEventListener('focusin', focusCategory);
  document.addEventListener('visibilitychange', () => {
    const now = performance.now();
    clock.observe(now, sample(now));
    persist();
    refresh();
  });
  addEventListener('blur', () => { clock.observe(performance.now(), null); persist(); });
  addEventListener('pagehide', () => { clock.observe(performance.now(), null); persist(); });
  refresh();

  return {
    observe(now, frame, keys, holds, leaving) {
      liveFrame = leaving ? null : frame;
      if (clock.running) {
        const moving = movementKeys.some(key => keys.has(key)) || holds.left || holds.right || holds.up || holds.down;
        const attacking = attackKeys.some(key => keys.has(key)) || holds.attack;
        if (moving || attacking) context = null;
        if (attacking || (previousHits !== null && frame.hits > previousHits)) recentCombat = now + 1500;
        clock.observe(now, sample(now));
        if (now - lastWrite >= 5000 && clock.elapsedMs !== storedMs) {
          lastWrite = now;
          persist();
        }
      } else previousHits = null;
      if (clock.running) previousHits = frame?.hits ?? null;
      if (now - lastRefresh >= 500) {
        lastRefresh = now;
        refresh();
      }
    },
    adventureChanged() {
      const now = performance.now();
      clock.pause(now);
      context = null;
      recentCombat = -Infinity;
      previousHits = null;
      persist();
      refresh();
    },
    persist,
  };
}
