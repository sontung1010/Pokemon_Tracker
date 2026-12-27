# Packs the generated files small: the bytes most entries share, then what differs for each one.
import json,glob,os,sys,base64
from collections import Counter
from build import build,nature
out=sys.argv[2];os.makedirs(out,exist_ok=True);tot=0
for f in sorted(glob.glob(sys.argv[1]+'/*.json')):
    d=json.load(open(f,encoding='utf-8'));m={k:base64.b64decode(v) for k,v in d['m'].items()};n=len(next(iter(m.values())));assert all(len(v)==n for v in m.values())
    b=bytes(Counter(v[i] for v in m.values()).most_common(1)[0][0] for i in range(n));r={}
    for k,v in m.items():
        o=bytearray();i=0
        while i<n:
            if v[i]==b[i]:i+=1;continue
            j=i+1;e=j
            while j<n and j-i<255 and j-e<4:
                if v[j]!=b[j]:e=j+1
                j+=1
            o+=bytes((i&255,i>>8,e-i))+v[i:e];i=e
        r[k]=base64.b64encode(o).decode()
    # every value on the preview is a number into one list of texts
    s={};info={k:[s.setdefault(x,len(s)) for x in v] for k,v in d['i'].items()};t={k:v for k,v in d['t'].items() if k!=v}
    p=out+'/'+os.path.basename(f);json.dump({'x':d['ext'],'b':base64.b64encode(b).decode(),'t':t,'m':r,'s':list(s),'i':info,'k':d['k'],'a':[i for i,o in d['o'].items() if build(o,d['gen'])[0]=='s'],'n':{i:nature(o,d['gen'],i) for i,o in d['o'].items()} if d['gen']>2 else {}},open(p,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'));tot+=os.path.getsize(p)
print(tot)
