// The page asks the server for three things: the picture, the state (party, story, play or pause) and new log entries.
const BOSSES = [
  ['Brock', 14],
  ['Misty', 21],
  ['Lt. Surge', 24],
  ['Erika', 29],
  ['Koga', 43],
  ['Sabrina', 43],
  ['Blaine', 47],
  ['Giovanni', 50],
  ['Champion Blue', 63],
  ['Champion Blue (rematch)', 75],
];
const SPEEDS = [
  [60, '1×'],
  [180, '3×'],
  [360, '6×'],
  [0, 'Tối đa'],
];
const STATUS = {
  poisoned: 'Độc',
  'badly poisoned': 'Độc nặng',
  badly_poisoned: 'Độc nặng',
  toxic: 'Độc nặng',
  burned: 'Bỏng',
  paralyzed: 'Tê liệt',
  asleep: 'Ngủ',
  sleep: 'Ngủ',
  frozen: 'Đóng băng',
};
const LOG_LINES = 400;

let state = {};
let closed = false; // the page was left: stop asking, or the server would think someone is watching
let pageVersion = 0;
const pageId = Math.random().toString(36).slice(2).padEnd(8, '0').slice(0, 12);

const $ = (id) => document.getElementById(id);
const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };
const esc = (text) => String(text ?? '').replace(/[&<>"]/g, (c) => ESCAPES[c]);
const two = (n) => String(Math.floor(n)).padStart(2, '0');

/** Write only what changed, so a hover or a text selection survives the refresh. */
function setHtml(id, html) {
  const el = $(id);
  if (el.lastHtml === html) return;
  el.lastHtml = html;
  el.innerHTML = html;
}

// ── the buttons ──
const post = (path, body) =>
  fetch(path, {
    method: 'POST',
    headers: { 'X-Pokemon-Agent': '1', 'Content-Type': 'application/json' },
    keepalive: true,
    body: JSON.stringify({ page: pageId, ...body }),
  });

async function act(path, body) {
  try {
    const reply = await post(path, body);
    if (reply.ok) state = await reply.json();
  } catch {}
  draw();
}

$('pause').onclick = $('go').onclick = () => act(state.alive && !state.paused ? '/pause' : '/play');
$('stop').onclick = () => act('/stop');
$('speed').onclick = (event) => {
  const { fps } = event.target.dataset;
  if (fps !== undefined) act('/speed', { fps: +fps });
};

// ── the picture ──
const screen = $('c').getContext('2d');
const image = screen.createImageData(240, 160);
let frameId = '';

async function pollFrame() {
  try {
    if (!closed) {
      const reply = await fetch(`/frame?have=${frameId}`); // 204: still the same picture
      if (reply.status === 200) {
        const pixels = new Uint8ClampedArray(await reply.arrayBuffer());
        if (pixels.length === image.data.length) {
          frameId = reply.headers.get('X-Frame') || '';
          for (let i = 3; i < pixels.length; i += 4) pixels[i] = 255;
          image.data.set(pixels);
          screen.putImageData(image, 0, 0);
        }
      }
    }
  } catch {}
  const still = !state.alive || state.paused || state.thinking;
  setTimeout(() => requestAnimationFrame(pollFrame), still ? 250 : 16);
}

// ── the state ──
async function pollState() {
  if (!closed) {
    try {
      const reply = await fetch(`/state?page=${pageId}&away=${document.hidden ? 'far' : 'near'}`);
      if (!reply.ok) throw new Error(reply.status);
      state = await reply.json();
      if (pageVersion && state.ui !== pageVersion) return location.reload();
      pageVersion = state.ui;
    } catch {
      state = { ...state, offline: true };
    }
    draw();
  }
  setTimeout(pollState, 400);
}

/** [why nothing can be pressed, why the game stands still]: both empty while it plays. */
function standstill(s) {
  const busy = s.offline
    ? 'Trang không kết nối được, chạy lại ./play.sh window'
    : s.stopping
      ? 'Đang dừng: làm nốt việc dở rồi lưu…'
      : s.starting
        ? 'Đang khởi động lại…'
        : '';
  if (busy) return [busy, busy];
  if (s.failed) return ['', 'Không khởi động được.\nXem player/logs/console.log.'];
  if (!s.alive) return ['', 'Agent đang nghỉ, tiến độ đã lưu.'];
  return ['', s.paused ? 'Đang tạm dừng' : ''];
}

function activity(s) {
  if (s.thinking) return `Model đang nghĩ, ${Math.max(0, Math.round(Date.now() / 1000 - s.thinking))} giây`;
  if (s.context === 'IN_BATTLE') return s.trainer ? 'Đang đánh trainer' : 'Đang đánh Pokémon hoang';
  return `Đang đi ở ${s.place || ''}`;
}

function draw() {
  drawControls(state);
  if (!state.party) return;
  drawProgress(state);
  $('foe').hidden = !state.foe;
  if (state.foe) setHtml('foe', `<h2>${state.trainer ? 'Đối thủ (trainer)' : 'Pokémon hoang'}</h2>${foeCard(state.foe)}`);
  setHtml('party', state.party.map(memberCard).join(''));
  drawBosses(state);
}

function drawControls(s) {
  const [busy, why] = standstill(s);
  $('now').textContent = why ? why.split('\n')[0] : activity(s);
  $('why').textContent = why;
  $('veil').classList.toggle('on', !!why);
  $('go').hidden = !!busy;
  $('pause').textContent = s.alive && !s.paused ? 'Tạm dừng' : 'Tiếp tục';
  $('pause').disabled = !!busy;
  $('stop').textContent = s.stopping ? 'Dừng ngay' : 'Dừng hẳn';
  $('stop').disabled = !s.alive || !!s.offline;
  setHtml(
    'speed',
    SPEEDS.map(([fps, label]) => `<button data-fps="${fps}" aria-pressed="${s.fps === fps}">${label}</button>`).join(''),
  );
}

function drawProgress(s) {
  const badge = (i) => `<i class="${(s.badge_bits >> i) & 1 ? 'on' : ''}" style="background-position:-${i * 34}px 0"></i>`;
  setHtml('badges', [0, 1, 2, 3, 4, 5, 6, 7].map(badge).join(''));
  setHtml('cap', `Trần level <b>${s.cap}</b><br><small>át chủ của ${esc(s.cap_who)}</small>`);
  const [hours, minutes] = s.time || [0, 0];
  const facts = {
    'Đang ở': s.place,
    'Bước cốt truyện': (s.next || 'chưa rõ').replace(/_/g, ' '),
    'Thắng / thua / chạy': `${s.won} / ${s.lost} / ${s.fled}`,
    Tiền: '¥' + (s.money || 0).toLocaleString('vi'),
    'Loài đã bắt': `${s.dex} / 50`,
    'Giờ trong game': `${hours}:${two(minutes)}`,
    'Lượt model nghĩ': (s.calls || 0).toLocaleString('vi'),
  };
  const fact = ([label, value]) => `<div><span>${label}</span><b>${esc(value)}</b></div>`;
  setHtml('facts', Object.entries(facts).map(fact).join(''));
}

// ── Pokémon ──
const slug = (name) =>
  name
    .toLowerCase()
    .replace(/♀/, '-f')
    .replace(/♂/, '-m')
    .replace(/['’.]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

function cardTop(p, level, order = '') {
  const status = p.status && p.status !== 'healthy' ? `<span class="st">${esc(STATUS[p.status] || p.status)}</span>` : '';
  return `<div class="top"><img src="/sprite/${slug(p.name)}.png" alt=""><b>${esc(p.name)}</b>${status}${order}${level}</div>`;
}

function hpBar(p) {
  const share = p.max ? Math.max(0, Math.min(100, (100 * p.hp) / p.max)) : 0;
  return `<div class="hp ${share <= 20 ? 'low' : share <= 50 ? 'mid' : ''}"><i style="width:${share}%"></i></div>`;
}

const numbers = (p) => `<div class="nums"><span>HP ${p.hp}/${p.max}</span><span>${esc(p.item || '')}</span></div>`;

const foeCard = (p) => cardTop(p, `<em>Lv ${p.level}</em>`) + hpBar(p) + numbers(p);

function memberCard(p) {
  const full = state.cap && p.level >= state.cap;
  const place = (state.order || []).indexOf(p.id) + 1;
  const order = place ? `<span class="pr" title="Thứ tự ưu tiên train cho boss tiếp theo">#${place}</span>` : '';
  const level = `<em class="${full ? 'full' : ''}">Lv ${p.level}${full ? ', chạm trần' : ''}</em>`;
  const move = ([name, pp]) => `<span class="${pp ? '' : 'no'}"><u title="${esc(name)}">${esc(name)}</u><i>${pp}</i></span>`;
  return `<div class="mon box ${state.active === p.id ? 'act' : ''} ${p.hp ? '' : 'out'}">
    ${cardTop(p, level, order)}${hpBar(p)}<div class="xp"><i style="width:${100 * p.exp}%"></i></div>
    ${numbers(p)}<div class="mv">${p.moves.map(move).join('')}</div></div>`;
}

function drawBosses(s) {
  const beaten = Object.fromEntries((s.bosses || []).map((b) => [b.boss, b]));
  const next = BOSSES.find(([name]) => name === s.cap_who && !beaten[name])?.[0];
  const row = ([name, ace]) => {
    const won = beaten[name];
    const best = won ? won.best : name === next ? 'tiếp theo' : '';
    const team = won ? won.team.map(([member, level]) => `${esc(member)} ${level}`).join(', ') : '';
    return `<tr class="${name === next ? 'next' : ''}"><td class="n">${name.replace('(rematch)', '(tái đấu)')}</td>
      <td>${ace}</td><td class="${won ? 'ok' : ''}">${best}</td><td>${team}</td></tr>`;
  };
  setHtml('bt', BOSSES.map(row).join(''));
}

// ── the log ──
let logRun = '';
let logFrom = 0;

function logLine(entry) {
  const line = document.createElement('div');
  line.className = entry.k;
  const minutes = Math.floor(entry.t / 60);
  const clock = minutes >= 60 ? `${Math.floor(minutes / 60)}:${two(minutes % 60)}` : minutes;
  const text =
    entry.k === 'do'
      ? `<b>${esc(entry.name)}</b>${entry.args ? ` (${esc(entry.args)})` : ''} <span>${esc(entry.text)}</span>`
      : esc(entry.text);
  line.innerHTML = `<time>${clock}:${two(entry.t % 60)}</time><span>${text}</span>`;
  return line;
}

async function pollLog() {
  try {
    if (!closed) {
      const news = await (await fetch(`/log?from=${logFrom}&run=${encodeURIComponent(logRun)}`)).json();
      const list = $('log');
      if (news.run !== logRun) list.textContent = '';
      logRun = news.run;
      logFrom = news.next;
      if (news.items.length) {
        const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
        list.append(...news.items.map(logLine));
        while (list.children.length > LOG_LINES) list.firstChild.remove();
        if (atEnd) list.scrollTop = list.scrollHeight;
      }
    }
  } catch {}
  setTimeout(pollLog, 700);
}

// ── nobody watching = the game waits ── (a covered or minimised window still counts as watching)
addEventListener('pagehide', () => {
  closed = true;
  post('/leave').catch(() => {});
});
addEventListener('pageshow', () => {
  closed = false;
});

pollFrame();
pollState();
pollLog();
