// Reads a save file from Generation 1 to 7 and returns what the journal can log. It can also write a new party into a copy of it. Nothing leaves the page.
// readSave(bytes, growth rates, (a, b) => are species a and b one family) -> {gen, games:[ids, likeliest first], name, hof:[{date, count, team:[member]}], lost, ms:[milestone ids], party:[member], all:[member]}
//   badges: one bit per badge or grand trial, in game order (Kanto after Johto); not: goals the save proves are NOT cleared yet; clear: main game beaten; after:'boss': the game made this save right after the win over its strongest trainer
// member = {i: entry id, n: species, lv, pid, x?: {lv, mv, it, ab, slot, na, g, iv, ev, ml, mt, eg}}   x = the full details shown on the run page
//   ml: level it was met at, mt: place (number in details.json loc of this generation), eg: 1 if hatched; none of them when it came from an older game
// The result also has me = {raw: name as the game stores it, id, g: 1 for a girl, n: Pokémon and Eggs in the party} and write(team) -> {bytes, box}: a copy of the whole file where team
//   ([{b: the PKHeX file's bytes, st: [HP, Atk, Def, SpA, SpD, Spe], lv}]) is the party and the old party sits in free box slots (box: their numbers, 0 for "the current box").
//   write() refuses (throws "damaged", "mail", "full", "sign") rather than guess: every checksum it is about to renew must be right beforehand.
// Layouts: pret disassemblies (Gen 1-4), PKHeX (Gen 3-7). Gen 5's Hall of Fame block was worked out from a real save.
const readSave=(()=>{
const T1='00707320231564225002676c66585e1d1f686f833b97825a485c7b78097f7200003a5f16104f404b71437a6a6b182f36604c007e007d526d0038563280000000533095000000543c7c9290918434620000002526191a000093948c8d747500001b1c8a8b2728858887864229172e3d3e0d0e0f00553933315700000a0b0c440037612a968f8100005900635b0065246e3569005d3f41111279010349007677000000004d4e1314211e4a898e005100000407050806000000002b2c2d454647',T3=[252,253,254,255,256,257,258,259,260,261,262,263,264,265,266,267,268,269,270,271,272,273,274,275,290,291,292,276,277,285,286,327,278,279,283,284,320,321,300,301,352,343,344,299,324,302,339,340,370,341,342,349,350,318,319,328,329,330,296,297,309,310,322,323,363,364,365,331,332,361,362,337,338,298,325,326,311,312,303,307,308,333,334,360,355,356,315,287,288,289,316,317,357,293,294,295,366,367,368,359,353,354,336,335,369,304,305,306,351,313,314,345,346,347,348,280,281,282,371,372,373,374,375,376,377,378,379,382,383,384,380,381,385,386,358];
const nat1=b=>parseInt(T1.substr(b*2,2),16)||0,nat3=b=>b<252?b:b<277?0:T3[b-277]||0;
// the game's form number -> entry id in dex.json
const TYPES='normal fighting flying poison ground rock bug ghost steel fire water grass electric psychic ice dragon dark fairy'.split(' ');
const FORM={386:['','attack','defense','speed'],413:['','sandy','trash'],412:[''],422:['','east'],423:['','east'],479:['','heat','wash','frost','fan','mow'],487:['','origin'],492:['','sky'],493:['',...TYPES.slice(1)],550:['','blue-striped'],585:['','summer','autumn','winter'],586:['','summer','autumn','winter'],
  641:['','therian'],642:['','therian'],645:['','therian'],646:['','white','black'],670:['','','','','','eternal'],710:['','small','large','super'],711:['','small','large','super'],718:['','10','10'],720:['','unbound'],741:['','pom-pom','pau','sensu'],745:['','midnight','dusk'],773:['',...TYPES.slice(1)],800:['','dusk','dawn']};
const ALOLA=new Set([19,20,26,27,28,37,38,50,51,52,53,74,75,76,88,89,103,105]);
const entry=(n,f=0)=>{const s=ALOLA.has(n)&&f===1?'alola':FORM[n]?.[f];return s?n+'-'+s:String(n)};
const u16=(b,o)=>b[o]|b[o+1]<<8,u32=(b,o)=>(b[o]|b[o+1]<<8|b[o+2]<<16|b[o+3]<<24)>>>0,be=(b,o,n)=>{let v=0;for(let i=0;i<n;i++)v=v*256+b[o+i];return v};
const fail=t=>{throw new Error(t)};
const day=(y,m,d)=>y>=2000&&y<2100&&m>0&&m<13&&d>0&&d<32?`${y}-${String(m).padStart(2,'0')}-${String(d).padStart(2,'0')}`:'';
// experience needed for a level, by PokeAPI growth rate id: slow, medium, fast, medium slow, erratic, fluctuating
const EXP=[,n=>5*n**3/4|0,n=>n**3,n=>4*n**3/5|0,n=>Math.max(0,(6*n**3/5|0)-15*n*n+100*n-140),
  n=>n<51?n**3*(100-n)/50|0:n<69?n**3*(150-n)/100|0:n<99?n**3*((1911-10*n)/3|0)/500|0:n**3*(160-n)/100|0,
  n=>n<16?n**3*(((n+1)/3|0)+24)/50|0:n<36?n**3*(n+14)/50|0:n**3*((n/2|0)+32)/50|0];
let GR={};const level=(n,exp)=>{const f=EXP[GR[n]]||EXP[2];let l=1;while(l<100&&f(l+1)<=exp)l++;return l};
// Pokémon data blocks are shuffled by a number stored next to them; ORDER[k] lists where blocks A B C D sit
const ORDER=[];for(let a=0;a<4;a++)for(let b=0;b<4;b++)for(let c=0;c<4;c++)if(a!==b&&a!==c&&b!==c)ORDER.push([a,b,c,6-a-b-c]);
const crypt=(b,from,to,seed)=>{for(let i=from;i<to;i+=2){seed=Math.imul(seed,0x41C64E6D)+0x6073>>>0;b[i]^=seed>>>16&255;b[i+1]^=seed>>>24}};
const unshuffle=(b,from,size,k)=>{const o=ORDER[k%24],c=b.slice(from,from+size*4);o.forEach((blk,at)=>b.set(c.subarray(at*size,at*size+size),from+blk*size))};
const sum16=(b,from,to)=>{let s=0;for(let i=from;i<to;i+=2)s+=u16(b,i);return s&0xffff};
const IV=v=>{const a=[0,5,10,15,20,25].map(s=>v>>>s&31);return[a[0],a[1],a[2],a[4],a[5],a[3]]},EV=(b,o)=>[b[o],b[o+1],b[o+2],b[o+4],b[o+5],b[o+3]]; // saved as HP Atk Def Spe SpA SpD
const mv=l=>l.filter(Boolean),bit=(b,o,n)=>!!(b[o+(n>>3)]>>(n&7)&1);
const met=(x,lv,loc,egg)=>{if(loc||lv){x.mt=loc;if(egg)x.eg=1;else x.ml=lv}};
const w16=(b,o,v)=>{b[o]=v&255;b[o+1]=v>>>8&255},w32=(b,o,v)=>{w16(b,o,v&0xffff);w16(b,o+2,v>>>16)},ORD=[0,1,2,5,3,4]; // stats go in as HP Atk Def Spe SpA SpD
const shuffle=(b,from,size,k)=>{const o=ORDER[k%24],c=b.slice(from,from+size*4);o.forEach((blk,at)=>b.set(c.subarray(blk*size,blk*size+size),from+at*size))};
// old party into free slots: slots() yields [box, offset], free(offset) says if one is empty
const deposit=(n,slots,free,put)=>{const box=[];let k=0;for(const[x,o]of slots){if(k===n)break;if(!free(o))continue;put(k++,o);if(!box.includes(x))box.push(x)}if(k<n)fail('full');return box};
/* ---------- Generation 1 and 2 ---------- */
// party and boxes are lists here: count, species, 0xff, then all Pokémon, all trainer names, all nicknames
function write12(c,gen,P,boxes,team,mail){
  const S=gen===1?44:48,B=gen===1?33:32,n=c[P],old=[];
  for(let k=0;k<n;k++){const m=c.slice(P+8+k*S,P+8+k*S+S);if(mail(m[1]))fail('mail');if(gen===1)m[3]=m[0x21];old.push([c[P+1+k],m,c.slice(P+8+6*S+k*11,P+19+6*S+k*11),c.slice(P+74+6*S+k*11,P+85+6*S+k*11)])}
  const box=[];
  for(const[x,o]of boxes){if(c[o]>20||c[o+1+c[o]]!==0xff)continue;
    while(old.length&&c[o]<20){const[s,m,t,nk]=old.shift(),k=c[o]++;c[o+1+k]=s;c[o+2+k]=0xff;c.set(m.subarray(0,B),o+22+k*B);c.set(t,o+22+20*B+k*11);c.set(nk,o+242+20*B+k*11);if(!box.includes(x))box.push(x)}
  }
  if(old.length)fail('full');
  c.fill(0,P,P+140+6*S);c[P]=team.length;c[P+1+team.length]=0xff;
  team.forEach(({b},k)=>{c[P+1+k]=b[1];c.set(b.subarray(3,3+S),P+8+k*S);c.set(b.subarray(3+S,14+S),P+8+6*S+k*11);c.set(b.subarray(14+S,25+S),P+74+6*S+k*11)});
  return box;
}
const TXT=c=>c>=0x80&&c<0x9a?String.fromCharCode(c-63):c>=0xa0&&c<0xba?String.fromCharCode(c-63):c>=0xf6?String(c-0xf6):({0x7f:' ',0xe8:'.',0xe3:'-',0xba:'é',0xef:'♂',0xf5:'♀'})[c]||'';
const str=(b,o,n)=>{let s='';for(let i=0;i<n&&b[o+i]!==0x50;i++)s+=TXT(b[o+i]);return s};
const dvs=v=>{const a=v>>>12,d=v>>>8&15,s=v>>>4&15,c=v&15;return[(a&1)<<3|(d&1)<<2|(s&1)<<1|c&1,a,d,c,c,s]};
function list12(b,o,cap,gen,party,crystal){
  const n=b[o],size=gen===1?party?44:33:party?48:32,out=[];if(n>cap||b[o+1+n]!==0xff)return null;
  for(let k=0;k<n;k++){
    const at=o+cap+2+k*size,m=b.subarray(at,at+size),egg=gen===2&&b[o+1+k]===0xfd,s=gen===1?nat1(m[0]):m[0];if(!s||s>(gen===1?151:251))return null;if(egg)continue;
    const dv=u16([m[gen===1?0x1c:0x16],m[gen===1?0x1b:0x15]],0),ex=be(m,gen===1?14:8,3),se=gen===1?0x11:0xb,ev=[0,1,2,4,4,3].map(i=>be(m,se+i*2,2));
    const lv=party?m[gen===1?0x21:0x1f]:gen===2?m[0x1f]:level(s,ex);if(!lv||lv>100)return null;
    const nick=str(b,o+cap+2+cap*size+cap*11+k*11,10),x={lv,mv:mv([...m.subarray(gen===1?8:2,gen===1?12:6)]),iv:dvs(dv),ev};if(gen===2&&m[1])x.it=m[1];if(crystal&&m[0x1d]|m[0x1e])met(x,m[0x1d]&63,m[0x1e]&127);
    out.push({i:String(s),n:s,lv,pid:dv+':'+nick,nick,x});
  }
  return out;
}
const hof12=(b,o,teams,each,gen)=>{const l=[];for(let t=0;t<teams;t++){const at=o+t*each,team=[];if(gen===2&&!b[at])break;
  for(let k=0;k<6;k++){const p=at+(gen===2?1:0)+k*16,raw=b[p];if(raw===0xff||!raw)break;const s=gen===1?nat1(raw):raw,lv=b[p+(gen===1?1:5)];if(!s||s>(gen===1?151:251)||!lv||lv>100)return null;
    const nick=str(b,p+(gen===1?2:6),10);team.push({i:String(s),n:s,lv,nick,pid:gen===2?be(b,p+3,2)+':'+nick:'n:'+nick})}
  if(!team.length)break;l.push({team,count:gen===2?b[at]:t+1})}return l};
function gen1(b){
  const party=list12(b,0x2f2c,6,1,true);if(!party)return null;
  let s=255;for(let i=0x2598;i<0x3523;i++)s=s-b[i]&255;if(s!==b[0x3523])return null;
  const all=[...party,...list12(b,0x30c0,20,1)||[]],cur=b[0x284c]&127;for(let k=0;k<12;k++)if(k!==cur)all.push(...list12(b,(k<6?0x4000:0x6000)+k%6*0x462,20,1)||[]);
  const yellow=b[0x271c]>0||b[0x29c3]===0x54; // Pikachu's friendship, or the starter
  const n=b[0x284e],hof=hof12(b,0x598,Math.min(n,50),96,1)||[];
  return{gen:1,games:yellow?['yellow']:['red','blue'],name:str(b,0x2598,10),hof,lost:n>50,party,all,ms:n>1?['e4']:[],not:n===1?['e4']:[],badges:b[0x2602],clear:n>0,me:{raw:b.slice(0x2598,0x25a3),id:be(b,0x2605,2),g:0,n:b[0x2f2c]},put(c,team){
    const neg=(a,z)=>{let t=255;for(let i=a;i<z;i++)t=t-c[i]&255;return t},now=c[0x284c]&127,at=k=>(k<6?0x4000:0x6000)+k%6*0x462,l=[[now+1,0x30c0]];
    if(c[0x284c]&128)for(let k=0;k<12;k++)if(k!==now)l.push([k+1,at(k)]); // the other boxes are only there once a box was changed
    const box=write12(c,1,0x2f2c,l,team,()=>false);c[0x3523]=neg(0x2598,0x3523);
    for(const x of box)if(x!==now+1){const k=x-1,z=k<6?0x4000:0x6000;c[z+0x1a4d+k%6]=neg(at(k),at(k)+0x462);c[z+0x1a4c]=neg(z,z+0x1a4c)}
    return box}};
}
function gen2(b){
  const sum=(a,z)=>{let s=0;for(let i=a;i<=z;i++)s+=b[i];return s&0xffff};
  const crystal=sum(0x2009,0x2b82)===u16(b,0x2d0d),gold=!crystal&&sum(0x2009,0x2d68)===u16(b,0x2d69);if(!crystal&&!gold)return null;
  const party=list12(b,crystal?0x2865:0x288a,6,2,true,crystal);if(!party)return null;
  const all=[...party,...list12(b,crystal?0x2d10:0x2d6c,20,2,false,crystal)||[]],cur=b[crystal?0x2700:0x2724]&15;for(let k=0;k<14;k++)if(k!==cur)all.push(...list12(b,(k<7?0x4000:0x6000)+k%7*0x450,20,2,false,crystal)||[]);
  // newest first in the file
  const hof=(hof12(b,crystal?0x32c0:0x321a,30,0x62,2)||[]).reverse();
  // Red hides when beaten and comes back with the next Hall of Fame, so "hidden after a League win" means beaten
  const F=crystal?0x2600:0x261f,B=crystal?0x23e5:0x23e4,clear=bit(b,F,68),wins=hof.at(-1)?.count||0,ms=[];
  if(b[B+1]===255)ms.push('kanto');if(clear&&bit(b,F,1890))ms.push('boss');if(wins>1)ms.push('e4');
  return{gen:2,games:crystal?['crystal']:['gold','silver'],name:str(b,0x200b,10),hof,lost:hof.length>0&&hof[0].count>1,party,all,ms,not:wins>1?[]:['e4'],badges:u16(b,B),clear,me:{raw:b.slice(0x200b,0x2016),id:be(b,0x2009,2),g:crystal?b[0x3e3d]&1:0,n:b[crystal?0x2865:0x288a]},put(c,team){
    // the numbered boxes are what the game loads; the copy of the current one is refreshed below
    const at=k=>(k<7?0x4000:0x6000)+k%7*0x450,l=Array.from({length:14},(_,k)=>(cur+k)%14).map(k=>[k+1,at(k)]);
    // the game keeps a second copy for emergencies; where it matched the first one, it goes along
    const twin=crystal?[[0x2009,0x2b83,0x1209]]:[[0x2009,0x222f,0x15c7],[0x222f,0x23d9,0x3d96],[0x23d9,0x2856,0xc6b],[0x2856,0x288a,0x7e39],[0x288a,0x2d69,0x10e8]],same=twin.every(([a,z,t])=>{for(let i=a;i<z;i++)if(c[i]!==c[t+i-a])return false;return true});
    const box=write12(c,2,crystal?0x2865:0x288a,l,team,i=>i===0x9e||i>0xb4&&i<0xbe);if(box.includes(cur+1))c.copyWithin(crystal?0x2d10:0x2d6c,at(cur),at(cur)+0x44e);let t=0;const end=crystal?0x2b83:0x2d69;for(let i=0x2009;i<end;i++)t+=c[i];w16(c,crystal?0x2d0d:0x2d69,t);
    if(same){for(const[a,z,q]of twin)c.copyWithin(q,a,z);w16(c,crystal?0x1f0d:0x7e6d,t)}
    return box}};
}
/* ---------- Generation 3 ---------- */
function mon3(r,off,party){
  const b=r.slice(off,off+(party?100:80)),pid=u32(b,0),id=u32(b,4);if(!pid&&!id)return null;
  const key=(pid^id)>>>0;for(let i=32;i<80;i++)b[i]^=key>>>(i%4*8)&255;if(sum16(b,32,80)!==u16(b,28))return false;
  unshuffle(b,32,12,pid%24);const s=nat3(u16(b,32));if(!s||s>386)return false;
  const iv=u32(b,72),o=u16(b,70);if(iv>>>30&1||b[19]&4)return null; // egg
  const exp=u32(b,36),lv=party?b[84]:level(s,exp),x={lv,mv:mv([0,2,4,6].map(k=>u16(b,44+k))),slot:iv>>>31,na:pid%25,iv:IV(iv),ev:EV(b,56),gp:pid&255};if(u16(b,34))x.it=u16(b,34);if((o>>7&15)<15)met(x,o&127,b[69],!(o&127));
  return{i:String(s),n:s,lv,pid,ver:o>>7&15,tid:id,x,st:party?[86,90,92,96,98,94].map(k=>u16(b,k)):null};
}
function gen3(b){
  const slot=at=>{const s=[];let n=-1;for(let k=0;k<14;k++){const o=at+k*0x1000,id=u16(b,o+0xff4);if(u32(b,o+0xff8)!==0x08012025||id>13)return null;s[id]=o;n=Math.max(n,u32(b,o+0xffc))}
    for(let k=0;k<14;k++)if(s[k]===undefined)return null;
    // every section carries a checksum of the part the game uses
    const len=id=>id===0?[0x890,0xf24,0xf2c]:id===4?[0xc40,0xee8,0xf08]:id===13?[0x7d0]:[0xf80];
    for(let k=0;k<14;k++)if(!len(k).some(z=>{let t=0;for(let i=0;i<z;i+=4)t=t+u32(b,s[k]+i)>>>0;return((t>>>16)+(t&0xffff)&0xffff)===u16(b,s[k]+0xff6)}))return null;
    return{s,n}};
  const c=[slot(0),slot(0xe000)].filter(Boolean).sort((a,z)=>z.n-a.n)[0];if(!c){if([0,0xe000].some(a=>u32(b,a+0xff8)===0x08012025))fail('hack');return null}
  const join=(a,z)=>{const r=new Uint8Array((z-a+1)*0xf80);for(let k=a;k<=z;k++)r.set(b.subarray(c.s[k],c.s[k]+0xf80),(k-a)*0xf80);return r},sm=join(0,0),lg=join(1,4),pc=join(5,13);
  const code=u32(sm,0xac),kind=code===0?'rs':code===1?'frlg':'e',P=kind==='frlg'?0x34:0x234,F={rs:0x1220,e:0x1270,frlg:0xee0}[kind],flag=n=>!!(lg[F+(n>>3)]>>(n&7)&1);
  const n=u32(lg,P),party=[];if(n>6)fail('hack');for(let k=0;k<n;k++){const m=mon3(lg,P+4+k*100,true);if(m===false)fail('hack');if(m)party.push(m)}
  const all=[...party];for(let k=0;k<420;k++){const m=mon3(pc,4+k*80);if(m)all.push(m)}
  const id=u32(sm,10),own=all.filter(m=>m.tid===id),vote=v=>own.filter(m=>m.ver===v).length;
  const games=kind==='e'?['emerald']:kind==='frlg'?(vote(5)>vote(4)?['leafgreen','firered']:['firered','leafgreen']):vote(1)>vote(2)?['sapphire','ruby']:['ruby','sapphire'];
  const h=new Uint8Array(0x1f00);h.set(b.subarray(0x1c000,0x1cf80));h.set(b.subarray(0x1d000,0x1df80),0xf80);const hof=[];
  if(u32(b,0x1cff8)===0x08012025)for(let t=0;t<50;t++){const team=[];for(let k=0;k<6;k++){const o=t*120+k*20,v=u16(h,o+8),s=nat3(v&511);if(s&&s<=386)team.push({i:String(s),n:s,lv:v>>>9,pid:u32(h,o+4)})}if(!team.length)break;hof.push({team,count:t+1})}
  // form of Deoxys depends on the cartridge
  const deo={e:'386-speed',frlg:games[0]==='firered'?'386-attack':'386-defense'}[kind];if(deo)for(const m of[...all,...hof.flatMap(q=>q.team)])if(m.n===386)m.i=deo;
  const ms=[],not=[];if(kind==='e'&&flag(0x4f8))ms.push('boss');if(kind==='frlg'&&flag(0x2dc))ms.push('sevii');
  // FireRed and LeafGreen have separate trainers for the stronger League and remember beating that Lance (not Blue); elsewhere a second win is a rematch
  (hof.length>1&&(kind!=='frlg'||flag(0x500+738)))?ms.push('e4'):not.push('e4');
  const bg={rs:0x807,e:0x867,frlg:0x820}[kind];let badges=0;for(let k=0;k<8;k++)if(flag(bg+k))badges|=1<<k;
  const T=c=>c>=0xbb&&c<=0xd4?String.fromCharCode(c-122):c>=0xd5&&c<=0xee?String.fromCharCode(c-116):c>=0xa1&&c<=0xaa?String(c-0xa1):({0:' ',0xad:'.',0xae:'-',0xb5:'♂',0xb6:'♀',0x1b:'é'})[c]||'';
  let name='';for(let i=0;i<7&&sm[i]!==255;i++)name+=T(sm[i]);
  return{gen:3,games,name,hof,lost:hof.length===50,party,all,ms,not,badges,clear:flag({rs:0x804,e:0x864,frlg:0x82c}[kind]),me:{raw:sm.slice(0,7),id,g:sm[8]&1,n},put(out,team){
    const L=lg.slice(),Q=pc.slice();
    const add=(k,z)=>{let t=0;for(let i=0;i<z;i+=4)t=t+u32(out,c.s[k]+i)>>>0;return(t>>>16)+(t&0xffff)&0xffff},LEN=[[0x890,0xf24,0xf2c],[0xf80],[0xf80],[0xf80],[0xc40,0xee8,0xf08],...Array(8).fill([0xf80]),[0x7d0]],used=LEN.map((l,k)=>l.find(z=>add(k,z)===u16(out,c.s[k]+0xff6)));
    for(let k=0;k<n;k++){const q=L.slice(P+4+k*100,P+84+k*100),key=(u32(q,0)^u32(q,4))>>>0;for(let i=32;i<80;i++)q[i]^=key>>>(i%4*8)&255;unshuffle(q,32,12,u32(q,0)%24);const it=u16(q,34);if(it>120&&it<133)fail('mail')}
    const now=Q[0]%14,box=deposit(n,function*(){for(let x=0;x<14;x++)for(let k=0;k<30;k++)yield[(now+x)%14+1,4+((now+x)%14*30+k)*80]}(),o=>Q.subarray(o,o+80).every(v=>!v)||!u32(Q,o)&&!u32(Q,o+4),(k,o)=>Q.set(L.subarray(P+4+k*100,P+84+k*100),o));
    L.fill(0,P+4,P+604);w32(L,P,team.length);
    team.forEach(({b,st,lv},k)=>{const q=new Uint8Array(100),pid=u32(b,0);q.set(b.subarray(0,80));w16(q,28,sum16(q,32,80));shuffle(q,32,12,pid%24);const key=(pid^u32(q,4))>>>0;for(let i=32;i<80;i++)q[i]^=key>>>(i%4*8)&255;
      q[84]=lv;q[85]=255;w16(q,86,st[0]);ORD.forEach((j,z)=>w16(q,88+z*2,st[j]));L.set(q,P+4+k*100)});
    for(let k=1;k<14;k++){out.set(k<5?L.subarray((k-1)*0xf80,k*0xf80):Q.subarray((k-5)*0xf80,(k-4)*0xf80),c.s[k]);w16(out,c.s[k]+0xff6,add(k,used[k]))}
    return box}};
}
/* ---------- Generation 4 and 5 ---------- */
function mon45(r,off,gen,party){
  const b=r.slice(off,off+(party?gen===4?236:220:136)),pid=u32(b,0);if(!pid&&!u16(b,6))return null;const chk=u16(b,6);
  crypt(b,8,136,chk);if(sum16(b,8,136)!==chk)return false;if(party)crypt(b,136,b.length,pid);unshuffle(b,8,32,(pid>>>13&31)%24);
  const s=u16(b,8);if(!s||s>(gen===4?493:649))return s?false:null;const iv=u32(b,0x38);if(iv>>>30&1)return null;
  const f=b[0x40],lv=party?b[0x8c]:level(s,u32(b,0x10)),x={lv,mv:mv([0,2,4,6].map(k=>u16(b,0x28+k))),ab:b[0x15],na:gen===5?b[0x41]:pid%25,iv:IV(iv),ev:EV(b,0x18),g:f&4?0:f&2?2:1};if(u16(b,0xa))x.it=u16(b,0xa);
  const ver=b[0x5f],egg=gen===4&&u16(b,0x44)||u16(b,0x7e);if(gen===4?ver>6&&ver<13&&ver!==9:ver>19&&ver<24)met(x,b[0x84]&127,gen===4&&u16(b,0x46)||u16(b,0x80),egg&&egg!==0xffff&&!(b[0x84]&127)|(egg>=2000&&gen===4&&egg<2003)|(gen===5&&egg===60002));
  return{i:entry(s,f>>3),n:s,lv,pid,ver:b[0x5f],tid:u32(b,0xc),x,st:party?[0x90,0x92,0x94,0x98,0x9a,0x96].map(k=>u16(b,k)):null};
}
// one Pokémon as the game stores it, from PKHeX's bytes; no team member: an empty slot
const shut45=(t,gen)=>{const q=new Uint8Array(gen===4?236:220);if(t){const{b,st,lv}=t;q.set(b.subarray(0,136));w16(q,6,sum16(q,8,136));q[0x8c]=lv;w16(q,0x8e,st[0]);ORD.forEach((j,z)=>w16(q,0x90+z*2,st[j]))}
  const pid=u32(q,0);shuffle(q,8,32,(pid>>>13&31)%24);crypt(q,8,136,u16(q,6));crypt(q,136,q.length,pid);return q};
const open45=(c,o)=>{const q=c.slice(o,o+136);if(!u32(q,0)&&!u16(q,6))return[0,0];crypt(q,8,136,u16(q,6));unshuffle(q,8,32,(u32(q,0)>>>13&31)%24);return[u16(q,8),u16(q,10)]};
function party45(c,gen,P,team,slots){
  const Z=gen===4?236:220,n=c[P-4],old=[];for(let k=0;k<n;k++){const it=open45(c,P+k*Z)[1];if(it>136&&it<149)fail('mail');old.push(c.slice(P+k*Z,P+k*Z+136))}
  const box=deposit(n,slots,o=>!open45(c,o)[0],(k,o)=>c.set(old[k],o));
  for(let k=0;k<6;k++)c.set(shut45(team[k],gen),P+k*Z);c[P-4]=team.length;return box;
}
const u16str=(b,o,n)=>{let s='';for(let i=0;i<n;i++){const c=u16(b,o+i*2);if(c===0xffff||!c)break;s+=String.fromCharCode(c)}return s};
const g4char=c=>c>=0x12b&&c<=0x144?String.fromCharCode(c-0x12b+65):c>=0x145&&c<=0x15e?String.fromCharCode(c-0x145+97):c>=0x121&&c<=0x12a?String(c-0x121):c===0x1de?' ':'';
// records kept in a ring: each has 6 Pokémon of 0x3c bytes and a date
function ring(b,at,size,max){
  const o=at+size*0x16c,next=u32(b,o),count=u32(b,o+4),l=[];if(next>=size||!count||count>9999)return{hof:[],lost:false};
  for(let k=0;k<size;k++){const q=count>size?(next+k)%size:k,p=at+q*0x16c,team=[];if(k>=count)break;
    for(let j=0;j<6;j++){const e=p+j*0x3c,s=u16(b,e),lv=b[e+2]&127;if(!s||s>max||!lv||lv>100)continue;team.push({i:entry(s,max===493?b[e+3]:b[e+3]&31),n:s,lv,pid:u32(b,e+4),mv:mv([0,2,4,6].map(z=>u16(b,e+0x32+z)))})}
    const y=u16(b,p+0x168);if(team.length)l.push({team,count:count>size?count-size+k+1:k+1,date:day(y<100?2000+y:y,b[p+0x16a],b[p+0x16b])})}
  return{hof:l,lost:count>size};
}
const newer=(b,a,z)=>{const c=(x,y)=>x===y?0:x===0xffffffff&&y!==0xfffffffe?-1:y===0xffffffff&&x!==0xfffffffe?1:x>y?1:-1;const m=c(u32(b,a),u32(b,z))||c(u32(b,a+4),u32(b,z+4));return m<0?1:0};
function gen4(b){
  for(const[id,size,tr,P,H]of[['dp',0xc100,0x64,0x98,0x20000],['pt',0xcf2c,0x68,0xa0,0x20000],['hgss',0xf628,0x64,0x98,0x23000]]){
    const ok=o=>u32(b,o+size-0xc)===size&&(m=>m===0x20060623||m===0x20070903)(u32(b,o+size-8));
    const a=ok(0),z=ok(0x40000);if(!a&&!z)continue;const base=(a&&z?newer(b,size-0x14,0x40000+size-0x14):z?1:0)*0x40000;
    const party=[],n=b[base+P-4];if(n>6)continue;for(let k=0;k<n;k++){const m=mon45(b,base+P+k*236,4,true);if(m===false)fail('hack');if(m)party.push(m)}
    // boxes have their own counter, so they can sit in the other half
    const all=[...party],st=id==='dp'?0xc100:id==='pt'?0xcf2c:0xf700,sz=id==='dp'?0x121e0:id==='pt'?0x121e4:0x12310,half=newer(b,st+sz-0x14,0x40000+st+sz-0x14)*0x40000;
    for(let x=0;x<18;x++)for(let k=0;k<30;k++){const m=mon45(b,half+st+(id==='hgss'?x*0x1000:4+x*0xff0)+k*136,4);if(m)all.push(m)}
    let h={hof:[],lost:false};const good=[0,0x40000].filter(o=>u32(b,o+H+0x2ab0+8)===0x2ac0||u32(b,o+H+0x2ab0+8)===0x2ab0).sort((p,q)=>u32(b,q+H+0x2ab4)-u32(b,p+H+0x2ab4))[0];if(good!==undefined)h=ring(b,good+H,30,493);
    const tid=u32(b,base+tr+0x10),own=all.filter(m=>m.tid===tid),vote=v=>own.filter(m=>m.ver===v).length;
    const games=id==='pt'?['platinum']:id==='dp'?vote(11)>vote(10)?['pearl','diamond']:['diamond','pearl']:vote(8)>vote(7)?['soulsilver','heartgold']:['heartgold','soulsilver'];
    const ms=[],not=[],wins=h.hof.at(-1)?.count||0,F=base+{dp:0xfdc,pt:0xfec,hgss:0x10c4}[id];
    if(id==='hgss'){if(b[base+tr+0x1f]===255)ms.push('kanto');else not.push('e4','boss');if(u16(b,base+0xde4+0x131*2))ms.push('boss')} // a story counter that the first win over Red starts
    else if(bit(b,F,0xd6))ms.push('stark');else if(id==='pt')not.push('e4');
    if(wins<2)not.push('e4');else if(id==='dp')ms.push('e4');
    // HeartGold and SoulSilver save by themselves after Red as after the League, but only the League goes into the Hall of Fame. Flag 0x966 stays on until that save is continued
    const end=h.hof.at(-1)?.team||[],after=id==='hgss'&&ms.includes('boss')&&bit(b,F,0x966)&&!(party.length===end.length&&party.every((m,k)=>m.pid===end[k].pid&&m.lv===end[k].lv));
    let name='';for(let i=0;i<8;i++){const c=u16(b,base+tr+i*2);if(c===0xffff)break;name+=g4char(c)}
    return{gen:4,games,name,...h,party,all,ms,not,...(after&&{after:'boss'}),badges:b[base+tr+0x1a]|(id==='hgss'?b[base+tr+0x1f]<<8:0),clear:wins>0,me:{raw:b.slice(base+tr,base+tr+16),id:tid,g:b[base+tr+0x18]&1,n},put(c,team){
      const foot=id==='hgss'?0x10:0x14,S0=half+st,chk=[[base,size],[S0,sz]];for(const[o,z]of chk)if(crc(c,o,o+z-foot)!==u16(c,o+z-2))fail('damaged');
      const box=party45(c,4,base+P,team,function*(){for(let x=0;x<18;x++)for(let k=0;k<30;k++)yield[x+1,S0+(id==='hgss'?x*0x1000:4+x*0xff0)+k*136]}());
      for(const[o,z]of chk)w16(c,o+z-2,crc(c,o,o+z-foot));return box}};
  }
  return null;
}
function crc(b,a,z){let c=0xffff;for(let i=a;i<z;i++){c^=b[i]<<8;for(let k=0;k<8;k++)c=c&0x8000?(c<<1^0x1021)&0xffff:c<<1&0xffff}return c}
function gen5(b){
  const v={20:['white'],21:['black'],22:['white2'],23:['black2']}[b[0x1941f]];if(!v||crc(b,0x18e00,0x19334)!==u16(b,0x19336))return null;
  const party=[],n=b[0x18e04];if(n>6)return null;for(let k=0;k<n;k++){const m=mon45(b,0x18e08+k*220,5,true);if(m===false)fail('hack');if(m)party.push(m)}
  const all=[...party];for(let x=0;x<24;x++)for(let k=0;k<30;k++){const m=mon45(b,0x400+x*0x1000+k*136,5);if(m)all.push(m)}
  const two=v[0].endsWith('2'),H=two?0x74000:0x7c800,h=u32(b,H+0x1554)<15?ring(b,H,15,649):{hof:[],lost:false};
  const clear=bit(b,two?0x1ff00+0x35e:0x20100+0x27c,2400),wins=h.hof.at(-1)?.count||0;
  return{gen:5,games:v,name:u16str(b,0x19404,7),...h,party,all,ms:wins>1?['e4']:[],not:wins>1?[]:['e4'],badges:b[(two?0x21100:0x21200)+4],clear,me:{raw:b.slice(0x19404,0x19414),id:u32(b,0x19414),g:b[0x19421]&1,n},put(c,team){
    // every block has a checksum behind it and once more in a table, which has one of its own
    const M=two?0x25f00:0x23f00,tz=two?0x94:0x8c,te=M+(two?0xa2:0x9a),bl=k=>k===26?[0x18e00,0x534]:[0x400+(k-1)*0x1000,0xff0],good=k=>{const[o,z]=bl(k),v=crc(c,o,o+z);return v===u16(c,o+z+2)&&v===u16(c,M+k*2)},renew=k=>{const[o,z]=bl(k),v=crc(c,o,o+z);w16(c,o+z+2,v);w16(c,M+k*2,v)};
    if(!good(26)||crc(c,M,M+tz)!==u16(c,te))fail('damaged');
    const box=party45(c,5,0x18e08,team,function*(){for(let x=0;x<24;x++)if(good(x+1))for(let k=0;k<30;k++)yield[x+1,0x400+x*0x1000+k*136]}());
    for(const k of[26,...box])renew(k);w16(c,te,crc(c,M,M+tz));return box}};
}
/* ---------- Generation 6 and 7 ---------- */
function crc7(b,a,z){let c=0xffff;for(let i=a;i<z;i++){c^=b[i];for(let k=0;k<8;k++)c=c&1?c>>>1^0xa001:c>>>1}return~c&0xffff}
// Sun to Ultra Moon also sign the list of checksums and refuse a save where the signature is wrong. As PKHeX does it: hash, AES, RSA
const HEX=h=>Uint8Array.from(h.match(/../g),x=>parseInt(x,16)),DER='307c300d06092a864886f70d0101010500036b003068026100b61e192091f90a8f76a6eaaa9a3ce58c863f39ae253f037816f5975854e07a9a456601e7c94c29759fe155c064eddfa111443f81ef1a428cf6cd32f9dac9d48e94cfb3f690120e8e6b9111addaf11e7c96208c37c0143ff2bf3d7e831141a9730203010001',EXP7='00775455668fff3cba3026c2d0b26b8085895958341157aeb03b6b0495ee57803e2186eb6cb2eb62a71df18a3c9c6579077670961b3a6102dabe5a194ab58c3250aed597fc78978a326db1d7b28dcccb2a3e014edbd397ad33b8f28cd525054251';
async function sign(c){
  const su=globalThis.crypto?.subtle;if(!su)fail('sign');const us=c.length===0x6cc00,T=c.length-0x200,at=(us?0x6c000:0x6ba00)+0x100,d=new Uint8Array(0x80),sha=async(n,x)=>new Uint8Array(await su.digest(n,x));
  d.set(await sha('SHA-256',c.slice(T,T+(us?0x150:0x140))));d.set((await sha('SHA-1',d.slice(0,0x78))).subarray(0,8),0x78);
  const key=await su.importKey('raw',(await sha('SHA-1',new Uint8Array([...HEX(DER),...d.subarray(0,0x20)]))).slice(0,16),'AES-CBC',false,['encrypt']),aes=async x=>new Uint8Array(await su.encrypt({name:'AES-CBC',iv:new Uint8Array(16)},key,x)).slice(0,16),xor=(x,y)=>x.map((v,i)=>v^y[i]);
  const s=Array.from({length:6},(_,k)=>d.slice(0x20+k*16,0x30+k*16));let t=new Uint8Array(16);
  for(let k=0;k<6;k++)t=s[k]=await aes(xor(s[k],t));
  t=xor(t,s[0]);const sub=t.map((v,i)=>v<<1|(t[i+1]||0)>>>7);if(t[0]&128)sub[15]^=0x87;for(let k=0;k<6;k++)s[k]=xor(s[k],sub);
  t=new Uint8Array(16);for(let k=5;k>=0;k--){const e=s[k];s[k]=xor(await aes(e),t);t=e}
  const big=x=>BigInt('0x'+[...x].map(v=>v.toString(16).padStart(2,'0')).join('')),raw=new Uint8Array(96);s.forEach((x,k)=>raw.set(x,k*16));raw[0]&=127;
  let m=big(raw),e=BigInt('0x'+EXP7),o=1n;const N=big(HEX(DER).slice(0x18,0x79));for(;e;e>>=1n){if(e&1n)o=o*m%N;m=m*m%N}
  d.set(HEX(o.toString(16).padStart(192,'0')),0x20);c.set(d,at);
}
function mon67(r,off,party,lo){ // lo: first game of the save's generation
  const b=r.slice(off,off+(party?260:232)),ec=u32(b,0);if(!ec&&!u16(b,6))return null;const chk=u16(b,6);
  crypt(b,8,232,ec);if(party)crypt(b,232,260,ec);unshuffle(b,8,56,(ec>>>13&31)%24);if(sum16(b,8,232)!==chk)return false;
  const s=u16(b,8);if(!s)return null;if(s>809)return false;const iv=u32(b,0x74);if(iv>>>30&1)return null;const ht=b[0xde],top=[0,1,2,3,4,5].map(k=>ht>>k&1); // Hyper Training counts as 31
  const f=b[0x1d],lv=party?b[0xec]:level(s,u32(b,0x10)),x={lv,mv:mv([0,2,4,6].map(k=>u16(b,0x5a+k))),ab:b[0x14],na:b[0x1c],iv:IV(iv).map((v,k)=>top[k]?31:v),ev:EV(b,0x1e),g:f&4?0:f&2?2:1};if(u16(b,0xa))x.it=u16(b,0xa);
  const ver=b[0xdf],egg=u16(b,0xd8);if(ver>=lo&&ver<lo+4)met(x,b[0xdd]&127,u16(b,0xda),egg>=60000);
  return{i:entry(s,f>>3),n:s,lv,pid:ec,x,st:party?[0xf2,0xf4,0xf6,0xfa,0xfc,0xf8].map(k=>u16(b,k)):null};
}
function gen67(b){
  const L={0x65600:[0x14000,0x14200,0x22600,31,0x19400],0x76000:[0x14000,0x14200,0x33000,31,0x19e00],0x6be00:[0x1200,0x1400,0x4e00,32,0x1c00+0x9c4],0x6cc00:[0x1400,0x1600,0x5200,32,0x1e00+0xa3c]}[b.length];if(!L)return null;
  const[me,P,B,boxes,H]=L,ver=b[me+4],g={24:'x',25:'y',26:'alphasapphire',27:'omegaruby',30:'sun',31:'moon',32:'ultrasun',33:'ultramoon'}[ver];if(!g)return null;const gen=ver<30?6:7;
  const party=[],n=b[P+0x618];if(n>6)return null;for(let k=0;k<n;k++){const m=mon67(b,P+k*260,true,gen===6?24:30);if(m===false)fail('hack');if(m)party.push(m)}
  const all=[...party];for(let k=0;k<boxes*30;k++){const m=mon67(b,B+k*232,false,gen===6?24:30);if(m)all.push(m)}
  const hof=[];let lost=false;
  if(gen===6)for(let t=0;t<16;t++){const at=H+t*0x1b4,v=u32(b,at+0x1b0),team=[];if(!(v>>>31))break;
    for(let k=0;k<6;k++){const o=at+k*0x48,s=u16(b,o),q=u32(b,o+0x14),lv=q>>>7&127;if(s&&s<=721&&lv&&lv<101)team.push({i:entry(s,q&31),n:s,lv,pid:u32(b,o+12),mv:mv([4,6,8,10].map(z=>u16(b,o+z))),it:u16(b,o+2)})}
    if(team.length)hof.push({team,count:(v&0x3fff)+1,date:day(2000+(v>>>14&255),v>>>22&15,v>>>26&31)})}
  // Gen 7 only keeps the species of the first and of the latest team, without levels
  else for(let t=0;t<2;t++){const team=[];for(let k=0;k<6;k++){const s=u16(b,H+t*12+k*2);if(s&&s<=809)team.push({i:String(s),n:s,lv:0,pid:-1})}if(team.length)hof.push({team,count:t+1})}
  const ms=[],not=[];let badges=b[0x420c],clear;
  if(gen===6){const F=n=>bit(b,0x14a00+0x2f0,n),ao=ver>25,wins=hof.at(-1)?.count||0;clear=F(ao?2720:2640);
    if(ao){if(F(2729))ms.push('delta');else not.push('e4');if(F(2684)||F(2686))ms.push('boss')}
    if(wins<2)not.push('e4');else if(!ao)ms.push('e4')}
  else{const us=ver>31,F=n=>bit(b,(us?0x1e00:0x1c00)+0x7d0,n);clear=F(us?4060:3100);badges=u32(b,(us?0x4400:0x4000)+8)>>>5&15; // stamps for the four grand trials
    (us?[3392,3393,3394,3395,3437,3441,3445,3453,3454,3455,3513,3514,3515,3516,3680,3683]:[2432,2433,2434,2435,2436,2477,2481,2485,2493,2494,2495,2553,2554,2555,2556,2557]).some(F)?ms.push('e4'):F(185)||not.push('e4')}
  const nm=me+(gen===6?0x48:0x38);
  return{gen,games:[g],name:u16str(b,nm,12),hof,lost,party,all,ms,not,badges,clear,me:{raw:b.slice(nm,nm+26),id:u32(b,me),g:b[me+5]&1,n},async put(c,team){
    const T=c.length-0x200,blocks=[];if(u32(c,T+0x10)!==0x42454546)fail('damaged');for(let o=0,e=T+0x14;e<c.length&&o<T;e+=8){const z=u32(c,e);if(!z)break;blocks.push([o,z,e+6]);o+=z+0x1ff&~0x1ff}
    const sum=gen===6?crc:crc7,mine=[P,B].map(p=>blocks.find(([o,z])=>p>=o&&p<o+z));if(mine.some(q=>!q||sum(c,q[0],q[0]+q[1])!==u16(c,q[2])))fail('damaged');
    const species=o=>{const q=c.slice(o,o+232);if(!u32(q,0)&&!u16(q,6))return 0;crypt(q,8,232,u32(q,0));unshuffle(q,8,56,(u32(q,0)>>>13&31)%24);return u16(q,8)};
    const old=[];for(let k=0;k<n;k++)old.push(c.slice(P+k*260,P+k*260+232));
    const box=deposit(n,function*(){for(let k=0;k<boxes*30;k++)yield[(k/30|0)+1,B+k*232]}(),o=>!species(o),(k,o)=>c.set(old[k],o));
    for(let k=0;k<6;k++){const q=new Uint8Array(260),t=team[k];if(t){q.set(t.b.subarray(0,232));w16(q,6,sum16(q,8,232));q[0xec]=t.lv;w16(q,0xf0,t.st[0]);ORD.forEach((j,z)=>w16(q,0xf2+z*2,t.st[j]))}
      const ec=u32(q,0);shuffle(q,8,56,(ec>>>13&31)%24);crypt(q,8,232,ec);crypt(q,232,260,ec);c.set(q,P+k*260)}
    c[P+0x618]=team.length;for(const q of mine)w16(c,q[2],sum(c,q[0],q[0]+q[1]));if(gen===7)await sign(c);return box}};
}
/* ---------- entry ---------- */
return(bytes,growth,kin=()=>true)=>{
  GR=growth||{};let b=bytes,n=b.length;
  // emulators add a few bytes of clock or footer; DeSmuME's .dsv ends with 122 of them
  const raw=[0x8000,0x10000,0x20000,0x65600,0x6be00,0x6cc00,0x76000,0x80000].filter(z=>n>=z&&n-z<=512).pop();
  if(!raw){if(n>0xe0000)fail('switch');fail('size')}
  b=b.slice(0,raw);let r=null;
  if(raw===0x8000)r=gen2(b)||gen1(b);else if(raw===0x10000||raw===0x20000)r=raw===0x20000?gen3(b):null;else if(raw===0x80000)r=gen4(b)||gen5(b);else r=gen67(b);
  if(!r)fail('unknown');
  // full details: match each Hall of Fame member to the Pokémon that is still in the party or a box
  // the number they are matched by isn't unique: edited or cloned Pokémon of quite different species can share it
  const by=new Map;for(const m of r.all)by.set(m.pid,[...by.get(m.pid)||[],m]);const same=m=>{const l=by.get(m.pid)||[];return l.find(a=>a.n===m.n)||l.find(a=>kin(a.n,m.n))};
  for(const h of r.hof)for(const m of h.team){
    const c=[same(m),r.gen===1?r.all.find(a=>'n:'+a.nick===m.pid&&a.n===m.n):null,r.gen===7?r.all.find(a=>a.n===m.n):null].find(Boolean);
    if(c){m.x=c.x;m.now=c.i;if(c.i.includes('-')&&c.n===m.n)m.i=c.i;if(m.pid===-1)m.pid=c.pid}
    else if(m.mv?.length)m.x={mv:m.mv,...(m.it&&{it:m.it})};
  }
  const put=r.put;delete r.put;r.write=async team=>{const c=b.slice(),box=await put(c,team),out=bytes.slice();out.set(c);return{bytes:out,box}};
  return r;
};
})();
