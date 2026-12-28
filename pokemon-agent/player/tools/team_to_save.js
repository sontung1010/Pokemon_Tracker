// Puts the party of one save, back in first forms at their lowest level, into a fresh save.
// usage: node team_to_save.js FROM.sav FRESH.sav OUT.sav [game]
const fs=require('fs'),path=require('path'),T=path.join(__dirname,'../../../team-tracker/'),[,,from,fresh,out,game='leafgreen']=process.argv;
if(fs.existsSync(out)){console.error(out+' already exists');process.exit(1)}
const rd=f=>new Uint8Array(fs.readFileSync(f)),readSave=new Function(fs.readFileSync(T+'save.js','utf8')+';return readSave')(),X=JSON.parse(fs.readFileSync(T+'details.json'));
const p=fs.readFileSync(T+'page.html','utf8'),a=p.indexOf('const PK={},raw'),z=p.indexOf('async function openPk');
const F=new Function('BY',p.slice(a,z)+';return{pkFile,pkInfo,newIVs,setNature,setOwner}')({}),d=JSON.parse(fs.readFileSync(T+'pk/'+game+'.json'));
(async()=>{const src=readSave(rd(from),X.gr),r=readSave(rd(fresh),X.gr),l=[];
for(const m of src.party){const i=m.i,b=F.pkFile(d,i);if(!b){console.log('no file for',i);continue}const k=d.t[i]||i,q={b,v:F.pkInfo(d,i),x:d.x,spa:d.a.includes(i),need:d.k[k]};F.setNature(q,d.n[i]);F.newIVs(q);F.setOwner(q,r);l.push(q);
console.log(`final #${i} -> #${q.v.species} L${q.v.level??q.v.lv} ${q.v.nature} ability ${q.v.ability} IV ${q.v.iv} moves ${q.v.moves}`)}
const w=await r.write(l.map(q=>({b:q.b,st:q.v.stat.split('/').map(Number),lv:1})));fs.writeFileSync(out,w.bytes);
const n=readSave(w.bytes,X.gr);console.log('party now',n.party.map(m=>'#'+m.n+' L'+m.lv).join(', '),'| in the PC',n.all.length-n.party.length)})();
