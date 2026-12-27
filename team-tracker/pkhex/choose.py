# After a first run of Program.cs: picks the best Ability (and Tera type in Scarlet and Violet) of every Pokémon in every game, for the second run.
# python3 pkhex/choose.py <folder of the first run> <output file>
import json,glob,os,sys
from build import ability,tera
out={}
for f in sorted(glob.glob(sys.argv[1]+'/*.json')):
    d=json.load(open(f,encoding='utf-8'));g=os.path.basename(f)[:-5];gen=d['gen']
    if gen<3:continue
    r={}
    for i,o in d['o'].items():
        k=0 if g.startswith(('letsgo','legends')) else ability(o,gen) # Abilities do nothing in those games
        r[i]=[k,tera(o,gen,(o['abs']+[''])[k]) if g in('scarlet','violet') and not i.startswith(('1017','1024')) else '']
    out[g]=r
json.dump(out,open(sys.argv[2],'w'),separators=(',',':'))
