"""Builds dex.json and every sprite sheet. Run: python3 build.py
index.html is page.html plus the sprite index: edit page.html, not index.html.
Sources: ../pokesprite (box icons, items, Unown), ./pokeapi (PokeAPI tables),
./art/f + fs (PokeAPI battle sprites, HeartGold/SoulSilver set for #1-493), ./art/bd (badges), ./art/tr (HGSS trainers, Pokemon Showdown)."""
import csv, json, os
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__))
PS = os.path.join(H, '..', 'pokesprite')
rd = lambda n: list(csv.DictReader(open(f'{H}/pokeapi/{n}.csv', encoding='utf-8')))
tname = {r['id']: r['identifier'] for r in rd('types')}
types, past, dexes = {}, {}, {}
for r in rd('pokemon_types'): types.setdefault(r['pokemon_id'], []).append((int(r['slot']), tname[r['type_id']]))
for r in rd('pokemon_types_past'): past.setdefault(r['pokemon_id'], {}).setdefault(int(r['generation_id']), []).append((int(r['slot']), tname[r['type_id']]))
for r in rd('pokemon_dex_numbers'):
    p = int(r['pokedex_id'])
    if p not in (1, 11, 36): dexes.setdefault(int(r['species_id']), []).append(p)
names = {int(r['pokemon_species_id']): r['name'] for r in rd('pokemon_species_names') if r['local_language_id'] == '9'}
sp = {int(r['id']): r for r in rd('pokemon_species')}
MON = {r['id']: r for r in rd('pokemon')}
SPEED = {r['pokemon_id']: int(r['base_stat']) for r in rd('pokemon_stats') if r['stat_id'] == '6'}
INGAME = {int(k): set(v) for k, v in json.load(open(f'{H}/pokeapi/in_game.json')).items()}
VG = (17, 18, 19, 20, 24, 25, 30)
MOON = {29, 32, 35, 39, 173, 174, 300, 517}  # families that evolve with a Moon Stone
ident = {r['identifier']: r for r in rd('pokemon')}
default = {int(r['species_id']): r['id'] for r in rd('pokemon') if r['is_default'] == '1'}
sprites = json.load(open(f'{PS}/data/pokemon.json', encoding='utf-8'))
UB = {793, 794, 795, 796, 797, 798, 799, 803, 804, 805, 806}
REG = {'alola': 'Alola', 'galar': 'Galar', 'hisui': 'Hisui'}
SKIP = ('mega', 'gmax', 'totem', 'cap', 'eternamax', 'primal', 'cosplay', 'belle', 'libre', 'phd', 'pop-star', 'rock-star', 'starter',
        'battle-bond', 'ash', 'zen', 'noble', 'busted', 'sunny', 'rainy', 'snowy', 'pirouette', 'noice', 'hangry', 'school', 'meteor',
        'blade', 'complete', 'ultra', 'crowned', 'gorging', 'gulping')

skip = lambda f: f in SKIP or any(p in SKIP for p in f.split('-'))
def root(i):
    while sp[i]['evolves_from_species_id']: i = int(sp[i]['evolves_from_species_id'])
    return i
srt = lambda l: [t for _, t in sorted(l)]
rows, files = [], ['../unknown.png']
def add(i, form, pid, file):
    s = sp[i]
    r = {'i': f'{i}-{form}' if form else str(i), 'n': i, 'name': names[i], 's': 0, 't': srt(types[pid]),
         'g': int(s['generation_id']), 'r': root(i), 'd': dexes.get(i, [])}
    if form: r['f'] = REG.get(form, '10%' if form == '10' else form.replace('-', ' ').capitalize())
    if s['evolves_from_species_id']: r['p'] = int(s['evolves_from_species_id'])
    if s['is_legendary'] == '1' or s['is_mythical'] == '1' or i in UB: r['l'] = 1
    if not form and pid in past: r['pt'] = [[g, srt(t)] for g, t in sorted(past[pid].items()) if t]
    r['h'], r['w'] = int(MON[pid]['height']), int(MON[pid]['weight'])
    if SPEED.get(pid, 0) >= 100: r['sp'] = 1
    if r['r'] in MOON or i in MOON: r['m'] = 1
    if s['shape_id'] in ('2', '3'): r['len'] = 1  # serpents and fish: Pokedex "height" is body length
    v = [k for k in VG if int(pid) in INGAME[k]]
    if v: r['v'] = v
    if file: r['s'] = len(files); files.append(file)
    rows.append(r)
for i in sorted(sp):
    e = sprites.get(f'{i:03d}')
    if not e: add(i, '', default[i], None); continue
    slug = e['slug']['eng']
    add(i, '', default[i], slug + '.png')
    for f, x in e['gen-8']['forms'].items():
        if f == '$' or skip(f): continue
        q = ident.get(f'{slug}-{f}') or (ident.get(f'{slug}-{f}-standard') if f in REG else None)
        if not q or q['is_default'] == '1': continue
        p = f'{slug}-{f}.png'
        if x.get('is_alias_of') or not os.path.exists(f'{PS}/pokemon-gen8/regular/{p}'): continue
        add(i, f, q['id'], p)
W, C = (68, 56), 32
def sheet(kind, out):
    im = Image.new('RGBA', (C * W[0], -(-len(files) // C) * W[1]))
    for k, f in enumerate(files):
        a = Image.open(f'{PS}/pokemon-gen8/{kind}/{f}').convert('RGBA'); assert a.size == W, f
        im.paste(a, (k % C * W[0], k // C * W[1]))
    if out: im.save(f'{H}/{out}', optimize=True)
    return im
reg = sheet('regular', 'sprites.png'); sheet('shiny', 'shiny.png')
g = Image.new('RGBA', reg.size, (128, 128, 128, 0)); g.putalpha(reg.getchannel('A').point(lambda v: 90 if v > 120 else 0))
g.quantize(4, method=2).save(f'{H}/shadow.png', optimize=True)
# battle sprites: one sheet per generation, 24 columns of 96px cells; b = visible box inside the cell
by = {}
for r in rows: by.setdefault(r['g'], []).append(r)
for g, l in by.items():
    for d, suf in (('f', ''), ('fs', 's')):
        im = Image.new('RGBA', (24 * 96, -(-len(l) // 24) * 96))
        for k, r in enumerate(l):
            a = Image.open(f"{H}/art/{d}/{r['i']}.png").convert('RGBA')
            bb = a.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox()
            if d == 'f': r['k'], r['b'] = k, [bb[2] - bb[0], bb[3] - bb[1]]
            a = a.crop(bb); im.paste(a, (k % 24 * 96, k // 24 * 96))
            if d == 'fs' and list(a.size) != r['b']: r['bs'] = list(a.size)
        im.save(f'{H}/front{g}{suf}.png', optimize=True)
def strip(paths, size, cols, out, crop=False):
    im, box = Image.new('RGBA', (cols * size, -(-len(paths) // cols) * size)), {}
    for k, (n, p) in enumerate(paths):
        a = Image.open(p).convert('RGBA')
        if crop: a = a.crop(a.getbbox())
        if max(a.size) > size: a.thumbnail((size, size), Image.LANCZOS)
        x, y = (0, 0) if crop else ((size - a.width) // 2, (size - a.height) // 2)
        im.paste(a, (k % cols * size + x, k // cols * size + y)); box[n] = [k, *a.size] if crop else k
    im.save(f'{H}/{out}', optimize=True); return box
TR = [f[:-4] for f in sorted(os.listdir(f'{H}/art/tr'))]
trainers = strip([(t[:-5] if t.endswith('-gen4') else t, f'{H}/art/tr/{t}.png') for t in TR], 80, 10, 'trainers.png', True)
IT = """ball/poke ball/fast ball/heavy ball/level ball/love ball/lure ball/friend ball/moon ball/sport ball/park
key-item/rainbow-wing key-item/silver-wing key-item/clear-bell key-item/tidal-bell key-item/red-scale key-item/mystery-egg key-item/vs-seeker key-item/vs-recorder key-item/journal
key-item/apricorn-box key-item/squirt-bottle key-item/secret-potion key-item/town-map key-item/bicycle key-item/machine-part key-item/lost-item key-item/pass key-item/unown-report key-item/blue-card key-item/coin-case
hold-item/everstone hold-item/metronome other-item/soothe-bell hold-item/iron-ball hold-item/lucky-egg hold-item/leftovers hold-item/amulet-coin ev-item/macho-brace medicine/rage-candy-bar valuable-item/slowpoke-tail
other-item/escape-rope other-item/repel evo-item/sun-stone evo-item/moon-stone evo-item/water-stone apricorn/red apricorn/blue apricorn/yellow apricorn/green apricorn/pink apricorn/white apricorn/black""".split()
items = strip([(p.replace('apricorn/', 'apricorn-').split('/')[-1], f'{PS}/items/{p}.png') for p in IT] + [('champion', f'{PS}/misc/ribbon/champion-ribbon.png')], 32, 10, 'items.png')
badges = strip([(str(i), f'{H}/art/bd/{i}.png') for i in range(1, 17)], 80, 8, 'badges.png')
U = 'abcdefghijklmnopqrstuvwxyz'
unown = Image.new('RGBA', (26 * 34, 34))
for k, c in enumerate(U):
    p = f'{PS}/pokemon-gen8/regular/unown-{c}.png'
    a = Image.open(p if os.path.exists(p) else f'{PS}/pokemon-gen8/regular/unown.png').convert('RGBA'); a = a.crop(a.getbbox())
    unown.paste(a, (k * 34 + (34 - a.width) // 2, 34 - a.height))
unown.save(f'{H}/unown.png', optimize=True)
Image.open(f'{PS}/pokemon-gen8/egg.png').convert('RGBA').save(f'{H}/egg.png')
json.dump({'trainers': trainers, 'items': items}, open(f'{H}/art/index.json', 'w'), separators=(',', ':'))
with open(f'{H}/dex.json', 'w', encoding='utf-8') as o:
    o.write('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]\n')
print(len(rows), {g: len(l) for g, l in by.items()})
src = open(f'{H}/page.html', encoding='utf-8').read()
open(f'{H}/index.html', 'w', encoding='utf-8').write(src.replace('@@IDX@@', open(f'{H}/art/index.json').read()))
