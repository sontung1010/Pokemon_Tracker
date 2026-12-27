# The build of one Pokémon in one game, its parts chosen together: Ability and Attack or Sp. Atk (tried in every combination, from its base stats,
# types and the moves it can have in that game), then the Nature that goes with them, and which IVs matter. Move flags, and the ratings of Abilities not listed here, come from Pokémon Showdown.
import json,os
D=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','details.json'),encoding='utf-8'));MV,MOLD=D['mv'],D['mold']
PHYS={'normal','fighting','flying','poison','ground','rock','bug','ghost','steel'} # until Generation 3 the type decides
HITS={**{k:3 for k in'Double Slap|Comet Punch|Fury Attack|Pin Missile|Spike Cannon|Barrage|Fury Swipes|Bone Rush|Arm Thrust|Bullet Seed|Icicle Spear|Rock Blast|Tail Slap|Water Shuriken|Scale Shot|Triple Kick|Surging Strikes|Triple Dive'.split('|')},**{k:2 for k in'Double Kick|Twineedle|Bonemerang|Double Hit|Dual Chop|Gear Grind|Dual Wingbeat|Double Iron Bash|Dragon Darts|Twin Beam|Tachyon Cutter'.split('|')},'Triple Axel':4,'Population Bomb':7}
# not a fair measure of the user's own Attack or Sp. Atk, or it follows whichever is higher
SKIP=set('Foul Play|Body Press|Struggle|Hidden Power|Tera Blast|Photon Geyser|Fling|Natural Gift|Beat Up|Bide|Shell Side Arm|Tera Starstorm|Self-Destruct|Explosion|Misty Explosion|Memento|Final Gambit|Synchronoise|Last Resort|Belch|Snore|Spit Up|Future Sight|Doom Desire|Judgment|Techno Blast|Multi-Attack'.split('|'))
HALF=set('Hyper Beam|Giga Impact|Blast Burn|Hydro Cannon|Frenzy Plant|Rock Wrecker|Roar of Time|Prismatic Laser|Eternabeam|Meteor Assault|Solar Beam|Solar Blade|Skull Bash|Razor Wind|Sky Attack|Focus Punch|Dream Eater|Fake Out|First Impression|Steel Beam|Mind Blown|Chloroblast|Meteor Beam|Electro Shot|Freeze Shock|Ice Burn|Shadow Force|Phantom Force|Sky Drop|Dig|Dive|Fly|Bounce|Head Smash|Steel Roller|Burn Up|Double Shock|Sucker Punch|Thunderclap|Upper Hand|Gigaton Hammer|Blood Moon|Hyperspace Fury|Pay Day|Uproar'.split('|'))
UPA=set("Swords Dance|Dragon Dance|Bulk Up|Shift Gear|Coil|Hone Claws|Belly Drum|Victory Dance|Howl|Meditate|Sharpen".split('|'));UPS=set("Nasty Plot|Calm Mind|Quiver Dance|Tail Glow|Geomancy|Torch Song|Take Heart".split('|'))
RECOIL=set('Double-Edge|Take Down|Submission|Brave Bird|Flare Blitz|Volt Tackle|Wood Hammer|Wild Charge|Head Charge|Light of Ruin|Wave Crash|Outrage|Thrash|Petal Dance|Superpower|Close Combat|Overheat|Leaf Storm|Draco Meteor|Psycho Boost|Fleur Cannon|Raging Fury|Headlong Rush|Armor Cannon|Make It Rain'.split('|'))
FL=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'moveflags.json'),encoding='utf-8'));RATE=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'abilityrates.json'),encoding='utf-8'))
QUICK={'Bullet Punch','Mach Punch','Aqua Jet','Ice Shard','Shadow Sneak','Quick Attack','Vacuum Wave','Accelerock'} # weak moves that strike first: what Technician is for
def move(k,gen,ab='',ty=()):
    m=MV.get(str(k))
    if not m or m[0] in SKIP:return None
    n,t,p,a,c=m[:5]
    for g,o in sorted(MOLD.get(str(k),[]),key=lambda x:-x[0]):
        if gen<g:t,p,a=o.get('t',t),o.get('p',p),o.get('a',a)
    if c==1 or not p or p<10:return(n,t,0,1)
    if gen<4:c=2 if t in PHYS else 3
    v=min(p*HITS.get(n,1),130)*boost(ab,n,t,p,c,ty,gen)*hit(ab,a)
    return n,t,v*(.5 if n in HALF else (1 if ab in('Rock Head','Magic Guard') and 'r' in FL.get(n,'') or ab=='Contrary' and 'd' in FL.get(n,'') else .85) if n in RECOIL else 1),c
hit=lambda ab,a:1 if ab=='No Guard' or not a else min(a*(1.3 if ab=='Compound Eyes' else 1.1 if ab=='Victory Star' else 1),100)/100
# what an Ability does for one move
TYPE={'Steelworker':('steel',1.5),'Rocky Payload':('rock',1.5),'Transistor':('electric',1.3),"Dragon's Maw":('dragon',1.5),'Dragon’s Maw':('dragon',1.5),'Water Bubble':('water',2),'Dark Aura':('dark',1.33),'Fairy Aura':('fairy',1.33),'Blaze':('fire',1.04),'Torrent':('water',1.04),'Overgrow':('grass',1.04),'Swarm':('bug',1.04),
  'Drought':('fire',1.5),'Drizzle':('water',1.5),'Electric Surge':('electric',1.3),'Grassy Surge':('grass',1.3),'Psychic Surge':('psychic',1.3),'Orichalcum Pulse':('fire',1.5),'Hadron Engine':('electric',1.3),'Flash Fire':('fire',1.05)}
FLAG={'Tough Claws':('c',1.3),'Iron Fist':('p',1.2),'Strong Jaw':('b',1.5),'Mega Launcher':('u',1.5),'Sharpness':('s',1.5),'Punk Rock':('o',1.3),'Reckless':('r',1.2),'Sheer Force':('x',1.3),'Contrary':('d',1.5)}
SKIN={'Aerilate':'flying','Pixilate':'fairy','Refrigerate':'ice','Galvanize':'electric'}
def boost(ab,n,t,p,c,ty,gen):
    f=FL.get(n,'');q=1
    if ab in TYPE and TYPE[ab][0]==t:q=TYPE[ab][1]
    elif ab in FLAG and FLAG[ab][0] in f:q=FLAG[ab][1]
    elif ab=='Technician' and p<=60:q=1.5
    elif ab=='Adaptability' and t in ty:q=4/3
    elif ab in('Protean','Libero') and t not in ty:q=1.5 if gen<9 else 1.25
    elif ab=='Skill Link' and HITS.get(n)==3 and n!='Water Shuriken':q=5/3
    elif ab in SKIN and t=='normal':q=1.2*(1.5 if SKIN[ab] in ty and t not in ty else 1)
    elif ab=='Tinted Lens':q=1.25
    elif ab=='Scrappy' and t in('normal','fighting'):q=1.1
    elif ab=='Mold Breaker':q=1.05
    elif ab=='Analytic':q=1.12
    elif ab=='Serene Grace' and 'x' in f:q=1.25
    return q
# what it does for the whole build: (Attack, Sp. Atk, staying power). Numbers are for one long story with single battles: no partner, few switches, no weather team
WHOLE={'Huge Power':(2,1,1),'Pure Power':(2,1,1),'Gorilla Tactics':(1.35,1,1),'Hustle':(1.2,1,1),'Guts':(1.04,1,1.02),'Orichalcum Pulse':(1.33,1,1),'Hadron Engine':(1,1.33,1),'Solar Power':(1,1.02,.98),'Speed Boost':(1.35,1.35,1.05),'Moxie':(1.25,1,1),'Chilling Neigh':(1.25,1,1),'Grim Neigh':(1,1.25,1),'Beast Boost':(1.25,1.25,1),'Soul-Heart':(1,1.25,1),
  'Download':(1.2,1.2,1),'Supreme Overlord':(1.12,1.12,1),'Defiant':(1.06,1,1),'Competitive':(1,1.06,1),'Parental Bond':(1.25,1.25,1),'Magic Guard':(1.12,1.12,1.12),'Simple':(1.1,1.1,1.05),'Toxic Boost':(1.05,1,1),'Flare Boost':(1,1.05,1),'Sword of Ruin':(1.25,1,1),'Beads of Ruin':(1,1.25,1),'Intrepid Sword':(1.3,1,1),'Sniper':(1.03,1.03,1),'Super Luck':(1.05,1.05,1),
  'Stakeout':(1.05,1.05,1),'Unburden':(1.03,1.03,1),'Berserk':(1,1.08,1),'Justified':(1.02,1,1),'Prankster':(1.03,1.03,1.08),'Chlorophyll':(1.03,1.03,1),'Swift Swim':(1.03,1.03,1),'Sand Rush':(1.03,1.03,1),'Slush Rush':(1.03,1.03,1),'Surge Surfer':(1.03,1.03,1),'Infiltrator':(1.03,1.03,1),'Drought':(1,1,1.05),'Drizzle':(1,1,1.05),'Sand Stream':(1,1,1.08),'Snow Warning':(1,1,1.05),
  'Multitype':(1,1,1),'Illusion':(1.08,1.08,1.05),'Imposter':(1.4,1.4,1.4),'Good as Gold':(1,1,1.25),'Moody':(1.1,1.1,1.1),'Wonder Guard':(1,1,4),'Opportunist':(1.03,1.03,1),'Toxic Chain':(1.15,1.15,1.1),'Poison Touch':(1.05,1,1),'Gale Wings':(1.08,1,1),'Triage':(1.1,1.1,1.1),'Dancer':(1.02,1.02,1),'Merciless':(1,1,1),'Stance Change':(1,1,1),
  'Intimidate':(1,1,1.3),'Levitate':(1,1,1.2),'Multiscale':(1,1,1.35),'Shadow Shield':(1,1,1.35),'Regenerator':(1,1,1.15),'Thick Fat':(1,1,1.2),'Fur Coat':(1,1,1.5),'Ice Scales':(1,1,1.4),'Fluffy':(1,1,1.2),'Filter':(1,1,1.15),'Solid Rock':(1,1,1.15),'Prism Armor':(1,1,1.15),'Disguise':(1,1,1.3),'Sturdy':(1,1,1.15),'Water Bubble':(1,1,1.1),'Purifying Salt':(1,1,1.25),
  'Flash Fire':(1,1,1.15),'Water Absorb':(1,1,1.15),'Volt Absorb':(1,1,1.15),'Sap Sipper':(1.02,1,1.12),'Motor Drive':(1.02,1.02,1.1),'Lightning Rod':(1,1.03,1.12),'Storm Drain':(1,1.03,1.12),'Dry Skin':(1,1,1.1),'Earth Eater':(1,1,1.2),'Well-Baked Body':(1,1,1.15),'Wind Rider':(1.05,1,1.08),'Bulletproof':(1,1,1.06),'Stamina':(1,1,1.2),'Dauntless Shield':(1,1,1.15),'Unaware':(1,1,1.08),'Magic Bounce':(1,1,1.08),
  'Natural Cure':(1,1,1.05),'Shed Skin':(1,1,1.08),'Static':(1,1,1.07),'Flame Body':(1,1,1.07),'Effect Spore':(1,1,1.06),'Rough Skin':(1,1,1.06),'Iron Barbs':(1,1,1.06),'Poison Point':(1,1,1.05),'Cursed Body':(1,1,1.05),'Gooey':(1.03,1.03,1.04),'Tangling Hair':(1.03,1.03,1.04),'Clear Body':(1,1,1.05),'Queenly Majesty':(1,1,1.05),'Dazzling':(1,1,1.05),'Armor Tail':(1,1,1.05),'White Smoke':(1,1,1.04),'Shield Dust':(1,1,1.06),'Poison Heal':(1,1,1.06),'Trace':(1,1,1.08),'Marvel Scale':(1,1,1.03),
  'Limber':(1,1,1.03),'Immunity':(1,1,1.03),'Insomnia':(1,1,1.03),'Vital Spirit':(1,1,1.03),'Water Veil':(1,1,1.03),'Own Tempo':(1,1,1.02),'Oblivious':(1,1,1.02),'Inner Focus':(1,1,1.02),'Early Bird':(1,1,1.02),'Synchronize':(1,1,1.03),'Battle Armor':(1,1,1.04),'Shell Armor':(1,1,1.04),'Harvest':(1,1,1.04),'Heatproof':(1,1,1.06),'Soundproof':(1,1,1.02),'Overcoat':(1,1,1.02),'Pressure':(1,1,1.01),'Arena Trap':(1,1,1.05),'Shadow Tag':(1,1,1.05),'Magnet Pull':(1,1,1.01),
  'Weak Armor':(1.02,1.02,.97),'Klutz':(1,1,.97),'Stall':(1,1,.96),'Truant':(.55,.55,.8),'Slow Start':(.6,.8,.95),'Defeatist':(.8,.8,1),'Normalize':(.6,.6,1),'Color Change':(1,1,.98),'Run Away':(1,1,.99),'Honey Gather':(1,1,.99),'Rivalry':(.99,1,1),'Plus':(1,1,.99),'Minus':(1,1,.99),'Telepathy':(1,1,.99),'Friend Guard':(1,1,.99),'Healer':(1,1,.99),'Heavy Metal':(1,1,.99),'Emergency Exit':(1,1,.95),'Wimp Out':(1,1,.95)}
def whole(ab,gen):
    if gen<5 and ab in('Lightning Rod','Storm Drain','Sturdy'):return 1,1,1 # did nothing in a single battle until Generation 5
    if gen<5 and ab in('Drought','Drizzle','Sand Stream','Snow Warning'):return 1,1,1.12 # the weather never ended then
    return WHOLE.get(ab,(1,1,1+RATE.get(ab,1)/100))
def reach(o,gen,c,ab): # what four moves of one kind are worth: the best of each type, the later ones counting less
    best={};names=set()
    for src,w in((o['l'],1),(o['m'],.85)):
        for k in src:
            m=move(k,gen,ab,o['t'])
            if not m:continue
            names.add(m[0])
            if m[3]==c and m[2]:best[m[1]]=max(best.get(m[1],0),m[2]*w*(1.5 if m[1] in o['t'] else 1))
    v=sorted(best.values(),reverse=True)[:4];s=sum(x*w for x,w in zip(v,(1,.45,.25,.1)))
    return s*(1.1 if names&(UPA if c==2 else UPS) else 1)
def both(o,gen,ab): # how good it is as an attacker with Attack and with Sp. Atk, and how long it lasts
    f=whole(ab,gen);A,S=(o['a']+15)*f[0],(o['s']+15)*f[1];ra,rs=reach(o,gen,2,ab),reach(o,gen,3,ab)
    if ab=='Technician' and any((m:=move(k,gen)) and m[0] in QUICK and m[1] in o['t'] for k in o['l']+o['m']):ra*=1.25
    if ra==rs==0:ra=rs=1 # Ditto and the like: base stats alone
    # moves can be changed with TMs, base stats cannot: stats count in full, moves by their square root
    return A*ra**.5,S*rs**.5,f[2]
def build(o,gen,ab=None): # 's' for Sp. Atk, 'a' for Attack, and by how much
    a,s,_=both(o,gen,o['ab'] if ab is None else ab)
    return('s' if s>a or s==a and o['s']>o['a'] else 'a'),round(a/s,2) if s else 99
wall=lambda o,ab,gen:(lambda f:max(o['a']*f[0],o['s']*f[1]))(whole(ab,gen))<=80 and sum(o['b'][:3])>=4.6*max(o['a'],o['s'])
def ability(o,gen): # the slot (0, 1, 2 = Hidden Ability) of the best Ability; the first one when nothing is gained
    best=(0,0)
    for k,ab in enumerate(o['abs']):
        if not ab or ab in o['abs'][:k]:continue
        a,s,d=both(o,gen,ab);v=max(a,s)**(.6 if wall(o,ab,gen) else 1)*d**(1.6 if wall(o,ab,gen) else .8)
        if v>best[0]*1.0001:best=(v,k)
    return best[1]
def tera(o,gen,ab): # its own type with the strongest moves of its build
    b=build(o,gen,ab)[0];best={}
    for k in o['l']+o['m']:
        m=move(k,gen,ab,o['t'])
        if m and m[2] and m[3]==(3 if b=='s' else 2) and m[1] in o['t']:best[m[1]]=max(best.get(m[1],0),m[2])
    return max(best,key=best.get) if best else o['t'][0]
def nature(o,gen,i): # goes with the Ability and the attack above: its number in the games' order. The attack it is built for, or Speed where it is quick enough (base 80 and up) to use it
    hp,df,sd,sp=o['b'];b=build(o,gen)[0]
    if i.startswith('849'):return 15 if 'low-key' in i else 19 # Toxel's Nature decides its form: Modest for Low Key, Rash is the best Amped one
    if wall(o,o['ab'],gen): # a wall hardly attacks: more of its better defence, less of the attack it does not use
        return((5 if b=='s' else 8) if df>=sd else(20 if b=='s' else 23))
    return(10 if b=='s' else 13) if sp>=80 and o['ab']!='Speed Boost' else(15 if b=='s' else 3)
