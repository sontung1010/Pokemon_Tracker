"""Builds dex.json, details.json and every sprite sheet. Run: python3 build.py
index.html is page.html plus the sprite index: edit page.html, not index.html.
Sources: ../pokesprite (box icons, items, Unown), ./pokeapi (PokeAPI tables),
./art/f + fs (PokeAPI battle sprites, HeartGold/SoulSilver set for #1-493), ./art/bd (badges), ./art/tr (HGSS trainers, Pokemon Showdown)."""
import csv, json, os, re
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
REG = {'alola': 'Alola', 'galar': 'Galar', 'hisui': 'Hisui', 'paldea': 'Paldea'}
SKIP = ('mega', 'gmax', 'totem', 'cap', 'eternamax', 'primal', 'cosplay', 'belle', 'libre', 'phd', 'pop-star', 'rock-star', 'starter',
        'battle-bond', 'ash', 'zen', 'noble', 'busted', 'sunny', 'rainy', 'snowy', 'pirouette', 'noice', 'hangry', 'school', 'meteor',
        'blade', 'complete', 'ultra', 'crowned', 'gorging', 'gulping')

# Variants. Every entry is one thing you can put on a team. Fields: p = entry it evolves from, o = entry it changes from (Mega, Origin...),
# c = only looks different, so it is never rolled and does not count in the Pokedex, fn = full name when "Name (form)" reads badly
EXTRA = {  # entry id: (PokeAPI identifier, label, full name)
    '128-paldea-combat': ('tauros-paldea-combat-breed', 'Paldea', 'Paldean Tauros (Combat)'), '128-paldea-blaze': ('tauros-paldea-blaze-breed', 'Paldea', 'Paldean Tauros (Blaze)'),
    '128-paldea-aqua': ('tauros-paldea-aqua-breed', 'Paldea', 'Paldean Tauros (Aqua)'), '194-paldea': ('wooper-paldea', 'Paldea', None),
    '711-small': ('gourgeist-small', 'Small', None), '711-large': ('gourgeist-large', 'Large', None), '711-super': ('gourgeist-super', 'Super', None),
    '800-ultra': ('necrozma-ultra', 'Ultra', 'Ultra Necrozma'), '888-crowned': ('zacian-crowned', 'Crowned', None), '889-crowned': ('zamazenta-crowned', 'Crowned', None),
    '892-rapid-strike': ('urshifu-rapid-strike', 'Rapid Strike', None), '898-ice': ('calyrex-ice', 'Ice Rider', None), '898-shadow': ('calyrex-shadow', 'Shadow Rider', None),
    '901-bloodmoon': ('ursaluna-bloodmoon', 'Bloodmoon', None), '999-roaming': ('gimmighoul-roaming', 'Roaming', None),
    '1017-wellspring': ('ogerpon-wellspring-mask', 'Wellspring', None), '1017-hearthflame': ('ogerpon-hearthflame-mask', 'Hearthflame', None), '1017-cornerstone': ('ogerpon-cornerstone-mask', 'Cornerstone', None),
    '670-mega': ('floette-mega', 'Mega', 'Mega Floette'), '678-mega': ('meowstic-male-mega', 'Mega', 'Mega Meowstic'),
    '978-droopy': ('tatsugiri-droopy', 'Droopy', None), '978-stretchy': ('tatsugiri-stretchy', 'Stretchy', None), '978-mega': ('tatsugiri-curly-mega', 'Mega', 'Mega Tatsugiri (Curly)'),
    '978-droopy-mega': ('tatsugiri-droopy-mega', 'Mega', 'Mega Tatsugiri (Droopy)'), '978-stretchy-mega': ('tatsugiri-stretchy-mega', 'Mega', 'Mega Tatsugiri (Stretchy)'),
    '931-blue': ('squawkabilly-blue-plumage', 'Blue', None), '931-yellow': ('squawkabilly-yellow-plumage', 'Yellow', None), '931-white': ('squawkabilly-white-plumage', 'White', None),
    '925-three': ('maushold-family-of-three', 'Family of Three', None), '982-three': ('dudunsparce-three-segment', 'Three-Segment', None),
    '25-partner': ('pikachu-starter', 'Partner', 'Partner Pikachu'), '133-partner': ('eevee-starter', 'Partner', 'Partner Eevee'), '849-gmax': ('toxtricity-amped-gmax', 'Gigantamax', 'Gigantamax Toxtricity'),
    '892-gmax': ('urshifu-single-strike-gmax', 'Gigantamax', 'Gigantamax Urshifu (Single Strike)'), '892-rapid-strike-gmax': ('urshifu-rapid-strike-gmax', 'Gigantamax', 'Gigantamax Urshifu (Rapid Strike)')}
SAME = ('magearna-original-mega', 'toxtricity-low-key-gmax', 'meowstic-female-mega')  # copies of a variant already listed; male and female are one entry
# Forms PokeAPI files under the same Pokemon, so stats are shared: entry id -> (label, sprite path, type)
FORMS = {f'{n}-east': ('East', f'{n}-east', None) for n in (422, 423)}
FORMS |= {f'{n}-{q}': (q.capitalize(), f'{n}-{q}', None) for n in (585, 586) for q in ('summer', 'autumn', 'winter')}
FORMS |= {f'{n}-{t}': (t.capitalize(), f'{n}-{t}', t) for n in (493, 773) for t in 'fighting flying poison ground rock bug ghost steel fire water grass electric psychic ice dragon dark fairy'.split()}
FORMS['172-spiky-eared'] = ('Spiky-eared', '172-spiky-eared', None)
# What the ordinary entry is called when it has siblings
PLAIN = {386: 'Normal', 413: 'Plant', 422: 'West', 423: 'West', 487: 'Altered', 492: 'Land', 493: 'Normal', 550: 'Red-Striped', 585: 'Spring', 586: 'Spring',
         641: 'Incarnate', 642: 'Incarnate', 645: 'Incarnate', 710: 'Average', 711: 'Average', 718: '50%', 720: 'Confined', 741: 'Baile', 745: 'Midday', 773: 'Normal',
         849: 'Amped', 888: 'Hero', 889: 'Hero', 892: 'Single Strike', 905: 'Incarnate', 925: 'Family of Four', 931: 'Green', 978: 'Curly', 982: 'Two-Segment', 999: 'Chest', 1017: 'Teal'}
def extras():
    out = {i: v for i, v in EXTRA.items()}; done = {v[0] for v in EXTRA.values()}
    for r in rd('pokemon'):
        q = r['identifier']
        if r['is_default'] == '1' or q in done or q in SAME: continue
        n = int(r['species_id'])
        for suf, label, pre in (('-mega-x', 'Mega X', 'Mega {} X'), ('-mega-y', 'Mega Y', 'Mega {} Y'), ('-mega-z', 'Mega Z', 'Mega {} Z'), ('-mega', 'Mega', 'Mega {}'), ('-primal', 'Primal', 'Primal {}'), ('-gmax', 'Gigantamax', 'Gigantamax {}')):
            if q.endswith(suf): out[f'{n}{suf}'] = (q, label, pre.format(names[n])); break
    return out
COSMETIC = {647, 774, 801, 893}  # Keldeo, Minior, Magearna, Zarude
def origin(i, form):
    if i in COSMETIC: return str(i)
    if form == 'mega' and i == 670: return '670-eternal'
    if form.endswith('-mega') or form.endswith('-gmax'): return f"{i}-{form.rsplit('-', 1)[0]}"
    if form.split('-')[0] in ('mega', 'gmax', 'primal', 'origin', 'therian', 'crowned', 'unbound', 'sky', 'ultra') or i in (386, 479, 493, 646, 773, 800, 898, 1017): return str(i)
# evolutions that only one variant can reach
FROM = {862: '264-galar', 863: '52-galar', 864: '222-galar', 865: '83-galar', 866: '122-galar', 867: '562-galar', 902: '550-white-striped', 903: '215-hisui', 904: '211-hisui', 980: '194-paldea'}
NOEVO = {'670-eternal', '901-bloodmoon', '25-partner', '172-spiky-eared'}
# version groups that hold a variant. Before Sun/Moon PokeAPI has no list, so: first group that has it. 5 RS, 6 E, 7 FRLG, 8 DP, 9 Pt, 10 HGSS, 11 BW, 14 B2W2, 15 XY, 16 ORAS, 23 BDSP
OLD = (8, 9, 10, 11, 14, 15, 16)
SINCE = {422: 8, 423: 8, 493: 8, 585: 11, 586: 11, 386: 8, 413: 8, 479: 9, 487: 9, 492: 9, 550: 11, 641: 14, 642: 14, 645: 14, 646: 14, 647: 14, 710: 15, 711: 15, 720: 16}
def groups(i, form, pid):
    v = {k for k in VG + (23,) if int(pid) in INGAME[k]}
    if 'gmax' in form: v = {20}
    elif form == 'partner': v = {19}
    elif form == 'spiky-eared': v = {10}
    elif form.split('-')[0] in ('mega', 'primal'):
        if 10033 <= int(pid) <= 10060: v |= {15, 16}
        elif 10062 <= int(pid) <= 10090: v.add(16)
    elif form == 'eternal': v = {30}  # sat unreleased in the older games
    elif form in ('white-striped', 'origin') and i in (483, 484, 550): pass
    elif i in SINCE and 'mega' not in form: v |= {k for k in OLD if k >= (15 if form == 'fairy' else SINCE[i])}
    return sorted(v)
# Pokedex "height" is body length for these. The number is how much longer the body is than the longest side of its sprite, judged by eye: 1 = drawn straight, 2 = coiled or reared up
LEN = {k: 1 for k in (86, 87, 118, 119, 129, 131, 170, 171, 193, 211, 223, 226, 318, 319, 320, 321, 339, 340, 349, 364, 369, 370, 382, 456, 457, 458, 469, 535, 550, 594, 602, 618, 693, 737, 746, 771, 779, 846, 847, 902, 904, 963, 964, 976, 977, 978, 1004)}
LEN |= {10: 1.2, 13: 1.1, 265: 1.2, 23: 2.2, 24: 2.4, 95: 1.8, 130: 1.9, '130-mega': 1.5, 147: 1.6, 148: 2, 162: 1.8, 206: 1.2, 208: 1.7, '208-mega': 1.2, 336: 2, 350: 2.4, 367: 1.6, 368: 1.3, 380: 1.1, 381: 1.1, 384: 2.4, '384-mega': 1.9,
        '487-origin': 1.7, 497: 2.2, 603: 1.7, 604: 1.6, 780: 1.7, 804: 1.2, 843: 1.6, 844: 3, 850: 1.4, 851: 1.7, 885: 1.1, 886: 1.5, 887: 1.6, 890: 1.4, 968: 1.3, 982: 1.2}
skip = lambda f: f in SKIP or any(p in SKIP for p in f.split('-'))
def root(i):
    while sp[i]['evolves_from_species_id']: i = int(sp[i]['evolves_from_species_id'])
    return i
srt = lambda l: [t for _, t in sorted(l)]
rows, files, X, PIDS = [], ['../unknown.png'], extras(), {}
def add(i, form, pid, file, label=None, fn=None, typ=None):
    s = sp[i]
    PIDS[f'{i}-{form}' if form else str(i)] = pid
    r = {'i': f'{i}-{form}' if form else str(i), 'n': i, 'name': names[i], 's': 0, 't': srt(types[pid]),
         'g': int(s['generation_id']), 'r': root(i), 'd': dexes.get(i, [])}
    if form: r['f'] = label or REG.get(form, '10%' if form == '10' else form.replace('-', ' ').capitalize())
    if fn: r['fn'] = fn
    elif not form and i in PLAIN: r['fn'] = f'{names[i]} ({PLAIN[i]})'
    if typ: r['t'] = [typ]
    o = origin(i, form) if form else None
    if o: r['o'] = o
    elif s['evolves_from_species_id'] and r['i'] not in NOEVO: r['p'] = FROM.get(i) or f"{s['evolves_from_species_id']}-{form}"  # same-form ancestor, checked below
    if form and i in COSMETIC: r['c'] = 1
    if s['is_legendary'] == '1' or s['is_mythical'] == '1' or i in UB: r['l'] = 1
    if not form and pid in past: r['pt'] = [[g, srt(t)] for g, t in sorted(past[pid].items()) if t]
    big = default[i] if 'gmax' in form else pid  # Gigantamax lasts 3 turns: use the everyday size
    r['h'], r['w'] = int(MON[big]['height']), int(MON[big]['weight'])
    if SPEED.get(pid, 0) >= 100: r['sp'] = 1
    if r['r'] in MOON or i in MOON: r['m'] = 1
    if LEN.get(r['i'], LEN.get(i)): r['len'] = LEN.get(r['i'], LEN.get(i))
    v = groups(i, form, pid) if form else [k for k in VG if int(pid) in INGAME[k]]
    if v: r['v'] = v
    if file: r['s'] = len(files); files.append(file)
    rows.append(r)
def add_extras(i, slug):
    def icon(*c):
        return next((f + '.png' for f in c if slug and all(os.path.exists(f'{PS}/pokemon-gen8/{k}/{f}.png') for k in ('regular', 'shiny'))), None)
    for k, (q, label, fn) in X.items():
        n, form = k.split('-', 1)
        if int(n) == i: add(i, form, ident[q]['id'], icon(q, f'{slug}-{form}'), label, fn)
    for k, (label, _, typ) in FORMS.items():
        n, form = k.split('-', 1)
        if int(n) == i: add(i, form, default[i], icon(f'{slug}-{form}'), label, None, typ)
for i in sorted(sp):
    e = sprites.get(f'{i:03d}')
    if not e: add(i, '', default[i], None); add_extras(i, None); continue
    slug = e['slug']['eng']
    add(i, '', default[i], slug + '.png')
    for f, x in e['gen-8']['forms'].items():
        if f == '$' or skip(f): continue
        q = ident.get(f'{slug}-{f}') or (ident.get(f'{slug}-{f}-standard') if f in REG else None)
        if not q or q['is_default'] == '1': continue
        p = f'{slug}-{f}.png'
        if x.get('is_alias_of') or not os.path.exists(f'{PS}/pokemon-gen8/regular/{p}'): continue
        if f'{i}-{f}' not in X: add(i, f, q['id'], p)
    add_extras(i, slug)
ids = {r['i'] for r in rows}
for r in rows:
    if 'p' in r and r['p'] not in ids: r['p'] = r['p'].split('-')[0]
    for k in 'po': assert r.get(k) is None or r[k] in ids, r
assert len(ids) == len(rows)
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
for r in rows:
    for d, u in (('f', ''), ('fs', 'shiny/')):
        if os.path.exists(f"{H}/art/{d}/{r['i']}.png"): continue
        import urllib.request
        u = f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{u}{FORMS[r['i']][1] if r['i'] in FORMS else ident[X[r['i']][0]]['id']}.png"
        print('fetching', r['i'], d); open(f"{H}/art/{d}/{r['i']}.png", 'wb').write(urllib.request.urlopen(u, timeout=30).read())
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
# badges 1-77, then Alola's Z-Crystals and Hisui's plates (order of badges.js), doubled so they match the badges
BX = [f'z-crystals/{t}ium-z--held' for t in 'normal fightin water fir grass rock electr ghost darkin fair ground'.split()] + [f'plate/{t}' for t in 'insect meadow flame zap icicle'.split()]
os.makedirs(f'{H}/art/bx', exist_ok=True)
for k, p in enumerate(BX):
    a = Image.open(f'{PS}/items/{p}.png').convert('RGBA'); a = a.crop(a.getbbox()); a.resize((a.width * 3, a.height * 3), 0).save(f'{H}/art/bx/{k + 78}.png')
badges = strip([(str(i), f'{H}/art/{"bd" if i < 78 else "bx"}/{i}.png') for i in range(1, 78 + len(BX))], 80, 8, 'badges.png')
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

# details.json: what the run page shows about one Pokemon, by entry id where it differs per variant. Loaded only when a run is opened.
en = lambda n, k: {int(r[k]): r['name'] for r in rd(n)}
STAT, base, old = {'1': 0, '2': 1, '3': 2, '4': 3, '5': 4, '6': 5, '9': 3}, {}, {}
for r in rd('pokemon_stats'): base.setdefault(r['pokemon_id'], [0] * 6)[STAT[r['stat_id']]] = int(r['base_stat'])
for r in rd('pokemon_stats_past'): old.setdefault(r['pokemon_id'], {}).setdefault(int(r['generation_id']), {})[r['stat_id']] = int(r['base_stat'])
ab, abold = {}, {}
for r in rd('pokemon_abilities'): ab.setdefault(r['pokemon_id'], [0, 0, 0])[int(r['slot']) - 1] = int(r['ability_id'])
for r in rd('pokemon_abilities_past'): abold.setdefault(r['pokemon_id'], {}).setdefault(int(r['generation_id']), {})[int(r['slot']) - 1] = int(r['ability_id'] or 0)
def past_list(cur, ch, key):  # [[last generation it applied to, values]...], oldest first
    out, v = [], list(cur)
    for g in sorted(ch, reverse=True):
        v = list(v)
        for k, x in ch[g].items():
            for j in key(k): v[j] = x
        out.append([g, v])
    return out[::-1]
mvn, vgen = en('move_names', 'move_id'), {r['id']: int(r['generation_id']) for r in rd('version_groups')}
mv = {int(r['id']): [mvn[int(r['id'])], tname[r['type_id']], int(r['power'] or 0), int(r['accuracy'] or 0), int(r['damage_class_id'])] for r in rd('moves') if int(r['id']) < 10000 and int(r['id']) in mvn}
mold = {}  # values a move had before the generation that changed it
for r in rd('move_changelog'):
    c = {k: v for k, v in (('t', tname.get(r['type_id'])), ('p', int(r['power'] or 0)), ('a', int(r['accuracy'] or 0))) if v}
    if c: mold.setdefault(r['move_id'], []).append([vgen[r['changed_in_version_group_id']], c])
itn, gi = en('item_names', 'item_id'), {}
for r in rd('item_game_indices'):
    if int(r['item_id']) in itn and 2 <= int(r['generation_id']) <= 7: gi.setdefault(int(r['generation_id']), {})[int(r['game_index'])] = itn[int(r['item_id'])]
fut = {}  # later generations keep earlier numbers: store the newest list and only the differences
for g in (7, 6, 5, 4): fut[g] = {k: v for k, v in gi[g].items() if g == 7 or gi[7].get(k) != v}
for g in (3, 2): fut[g] = gi.get(g, {})
fut[2].update({74: 'PSNCureBerry', 78: 'PRZCureBerry', 79: 'Burnt Berry', 80: 'Ice Berry', 83: 'Bitter Berry', 84: 'Mint Berry', 104: 'Pink Bow', 105: 'Stick',
               109: 'Miracle Berry', 150: 'Mystery Berry', 170: 'Polkadot Bow', 173: 'Berry', 174: 'Gold Berry', 21: 'Max Elixir'})  # PokeAPI gives these their later names
nat = [[r['identifier'].capitalize(), int(r['decreased_stat_id']) - 1, int(r['increased_stat_id']) - 1] for r in sorted(rd('natures'), key=lambda r: int(r['game_index']))]
eff, effold = {}, {}
for r in rd('type_efficacy'):
    if r['damage_factor'] != '100' and int(r['target_type_id']) < 19: eff.setdefault(tname[r['damage_type_id']], {})[tname[r['target_type_id']]] = int(r['damage_factor']) / 100
for r in rd('type_efficacy_past'): effold.setdefault(tname[r['damage_type_id']], {})[tname[r['target_type_id']]] = [int(r['generation_id']), int(r['damage_factor']) / 100]
# places a Pokémon can be met, as numbered in the saves of each generation (places/ holds PKHeX's English lists)
def places(name, base=0):
    out = {}
    for k, v in enumerate(open(f'places/{name}.txt', encoding='utf-8-sig').read().split('\n')):
        v = re.sub(r'\s*\((?:FRLG|E|RSE|RS)\)', '', v.strip().strip('—－-')).strip()
        if v: out[base + k] = v[2:] if v.startswith('a ') else v
    return out
loc = {2: places('gsc_00000'), 3: places('rsefrlg_00000'), 4: {**places('hgss_00000'), **places('hgss_02000', 2000), **places('hgss_03000', 3000)},
       **{g: {**places(n + '_00000'), **places(n + '_30000', 30000), **places(n + '_40000', 40000)} for g, n in ((5, 'bw2'), (6, 'xy'), (7, 'sm'))}}
# league.json: teams and levels of Gym Leaders (g), the first League (f) and its rematch (r), from pokemondb.net, Gen 1-4 corrected against the pret disassemblies; a trainer with several possible teams lists them all together
D = {'lg': json.load(open(f'{H}/league.json', encoding='utf-8')), 'loc': loc, 'mv': mv, 'mold': mold, 'it': fut, 'ab': en('ability_names', 'ability_id'), 'nat': nat, 'eff': eff, 'effold': effold,
     'gr': {i: int(s['growth_rate_id']) for i, s in sp.items()}, 'gd': {i: int(s['gender_rate']) for i, s in sp.items()}, 'st': {}, 'stold': {}, 'eab': {}, 'abold': {}}
for r in rows:
    p = PIDS[r['i']]; D['st'][r['i']] = base[p]
    if p in old: D['stold'][r['i']] = past_list(base[p], old[p], lambda k: (3, 4) if k == '9' else (STAT[k],))
    D['eab'][r['i']] = ab.get(p, [0, 0, 0])
    if p in abold: D['abold'][r['i']] = past_list(ab[p], abold[p], lambda k: (k,))
json.dump(D, open(f'{H}/details.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('details.json', os.path.getsize(f'{H}/details.json'))
src = open(f'{H}/page.html', encoding='utf-8').read()
open(f'{H}/index.html', 'w', encoding='utf-8').write(src.replace('@@IDX@@', open(f'{H}/art/index.json').read()))
