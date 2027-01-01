// The page asks the server for three things: the picture, the state (party, story, play or pause) and new log entries.
// the battles that matter, in the order of the story: name in the journal (knowledge/key_fights.py), short name, place, level of the strongest Pokémon, picture
const FIGHTS = [
  ["Rival, Oak's Lab", 'Rival', "Oak's Lab", 5, 'blue'],
  ['Rival, Route 22', 'Rival', 'Route 22', 9, 'blue'],
  ['Brock', 'Brock', 'Pewter', 14, 'brock'],
  ['Rival, Route 24', 'Rival', 'Route 24', 18, 'blue'],
  ['Misty', 'Misty', 'Cerulean', 21, 'misty'],
  ['Rival, S.S. Anne', 'Rival', 'S.S. Anne', 20, 'blue'],
  ['Lt. Surge', 'Lt. Surge', 'Vermilion', 24, 'ltsurge'],
  ['Giovanni, Rocket Hideout', 'Giovanni', 'Hideout', 29, 'giovanni'],
  ['Erika', 'Erika', 'Celadon', 29, 'erika'],
  ['Rival, Pokémon Tower', 'Rival', 'Pokémon Tower', 25, 'blue'],
  ['Koichi', 'Koichi', 'Dojo', 37, 'blackbelt'],
  ['Rival, Silph Co.', 'Rival', 'Silph Co.', 40, 'blue'],
  ['Giovanni, Silph Co.', 'Giovanni', 'Silph Co.', 41, 'giovanni'],
  ['Koga', 'Koga', 'Fuchsia', 43, 'koga'],
  ['Sabrina', 'Sabrina', 'Saffron', 43, 'sabrina'],
  ['Blaine', 'Blaine', 'Cinnabar', 47, 'blaine'],
  ['Giovanni', 'Giovanni', 'Viridian', 50, 'giovanni'],
  ['Rival, before the League', 'Rival', 'Route 22 again', 53, 'blue'],
  ['Lorelei', 'Lorelei', 'Elite Four', 54, 'lorelei'],
  ['Bruno', 'Bruno', 'Elite Four', 56, 'bruno'],
  ['Agatha', 'Agatha', 'Elite Four', 58, 'agatha'],
  ['Lance', 'Lance', 'Elite Four', 60, 'lance'],
  ['Champion Blue', 'Blue', 'Champion', 63, 'blue'],
  ['Rocket Admin, Warehouse', 'Rocket Admin', 'Five Island', 54, ''],
  ['Rocket Admin II, Warehouse', 'Rocket Admin', 'Five Island', 55, ''],
  ['Lorelei (rematch)', 'Lorelei II', 'Elite Four', 66, 'lorelei'],
  ['Bruno (rematch)', 'Bruno II', 'Elite Four', 68, 'bruno'],
  ['Agatha (rematch)', 'Agatha II', 'Elite Four', 70, 'agatha'],
  ['Lance (rematch)', 'Lance II', 'Elite Four', 72, 'lance'],
  ['Champion Blue (rematch)', 'Blue II', 'Champion', 75, 'blue'],
];
// type code of the game data -> [name, colour]
const TYPES = {
  NOR: ['Normal', '#a0a08a'],
  FIR: ['Fire', '#f0702c'],
  WAT: ['Water', '#3f8ff0'],
  ELE: ['Electric', '#f7c91e'],
  GRS: ['Grass', '#58b83c'],
  ICE: ['Ice', '#6fd0d8'],
  FIG: ['Fighting', '#c8372d'],
  POI: ['Poison', '#a648b0'],
  GRD: ['Ground', '#d9b04e'],
  FLY: ['Flying', '#8ea2f5'],
  PSY: ['Psychic', '#f4588c'],
  BUG: ['Bug', '#a2b51e'],
  ROC: ['Rock', '#b8a040'],
  GHO: ['Ghost', '#6d5a9c'],
  DRG: ['Dragon', '#6a40f0'],
  DRK: ['Dark', '#6b574a'],
  STL: ['Steel', '#9fa3c0'],
};
// Each part of the journey wears the theme of a game in team-tracker/themes.js; the first pattern that fits the place wins.
// A place no pattern knows (an underground path, a trade room) keeps the theme of the place before it.
const AREAS = [
  [/^(Cerulean Cave|Birth Island|Altering Cave)/, 'platinum'],
  [/^Navel Rock/, 'heartgold'],
  [/^(Mt\. Ember|One Island|Kindle Road|Ember Spa|Treasure Beach|Sapphire Room)/, 'omegaruby'],
  [/^(Icefall|Four Island|Lorelei's House)/, 'silver'],
  [/^(Berry Forest|Pattern Bush|Green Path)/, 'emerald'],
  [/^(Mt\. Moon|Route 4\b)/, 'moon'],
  [/^(Pewter|Route 3\b)/, 'gold'],
  [/^(Cerulean|Bill's|Pokemon Day Care|Route (5|24|25)\b)/, 'blue'],
  [/^(Vermilion|S\.S\. Anne|Pokemon Fan Club|Old Rod|Route (6|11)\b)/, 'soulsilver'],
  [/^(Rock Tunnel|Route (9|10)\b)/, 'emerald'],
  [/^Power Plant/, 'yellow'],
  [/^(Lavender|Pokemon Tower|Name Rater|Super Rod|Route (8|12)\b)/, 'ultramoon'],
  [/^(Celadon|Rocket Hideout|Route (7|16)\b)/, 'letsgoeevee'],
  [/^(Saffron|Silph|Mr\. Psychic)/, 'crystal'],
  [/^Safari/, 'sun'],
  [/^(Fuchsia|Warden|Good Rod|Move Deleter|Route (13|14|15|17|18)\b)/, 'shield'],
  [/^(Seafoam|Route (19|20)\b)/, 'sapphire'],
  [/^(Cinnabar|Pokemon Mansion)/, 'ruby'],
  [/^(Victory Road|Indigo|Pokemon League|Route 23)/, 'pearl'],
  [/^(Pallet|Oak's Lab|Route (1|21)\b)/, 'firered'],
  [/^(Viridian|Diglett|Route (2|22)\b)/, 'leafgreen'],
  [/\b(Island|Isle|Chamber|Tanoby|Sevault|Trainer Tower|Lost Cave|Dotted Hole|Water (Path|Labyrinth))\b/, 'alphasapphire'],
  [/^(Bond Bridge|Cape Brink|Dunsparce|Memorial|Resort|Rocket Warehouse|Ruin Valley|Selphy)/, 'alphasapphire'],
];
const GAME_NAMES = {
  leafgreen: 'LeafGreen',
  firered: 'FireRed',
  letsgopikachu: 'Let’s Go Pikachu',
  letsgoeevee: 'Let’s Go Eevee',
  heartgold: 'HeartGold',
  soulsilver: 'SoulSilver',
  black2: 'Black 2',
  white2: 'White 2',
  omegaruby: 'Omega Ruby',
  alphasapphire: 'Alpha Sapphire',
  ultrasun: 'Ultra Sun',
  ultramoon: 'Ultra Moon',
  brilliantdiamond: 'Brilliant Diamond',
  shiningpearl: 'Shining Pearl',
  legendsarceus: 'Legends: Arceus',
  legendsza: 'Legends: Z-A',
  other: 'Glitch City',
};
const SPEEDS = [
  [60, '1×'],
  [180, '3×'],
  [360, '6×'],
  [0, 'Max'],
];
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

// ── the theme ──
const ALL_THEMES = typeof THEMES === 'undefined' ? {} : THEMES; // without team-tracker the page keeps the colours of style.css
const look = { theme: 'auto', mode: 'light' };
try {
  Object.assign(look, JSON.parse(localStorage.getItem('look')));
} catch {}
// drawn as a map with free ground at the bottom; the other scenes are views, whose middle says more
const FLAT_SCENES = /^(pallet|cerulean$|viridian$|tintower|whirl|goldenrod|volcano|sootopolis$|skypillar|forest|glitch)/;
let areaTheme = 'leafgreen';
let painted = '';

const gameName = (id) => GAME_NAMES[id] || id[0].toUpperCase() + id.slice(1);
const themeNow = () => ALL_THEMES[look.theme] || ALL_THEMES[areaTheme];

function paint() {
  areaTheme = AREAS.find(([places]) => places.test(state.place || ''))?.[1] || areaTheme;
  const theme = themeNow();
  const key = theme?.id + look.mode;
  if (!theme || key === painted) return;
  painted = key;
  const root = document.documentElement;
  root.style.colorScheme = look.mode;
  for (const [name, light, dark] of Color.tokens(theme)) root.style.setProperty(`--${name}`, look.mode === 'dark' ? dark : light);
  root.style.setProperty('--scene', `url(/bg/${theme.scene}.png)`);
  root.style.setProperty('--ground', FLAT_SCENES.test(theme.scene) ? '100%' : '60%');
  root.dataset.pat = theme.pat;
}

function setLook(change) {
  Object.assign(look, change);
  try {
    localStorage.setItem('look', JSON.stringify(look));
  } catch {}
  paint();
  drawThemes();
}

function drawThemes() {
  $('mode').textContent = look.mode === 'dark' ? 'Light mode' : 'Dark mode';
  const choice = (id, name, theme) => `<button data-theme="${id}" aria-pressed="${look.theme === id}">
    <i style="background-image:url(/bg/${theme.scene}.png);border-color:${theme.p}"></i>${name}</button>`;
  const games = Object.values(ALL_THEMES).map((theme) => choice(theme.id, gameName(theme.id), theme));
  setHtml('themeList', choice('auto', 'Follow the journey', ALL_THEMES[areaTheme]) + games.join(''));
}

$('look').hidden = !Object.keys(ALL_THEMES).length;
$('look').onclick = () => {
  drawThemes();
  $('themes').showModal();
};
$('done').onclick = () => $('themes').close();
$('mode').onclick = () => setLook({ mode: look.mode === 'dark' ? 'light' : 'dark' });
$('themeList').onclick = (event) => {
  const id = event.target.closest('button')?.dataset.theme;
  if (id) setLook({ theme: id });
};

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
let moved = 0; // when the picture last changed

async function pollFrame() {
  try {
    if (!closed) {
      const reply = await fetch(`/frame?have=${frameId}`); // 204: still the same picture
      if (reply.status === 200) {
        const pixels = new Uint8ClampedArray(await reply.arrayBuffer());
        if (pixels.length === image.data.length) {
          frameId = reply.headers.get('X-Frame') || '';
          moved = performance.now();
          for (let i = 3; i < pixels.length; i += 4) pixels[i] = 255;
          image.data.set(pixels);
          screen.putImageData(image, 0, 0);
        }
      }
    }
  } catch {}
  // as fast as the display while something moves, and never slower than 50 ms: the state, 0.4 s behind, must not decide it
  if (performance.now() - moved < 1000) requestAnimationFrame(pollFrame);
  else setTimeout(pollFrame, 50);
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
    ? 'The window lost its server: run ./play.sh resume'
    : s.stopping
      ? 'Stopping: finishing this step, then saving…'
      : s.starting
        ? 'Starting…'
        : '';
  if (busy) return [busy, busy];
  if (s.failed) return ['', 'It did not start.\nSee player/logs/console.log.'];
  if (!s.alive) return ['', 'The agent is resting. Progress is saved.'];
  return ['', s.paused ? 'Paused' : ''];
}

function activity(s) {
  if (s.thinking) return `Thinking, ${Math.max(0, Math.round(Date.now() / 1000 - s.thinking))} s`;
  if (s.battle) return `Battling ${rival(s.battle)}`;
  return `Exploring ${s.place || ''}`;
}

function draw() {
  drawControls(state);
  paint();
  if (!state.party) return;
  drawScene(state);
  drawProgress(state);
  setHtml('party', (state.six || state.party).map(memberCard).join(''));
  drawTip();
  drawBosses(state);
}

function drawControls(s) {
  const [busy, why] = standstill(s);
  $('now').textContent = why ? why.split('\n')[0] : activity(s);
  $('why').textContent = why;
  $('veil').classList.toggle('on', !!why);
  $('go').hidden = !!busy;
  $('pause').textContent = s.alive && !s.paused ? 'Pause' : 'Continue';
  $('pause').disabled = !!busy;
  $('stop').textContent = s.stopping ? 'Stop now' : 'Stop';
  $('stop').disabled = !s.alive || !!s.offline;
  setHtml(
    'speed',
    SPEEDS.map(([fps, label]) => `<button data-fps="${fps}" aria-pressed="${s.fps === fps}">${label}</button>`).join(''),
  );
}

/** The team that is carried on its way, or both teams of the battle. */
function drawScene(s) {
  const next = FIGHTS.find(([name]) => name === s.cap_who);
  setHtml('place', `<b>${esc(s.place)}</b>${s.next && `<span>Next: ${esc(s.next)}</span>`}`);
  setHtml('cap', `${next ? portrait(next) : ''}<span>Level cap <b>${s.cap}</b><br>${esc(s.cap_who)}’s ace${next && next[3] > s.cap ? ` is ${next[3]}` : ''}</span>`);
  const walker = (p, i) => `<img class="${p.hp ? '' : 'out'}" style="--i:${i}" src="${sprite(p)}" alt="">`;
  const trainer = `<img class="me" style="--i:6" src="/trainer/${s.girl ? 'leaf' : 'red'}-gen3.png" alt="">`; // the team looks to the left: the trainer leads
  setHtml('walk', s.battle ? fight(s, s.battle) : trainer + s.party.map(walker).join(''));
  $('place').hidden = $('cap').hidden = !!s.battle; // both teams need the room
  $('walk').className = `${s.battle ? 'fight' : ''} ${s.alive && !s.paused ? 'go' : ''}`;
}

// ── the battle ── (laid out as on Pokémon Showdown: both teams, what is out, and everything that acts on it)
const rival = (b) => (b.who ? `${b.who.class} ${b.who.name}` : b.trainer ? 'a trainer' : 'a wild Pokémon');

function fight(s, b) {
  const teams = [s.party, b.foes];
  const out = [s.party[b.us_at], b.foes[b.foe_at]];
  const side = (i) => `<div class="side ${i ? 'theirs' : 'ours'}">${crew(s, i, teams[i], out[i])}${out[i] ? plate(out[i], b.sides[i], b.effect?.[i]) : ''}</div>`;
  const boss = FIGHTS.find(([, name]) => name.toLowerCase() === (/rival|champion/i.test(b.who?.class) ? 'rival' : b.who?.name.toLowerCase()));
  const spot = [s.place, `turn ${b.turn}`, b.weather].filter(Boolean).map(esc).join(', ');
  return `${side(0)}<div class="middle"><span>${spot}</span><strong>VS</strong>${boss ? portrait(boss) : ''}</div>${side(1)}`;
}

/** Who leads this side, and its whole team. The pictures are shown at 1 or 2 times their own size, never in between: that is what keeps the pixels whole. The details of each are in the tip. */
function crew(s, i, team, out) {
  const name = i ? rival(s.battle).replace(/^a (.)/, (_, c) => c.toUpperCase()) : 'Our team';
  const mate = (p, n) => {
    const share = p.max ? (100 * p.hp) / p.max : 0;
    const label = `${p.name}, level ${p.level}, ${p.hp ? `${p.hp} of ${p.max} HP` : 'fainted'}`;
    return `<button class="mate ${p === out ? 'on' : ''} ${p.hp ? '' : 'out'}" data-side="${i}" data-at="${n}" aria-label="${esc(label)}">
      <span><img src="${sprite(p)}" alt=""></span>${bar(share)}</button>`;
  };
  return `<div class="crew"><span class="lead"><b>${esc(name)}</b>${i && !s.battle.trainer ? '' : `<small>${team.filter((p) => p.hp).length} of ${team.length} can fight</small>`}</span>
    <span class="mates">${team.map(mate).join('')}</span></div>`;
}

const SHORT = { Attack: 'Atk', Defense: 'Def', 'Sp. Atk': 'SpA', 'Sp. Def': 'SpD', accuracy: 'Accuracy', evasion: 'Evasion' };

/** What acts on a side: raised and lowered stats as the factor the game uses, conditions, screens. */
function effects(side) {
  const stage = ([stat, n]) => {
    const base = /^(acc|eva)/.test(stat) ? 3 : 2;
    const factor = n > 0 ? (base + n) / base : base / (base - n);
    return `<span class="${n > 0 ? 'up' : 'down'}">${SHORT[stat] || stat} ×${+factor.toFixed(2)}</span>`;
  };
  const screen = ([name, n]) => `<span class="up">${name}${name === 'Spikes' ? ` ×${n}` : n ? ` ${n} turn${n > 1 ? 's' : ''}` : ''}</span>`;
  const all = [...Object.entries(side.stages).map(stage), ...side.extra.map((name) => `<span class="down">${name}</span>`), ...side.field.map(screen)];
  return all.join('');
}

function plate(p, side, effect) {
  const attack = ([name, pp, , type, full], i) => {
    const x = effect?.[i] ?? 1;
    const factor = x === 1 ? '' : `<em class="${x > 1 ? 'strong' : 'weak'}" title="Effect on the Pokémon it faces">×${x}</em>`;
    return `<span class="${pp ? '' : 'no'}"><s style="background:${color(type)}" title="${TYPES[type]?.[0] || ''}"></s><u title="${esc(name)}">${esc(name)}</u>${factor}<i>${pp}/${Math.max(pp, full)}</i></span>`;
  };
  return `<div class="plate"><div class="top"><b>${esc(p.name)}</b>${genderSign(p)}<span class="types">${typeTags(p)}</span><em>Lv ${p.level}</em></div>${hpBar(p)}
    <div class="about">${hpText(p)}${p.ability ? `<span class="extra">${esc(p.ability)}</span>` : ''}${p.item ? `<span class="extra">${esc(p.item)}</span>` : ''}${effects(side)}</div><div class="mv">${p.moves.map(attack).join('')}</div></div>`;
}

/** Everything about the team member under the pointer. Asked again with every refresh, because the pictures may be new ones. */
function drawTip() {
  const el = document.querySelector('.mate:hover') || document.querySelector('.mate:focus-visible');
  const team = el && state.battle && (+el.dataset.side ? state.battle.foes : state.party);
  const p = team?.[el.dataset.at];
  $('tip').hidden = !p;
  if (!p) return;
  setHtml('tip', `<div class="top"><b>${esc(p.name)}</b>${genderSign(p)}<span class="types">${typeTags(p)}</span><em>Lv ${p.level}</em></div>${hpBar(p)}${traits(p)}${statRow(p)}<div class="mv">${p.moves.map(moveRow).join('')}</div>`);
  const at = el.getBoundingClientRect();
  const { offsetWidth: width, offsetHeight: height } = $('tip');
  $('tip').style.left = `${Math.max(8, Math.min(at.left + at.width / 2 - width / 2, innerWidth - width - 8))}px`;
  $('tip').style.top = `${at.bottom + 8 + height < innerHeight ? at.bottom + 8 : Math.max(8, at.top - height - 8)}px`;
}
for (const event of ['pointerover', 'pointerout', 'focusin', 'focusout']) $('scene').addEventListener(event, () => requestAnimationFrame(drawTip));

function drawProgress(s) {
  const badge = (i) => `<i class="${(s.badge_bits >> i) & 1 ? 'on' : ''}" style="background-position:-${i * 34}px 0"></i>`;
  setHtml('badges', [0, 1, 2, 3, 4, 5, 6, 7].map(badge).join(''));
  const [hours, minutes] = s.time || [0, 0];
  const facts = {
    Money: '¥' + (s.money || 0).toLocaleString('en'),
    'Won / lost / fled': `${s.won} / ${s.lost} / ${s.fled}`,
    'Species caught': `${s.dex} / 50`,
    'Game time': `${hours}:${two(minutes)}`,
    'Model turns': (s.calls || 0).toLocaleString('en'),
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

const sprite = (p) => `/sprite/${slug(p.name)}.png`;
const portrait = ([, , , , file]) => (file ? `<img class="face" src="/trainer/${file}-gen3.png" alt="">` : '<i class="face">R</i>');
const color = (type) => TYPES[type]?.[1] || 'var(--dim)';

function typeTags(p) {
  const tag = (type) => `<span class="ty" style="background:${color(type)}">${TYPES[type]?.[0] || type}</span>`;
  return (p.types || []).map(tag).join('');
}

const genderSign = (p) => (p.gender ? `<span class="${p.gender === '♀' ? 'she' : 'he'}">${p.gender}</span>` : '');

const bar = (share) => `<div class="hp ${share <= 20 ? 'low' : share <= 50 ? 'mid' : ''}"><i style="width:${share}%"></i></div>`;
const hpBar = (p) => bar(p.max ? Math.max(0, Math.min(100, (100 * p.hp) / p.max)) : 0);

function hpText(p) {
  const status = p.status && p.status !== 'healthy' ? ` <span class="st">${esc(p.status.replace(/ \(.*/, '').replace(/_/g, ' '))}</span>` : '';
  return `<span>HP <b>${p.hp}/${p.max}</b>${status}</span>`;
}

/** HP, ability, nature and item; a value the game does not report (yet) is left out. */
function traits(p) {
  const trait = ([label, value]) => (value ? `<span>${label} <b>${esc(value)}</b></span>` : '');
  const about = [
    ['Ability', p.ability],
    ['Nature', p.nature],
    ['IVs', p.ivs?.reduce((sum, iv) => sum + iv, 0)],
    ['Item', p.item || 'none'],
  ];
  return `<div class="about">${hpText(p)}${about.map(trait).join('')}</div>`;
}

const STATS = [
  ['HP', 0],
  ['Atk', 1],
  ['Def', 2],
  ['SpA', 4],
  ['SpD', 5],
  ['Speed', 3],
]; // the order players know -> the order the game keeps

function statRow(p) {
  const [up, down] = p.nature_effect || [];
  const stat = ([label, i]) => {
    const iv = p.ivs?.[i];
    const change = i === up ? 'up' : i === down ? 'down' : '';
    const known = iv === undefined ? '' : `<i class="${iv === 31 ? 'best' : ''}">IV ${iv}</i>`;
    const title = iv === undefined ? '' : `IV ${iv} of 31, EV ${p.evs[i]}${change ? `, ${change === 'up' ? 'raised' : 'lowered'} by its nature` : ''}`;
    return `<span class="${change}" title="${title}"><u>${label}</u><b>${p.stats[i]}</b>${known}</span>`;
  };
  return `<div class="stats">${STATS.map(stat).join('')}</div>`;
}

function moveRow([name, pp, power, type, full]) {
  return `<span class="${pp ? '' : 'no'}"><s style="background:${color(type)}" title="${TYPES[type]?.[0] || ''}"></s><u title="${esc(name)}">${esc(name)}</u>
    <em>${power > 1 ? `Power ${power}` : power ? 'Power varies' : 'Status'}</em><i>${pp}/${Math.max(pp, full)}</i></span>`;
}

function memberCard(p) {
  const full = state.cap && p.level >= state.cap;
  const place = (state.order || []).indexOf(p.pid) + 1;
  const order = place ? `<span class="pr" title="Training priority for the next boss">#${place}</span>` : '';
  const level = `<em class="${full ? 'full' : ''}">Lv ${p.level}${full ? ' cap' : ''}</em>`;
  return `<div class="mon box ${state.battle && state.party[state.battle.us_at]?.pid === p.pid ? 'act' : ''} ${p.hp ? '' : 'out'}" style="--type:${color(p.types?.[0])}">
    <div class="top"><img src="${sprite(p)}" alt=""><b>${esc(p.name)}</b>${genderSign(p)}${order}${p.pc ? '<span class="pc">In the PC</span>' : ''}<span class="types">${typeTags(p)}</span>${level}</div>${hpBar(p)}<div class="xp" title="Experience to the next level"><i style="width:${100 * p.exp}%"></i></div>
    ${traits(p)}${statRow(p)}<div class="mv">${p.moves.map(moveRow).join('')}</div></div>`;
}

// ── the bosses ──
let bossPicked = '';

let bossNext = '';

/** A strip of every battle that matters. Won ones show our highest level in them; those won before the journal kept it only say so. */
function drawBosses(s) {
  const kept = Object.fromEntries((s.bosses || []).map((b) => [b.boss, b]));
  const won = (name) => !!kept[name] || !!s.beaten?.includes(name);
  const next = FIGHTS.find(([name]) => name === s.cap_who && !won(name))?.[0];
  const shown = kept[bossPicked] || s.bosses?.at(-1);
  const tile = (fight) => {
    const [name, short, place, ace] = fight;
    const gone = name === 'Rival, Route 22' && !won(name) && won('Brock'); // he waits there only until the first badge
    const result = kept[name] ? `won <b>${kept[name].best}</b>` : won(name) ? 'won' : name === next ? 'next' : gone ? 'missed' : '';
    return `<button data-boss="${esc(name)}" class="${won(name) ? 'won' : name === next ? 'next' : ''}" ${kept[name] ? '' : 'disabled'} aria-pressed="${!!kept[name] && kept[name] === shown}">
      ${portrait(fight)}<strong>${esc(short)}</strong><small>${esc(place)}</small><p><span title="Level of its strongest Pokémon">Ace <b>${ace}</b></span>${result && `<span title="Our highest level in that fight">${result}</span>`}</p></button>`;
  };
  setHtml('bosses', FIGHTS.map(tile).join(''));
  const team = shown ? shown.team.map(([member, level]) => `${esc(member)} <b>${level}</b>`).join(', ') : '';
  setHtml('bossTeam', `<b>${FIGHTS.filter(([name]) => won(name)).length}</b> of ${FIGHTS.length} won. ${shown ? `Team before ${esc(shown.boss)}: ${team}` : 'Our level and team are kept here after each win'}`);
  if (next && next !== bossNext) {
    bossNext = next;
    const [strip, here] = [$('bosses'), $('bosses').querySelector('.next')];
    strip.scrollLeft = here.offsetLeft - strip.offsetLeft - 0.6 * strip.clientWidth; // what is behind us and what comes
  }
}

$('bosses').addEventListener(
  'wheel',
  (event) => {
    if (!event.deltaY || event.shiftKey) return;
    event.preventDefault();
    $('bosses').scrollLeft += event.deltaY;
  },
  { passive: false },
);
$('bosses').onclick = (event) => {
  bossPicked = event.target.closest('button')?.dataset.boss || bossPicked;
  drawBosses(state);
};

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
