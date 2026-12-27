// Lists, per game, every Pokémon that can be rolled and the first stage it is exported as, by the page's own rules.
const fs=require('fs'),p=fs.readFileSync('page.html','utf8'),grab=(a,b)=>{const i=p.indexOf(a);return p.slice(i,p.indexOf(b,i))};
const DEX=JSON.parse(fs.readFileSync('dex.json')),BY=Object.fromEntries(DEX.map(e=>[e.i,e]));
const src=grab('const GAMES=','const TY=')+grab('const VGOF=','\n')+'\n'+grab('const DEO=','\n')+'\nconst RF=["Alola","Galar","Hisui","Paldea"],mon=i=>BY[i];\n'+grab('const holds=','// entries that only look')+grab('function pool(','// what this')+grab('const before=','// every entry');
const{GAMES,holds,pool,caught}=new Function('DEX','BY',src+';return{GAMES,holds,pool,caught}')(DEX,BY);
const out={};for(const g of GAMES){if(g.id==='other')continue;const s=new Map;for(const e of[...pool(g,'all'),...pool(g,'reg')]){const r=caught(e,g);s.set(e.i,[e.i,e.n,e.f||'',e.name,r.i,r.n,r.f||'',r.name])}out[g.id]=[...s.values()]}
fs.writeFileSync(process.argv[2],JSON.stringify(out));for(const k in out)process.stdout.write(k+' '+out[k].length+'>'+new Set(out[k].map(x=>x[4])).size+', ');
