// One theme per game. p = title bar, t = trim, f = page field, scene = backdrop in bg/, pat = background pattern (0-4),
// art = mascot in the title bar, fly = who crosses the sky, hero = playable characters (trainer sprites)
const THEMES=Object.fromEntries([
['red','#c3212b','#ffe9b0','#f2a79c','pallet_gb',0,'6','146','red-gen1,blue-gen1'],
['blue','#2247b8','#ffe9b0','#a9c3f5','cerulean',0,'9','144','red-gen1,blue-gen1'],
['yellow','#f2c200','#c8372d','#fbe48a','viridian',0,'25','145','red-gen1,blue-gen1'],
['gold','#c8941a','#7a2a12','#f3d88a','tintower',1,'250','250','ethan-gen2,silver-gen2'],
['silver','#7d8a9c','#ffffff','#ccd6e2','whirl',1,'249','249','ethan-gen2,silver-gen2'],
['crystal','#19738f','#eafcff','#a9e2ee','goldenrod',1,'245','251','kris-gen2,ethan-gen2'],
['ruby','#a3122d','#f2b84b','#eba3a0','volcano',2,'383','381','brendan-gen3rs,may-gen3rs'],
['sapphire','#1c3c9e','#9ad0f5','#a4c0f0','sootopolis',2,'382','380','may-gen3rs,brendan-gen3rs'],
['emerald','#08704a','#f3d35c','#a3dcb4','skypillar',2,'384','384','brendan-e,may-e'],
['firered','#c9411a','#ffd35a','#f7bd92','pallet',2,'6','146','red-gen3,leaf-gen3'],
['leafgreen','#35801f','#f7ea8a','#bfe5a0','forest',2,'3','144','leaf-gen3,red-gen3'],
['diamond','#2f6fb4','#e8f4ff','#bcdcf5','spearpillar',1,'483','481','lucas,dawn'],
['pearl','#b9527a','#fff0f5','#f3c9d8','sinnohleague',1,'484','488','dawn,lucas'],
['platinum','#54586a','#e0b64a','#cdced8','distortion',1,'487-origin','487-origin','lucas-gen4pt,dawn-gen4pt'],
['heartgold','#b3202b','#f3b72f','#f4cf69','belltower',1,'250','250','ethan,lyra'],
['soulsilver','#3a5ca6','#dfe7f2','#b9c8e2','olivine',1,'249','249','lyra,ethan'],
['black','#24242c','#3fa0d8','#b9bdc6','blackcity',3,'643','643','hilbert,hilda'],
['white','#e8e8ec','#b8283a','#f0f0f3','whiteforest',3,'644','644','hilda,hilbert'],
['black2','#1c3550','#5cc6e0','#a9c4d6','castelia',3,'646-black','646-black','nate,rosa'],
['white2','#e9d0cb','#a83c30','#f5e0db','aspertia',3,'646-white','646-white','rosa,nate'],
['x','#1c5fb0','#ff9d8f','#b3cff0','lumiose',3,'716','663','calem,serena'],
['y','#b52d40','#ffd66b','#f4b0b4','parfum',3,'717','717','serena,calem'],
['omegaruby','#b81a20','#ffb02e','#f2a08c','lavaridge',2,'383','381','brendan,may'],
['alphasapphire','#1748b8','#5fe0ee','#9fc4f7','sootopolis6',2,'382','380','may,brendan'],
['sun','#e8761a','#fff09a','#fcd489','mahalo',4,'791','785','elio,selene'],
['moon','#4d3396','#8fd7f5','#c3b8ec','moonelake',4,'792','792','selene,elio'],
['ultrasun','#c8431a','#ffd23f','#f9b98a','heahea',4,'800-dusk','793','elio-usum,selene-usum'],
['ultramoon','#6b2592','#ff9ad5','#d3aeea','megalopolis',4,'800-dawn','800-dawn','selene-usum,elio-usum'],
['letsgopikachu','#f5cb1e','#7a4316','#fbe99b','viridian7',4,'25','145','chase,elaine'],
['letsgoeevee','#8f5527','#ffe3b8','#e3c39c','celadon',4,'133','146','elaine,chase'],
['sword','#0a739f','#f5e27a','#a8dcf2','wyndon',3,'888','823','victor,gloria'],
['shield','#b41a59','#a5e0f5','#f3aeca','circhester',3,'889','823','gloria,victor'],
['brilliantdiamond','#2a62b5','#ffd1e8','#b4d4f7','spearpillar8',1,'483','481','lucas,dawn'],
['shiningpearl','#b84c80','#cfe8ff','#f7cadb','sinnohleague8',1,'484','488','dawn,lucas'],
['legendsarceus','#2d5f7c','#f0d07c','#b8d0cf','jubilife',0,'493','493','rei,akari'],
['scarlet','#b8301a','#f7c843','#f5b08f','mesagoza',4,'1007','1007','florian-s,juliana-s'],
['violet','#6a2fa6','#f8bd6a','#d2b8ee','levincia',4,'1008','1008','juliana-s,florian-s'],
['legendsza','#14784a','#c4ff7a','#a8dbbd','lumiose9',3,'718','670-eternal','paxton,harmony'],
['other','#3d3f48','#ff7fe0','#c9c9d0','glitch',0,'137','137','red,ethan,lyra,silver,kris']
].map(([id,p,t,f,scene,pat,art,fly,hero])=>[id,{id,p,t,f,scene,pat,art,fly,hero:hero.split(',')}]));
const Color=(()=>{
  const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),hex=a=>'#'+a.map(v=>Math.round(v).toString(16).padStart(2,'0')).join('');
  const mix=(a,b,t)=>{const x=rgb(a),y=rgb(b);return hex(x.map((v,i)=>v+(y[i]-v)*t))};
  const lum=h=>{const a=rgb(h).map(v=>(v/=255)<.04?v/12.92:((v+.055)/1.055)**2.4);return .2126*a[0]+.7152*a[1]+.0722*a[2]};
  const con=(a,b)=>{const x=lum(a),y=lum(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
  const ink=h=>con(h,'#ffffff')>=4.5?'#ffffff':con(h,'#17181d')>con(h,'#ffffff')?'#17181d':'#ffffff';
  const push=(c,on,to,min)=>{let r=c;for(let i=0;i<20&&con(r,on)<min;i++)r=mix(r,to,.1);return r};
  // [light, dark] for every colour the page uses
  const tokens=T=>{const{p,t,f}=T,L={},D={},n='#0d101c';
    L.hd=p;L.hd2=mix(p,'#000000',.25);L.trim=t;L.bg=f;L.bg2=mix(f,p,.07);L.pan=mix(f,'#ffffff',.93);L.soft=mix(f,'#ffffff',.55);L.ink=mix(p,'#17141c',.88);L.dim=push(mix(p,'#4a4550',.6),L.bg2,'#000000',5);
    L.frame=push(mix(p,'#000000',.32),L.pan,'#000000',5);L.line=mix(f,p,.12);L.red=push(p,L.soft,'#000000',5);L.btn='#ffffff';L.btn2=mix(f,'#ffffff',.42);L.go=p;L.field='#ffffff';
    const q=push(p,'#ffffff','#000000',5.5);D.hd=q;D.hd2=mix(q,'#000000',.3);D.trim=t;D.bg=mix(q,n,.74);D.bg2=mix(q,n,.67);D.pan=mix(q,'#141829',.62);D.soft=mix(q,'#1c2138',.42);D.ink='#f4f2f7';D.dim='#ccc9da';
    D.frame=mix(push(t,D.pan,'#ffffff',4),D.pan,.15);D.line=mix(q,'#5a607c',.5);D.red=push(mix(t,p,.2),D.soft,'#ffffff',5);D.btn=mix(q,'#2a3050',.35);D.btn2=mix(q,'#1d2340',.5);D.go=mix(q,'#ffffff',.1);D.field=mix(q,n,.8);
    for(const X of[L,D]){X.sel=con(X.hd,X.pan)>=2.4?X.hd:con(X.trim,X.pan)>=2.4?X.trim:X.frame;X.son=ink(X.sel);X.hon=ink(X.hd);X.ton=ink(X.trim);X.gon=ink(X.go);X.go1=X.gon==='#ffffff'?mix(X.go,'#ffffff',.06):mix(X.go,'#ffffff',.3)}
    return Object.keys(L).map(k=>[k,L[k],D[k]])};
  return{mix,lum,con,ink,rgb,tokens};
})();
