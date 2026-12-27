// Makes the files behind "File for PKHeX": every Pokémon that can be rolled, as its first stage, at Lv. 1, male where it can be.
// Legal files are preferred, but these rules win: a legal one that breaks them is changed and marked as not legal.
// Met at Lv. 1 at the first place on the story's route that has it (route.py), or in the first town when the game never has it; never from an Egg.
// From team-tracker: node pkhex/entries.js /tmp/e.json && dotnet run --project pkhex -c Release -- /tmp/e.json /tmp/o1 all /tmp/where.json && python3 pkhex/choose.py /tmp/o1 /tmp/picks.json
// then the same dotnet command again with /tmp/out for /tmp/o1 and /tmp/picks.json at the end, and python3 pkhex/pack.py /tmp/out pk
// where.json comes from route.py, which needs PokeAPI's encounter tables and the output of places.cs.txt (a small program of its own: rename it to Program.cs in an empty project).
using System.Text.Json;using PKHeX.Core;
var V=new Dictionary<string,GameVersion>{["red"]=GameVersion.RD,["blue"]=GameVersion.GN,["yellow"]=GameVersion.YW,["gold"]=GameVersion.GD,["silver"]=GameVersion.SI,["crystal"]=GameVersion.C,["ruby"]=GameVersion.R,["sapphire"]=GameVersion.S,["emerald"]=GameVersion.E,["firered"]=GameVersion.FR,["leafgreen"]=GameVersion.LG,["diamond"]=GameVersion.D,["pearl"]=GameVersion.P,["platinum"]=GameVersion.Pt,["heartgold"]=GameVersion.HG,["soulsilver"]=GameVersion.SS,["black"]=GameVersion.B,["white"]=GameVersion.W,["black2"]=GameVersion.B2,["white2"]=GameVersion.W2,["x"]=GameVersion.X,["y"]=GameVersion.Y,["omegaruby"]=GameVersion.OR,["alphasapphire"]=GameVersion.AS,["sun"]=GameVersion.SN,["moon"]=GameVersion.MN,["ultrasun"]=GameVersion.US,["ultramoon"]=GameVersion.UM,["letsgopikachu"]=GameVersion.GP,["letsgoeevee"]=GameVersion.GE,["sword"]=GameVersion.SW,["shield"]=GameVersion.SH,["brilliantdiamond"]=GameVersion.BD,["shiningpearl"]=GameVersion.SP,["legendsarceus"]=GameVersion.PLA,["scarlet"]=GameVersion.SL,["violet"]=GameVersion.VL,["legendsza"]=GameVersion.ZA};
var input=JsonSerializer.Deserialize<Dictionary<string,JsonElement[][]>>(File.ReadAllText(args[0]));var outDir=args[1];var only=args.Length>2&&args[2]!="all"?args[2].Split(','):null;
var where=JsonDocument.Parse(File.ReadAllText(args[3])).RootElement;var picks=args.Length>4?JsonDocument.Parse(File.ReadAllText(args[4])).RootElement:default;Directory.CreateDirectory(outDir);var str=GameInfo.GetStrings("en");
string N(string s)=>new string((s??"").ToLowerInvariant().Where(char.IsLetterOrDigit).ToArray());
// what the first stage needs so it can become the one that was rolled: a gender, or a number that decides the branch
// (Combee and Salandit only evolve when female). Everything else is male where it can be.
byte? NeedGender(int target)=>target switch{475 or 414=>0,478 or 413 or 416 or 758 or 415 or 757=>1,_=>null};
string Branch(string id,int root)=>root==265?(id is "266" or "267"?"silcoon":id is "268" or "269"?"cascoon":""):root==848?(id.Contains("low-key")?"lowkey":id.StartsWith("849")?"amped":""):root==744?(id=="745-dusk"?"dusk":""):root==206?(id=="982-three"?"rare":id=="982"?"common":""):root==924?(id=="925-three"?"rare":id=="925"?"common":""):"";
bool Fits(PKM p,string b)=>b switch{"silcoon"=>WurmpleUtil.GetWurmpleEvoVal(p.EncryptionConstant)==WurmpleEvolution.Silcoon,"cascoon"=>WurmpleUtil.GetWurmpleEvoVal(p.EncryptionConstant)==WurmpleEvolution.Cascoon,"amped"=>ToxtricityUtil.GetAmpLowKeyResult(p.Nature)==0,"lowkey"=>ToxtricityUtil.GetAmpLowKeyResult(p.Nature)==1,"rare"=>p.EncryptionConstant%100==0,"common"=>p.EncryptionConstant%100!=0,_=>true};
// The page rolls the IVs itself (see rollIVs in page.html). Here only: what a Pokémon needs for that.
int[] Ivs(Random z,bool spa,int perfect,int max,int minAtk){ // HP Atk Def SpA SpD Spe; Speed and the attack at the maximum, together 151 of 186
 while(true){var v=Enumerable.Range(0,6).Select(_=>z.Next(max+1)).ToArray();v[5]=v[spa?3:1]=max;
  if(max==15){v[4]=v[3];v[0]=(v[1]&1)<<3|(v[2]&1)<<2|(v[5]&1)<<1|v[3]&1;if(v[1]<minAtk)continue;}
  else foreach(var k in new[]{0,1,2,3,4}.Where(k=>v[k]!=31).OrderBy(_=>z.Next()).Take(perfect-v.Count(x=>x==31)))v[k]=31;
  if(max==15?v.Sum(x=>2*x+1)>=151:v.Sum()>=151)return v;}
}
void SetIvs(PKM p,int[] v){if(p.Format<3){p.IV_ATK=v[1];p.IV_DEF=v[2];p.IV_SPE=v[5];p.IV_SPA=v[3];}else{p.IV_HP=v[0];p.IV_ATK=v[1];p.IV_DEF=v[2];p.IV_SPA=v[3];p.IV_SPD=v[4];p.IV_SPE=v[5];}}
Parallel.ForEach(input.Where(g=>only==null||only.Contains(g.Key)),g=>{
 var ver=V[g.Key];int gen=ver.Generation;var tr=new SimpleTrainerInfo(ver){OT="Trainer",TID16=12345,SID16=gen<3?(ushort)0:(ushort)54321};var ctx=ver.Context;var table=GameData.GetPersonal(ver);var own=EntityBlank.GetBlank(tr).GetType();var save=BlankSaveFile.Get(ver);
 var items=str.GetItemStrings(ctx,ver).ToArray();int Item(string n)=>Array.FindIndex(items,x=>N(x)==N(n));
 var target=new SortedDictionary<string,string>();var res=new SortedDictionary<string,string>();var info=new SortedDictionary<string,string[]>();var need=new SortedDictionary<string,int>();var rate=new SortedDictionary<string,object>();var log=new List<string>();string ext="";int legal=0;
 int Form(string id,ushort sp,string f){
  if(f==""||f.StartsWith("Mega")||f is "Primal" or "Crowned" or "Gigantamax")return id.Contains("rapid")?1:0;
  if(id=="25-partner")return 8;if(id=="133-partner")return 1;if(f=="Ultra")return 1;
  var forms=FormConverter.GetFormList(sp,str.types,str.forms,GameInfo.GenderSymbolASCII,ctx);var want=N(f);
  int k=Array.FindIndex(forms,x=>N(x)==want);if(k<0)k=Array.FindIndex(forms,x=>N(x).StartsWith(want));if(k<0&&f is "Alola" or "Galar" or "Hisui" or "Paldea")k=Array.FindIndex(forms,x=>N(x).Contains(want[..3]));
  return k>=0?k:id switch{"413-sandy"=>1,"413-trash"=>2,"550-blue-striped"=>1,"550-white-striped"=>2,"172-spiky-eared"=>1,"710-super" or "711-super"=>3,"718-10"=>1,"741-pom-pom"=>1,"849-low-key"=>1,"892-rapid-strike"=>1,"898-ice"=>1,"898-shadow"=>2,"925-three"=>0,"982-three"=>1,"999-roaming"=>1,"128-paldea-combat"=>1,"128-paldea-blaze"=>2,"128-paldea-aqua"=>3,_=>-1};
 }
 int Held(string id,ushort sp,string f,string name,int form){ // what makes the rolled form: a Mega Stone, an orb, a plate
  if(ctx==EntityContext.Gen7b||gen<4)return 0;
  if(f.StartsWith("Mega")){if(sp==384)return 0;var end=f.Length>4?f[4..].Trim().ToLowerInvariant():"";var pre=N(name);for(int k=pre.Length;k>=3;k--){int i=Array.FindIndex(items,x=>{var q=N(x);return q.StartsWith(pre[..k])&&(end==""?q.EndsWith("ite")||q=="diancite":q.EndsWith("ite"+end));});if(i>0)return i;}log.Add(id+": no stone");return 0;}
  if(f=="Primal")return Item(sp==382?"Blue Orb":"Red Orb");if(f=="Crowned")return Item(sp==888?"Rusted Sword":"Rusted Shield");if(f=="Ultra")return Item("Ultranecrozium Z");
  if(f==""||g.Key=="legendsarceus")return 0;
  if(sp==487)return Item(gen>8?"Griseous Core":"Griseous Orb");if(gen>8&&sp is 483 or 484&&gen>8)return Item(sp==483?"Adamant Crystal":"Lustrous Globe");
  if(sp==493)return FormItem.GetItemArceus((byte)form,(byte)gen);if(sp is 773 or 1017)return FormItem.GetItem(sp,(byte)form);return 0;
 }
 void Finish(PKM q){q.HealPP();q.ResetPartyStats();if(q is PB7 b7)b7.ResetCalculatedValues();else if(q is PA8 a){a.ResetHeight();a.ResetWeight();}q.RefreshChecksum();}
 ushort[] First(ushort sp,byte f){var m=new ushort[4];if(table[sp,f] is PersonalInfo1 p1){m[0]=p1.Move1;m[1]=p1.Move2;m[2]=p1.Move3;m[3]=p1.Move4;}else GameData.GetLearnSource(ver).GetLearnset(sp,f).SetEncounterMoves(1,m);return m;} // Generation 1 keeps the starting moves apart
 var w=where.GetProperty(g.Key);var at=w.GetProperty("at");string Reg(string f)=>new[]{"Alola","Galar","Hisui","Paldea"}.FirstOrDefault(x=>f.Contains(x))?.ToLowerInvariant()??"";
 (int,string,string) Place(int s,string f,string rootId){
  JsonElement? At(int q,string r)=>at.TryGetProperty(q+(r==""?"":"-"+r),out var v)?v:null;var a=At(s,Reg(f));
  if(a==null)a=g.Value.Where(e=>e[4].GetString()==rootId).Select(e=>At(e[1].GetInt32(),Reg(e[2].GetString()))).Where(v=>v!=null).OrderBy(v=>v.Value[0].GetDouble()).FirstOrDefault();
  if(a==null){var h=w.GetProperty("home");return(h[0].GetInt32(),h[1].GetString(),"");}return(a.Value[1].GetInt32(),a.Value[2].GetString(),a.Value[3].GetString());}
 bool Usable(ushort sp,byte f)=>table.IsPresentInGame(sp,f);
 var order=new List<(string id,ushort sp,string f,ushort root,byte rform,string key)>();var slot=new Dictionary<string,int>();
 foreach(var e in g.Value){
  string id=e[0].GetString(),tf=e[2].GetString(),rid=e[4].GetString(),rf=e[6].GetString();int tsp=e[1].GetInt32();ushort sp=(ushort)e[5].GetInt32();
  // a form of the same species is no evolution: keep the rolled one, unless it only exists in battle
  if(tsp==sp&&rf==""&&!(tf==""||tf.StartsWith("Mega")||tf is "Primal" or "Crowned" or "Ultra" or "Gigantamax")){rid=id;rf=tf;}
  int fk=Form(rid,sp,rf);if(fk<0){log.Add($"{id}: form? {rid}");continue;}byte form=(byte)fk;var branch=Branch(id,sp);if(branch=="dusk")form=1;
  if(sp==386&&gen==3)form=ver switch{GameVersion.FR=>1,GameVersion.LG=>2,GameVersion.E=>3,_=>0};
  if(form==0&&rf==""&&!Usable(sp,0)){for(byte k=1;k<8;k++)if(Usable(sp,k)){form=k;break;}}
  if(!Usable(sp,form)){log.Add($"{id}: not in game ({rid}, form {form})");continue;}
  int item=Held(id,(ushort)tsp,tf,e[3].GetString(),Form(id,(ushort)tsp,tf));if(item<0){log.Add(id+": no item");item=0;}
  bool gmax=tf=="Gigantamax"&&tsp==sp;var ng=NeedGender(tsp);if(ng!=null&&!table[sp,form].IsDualGender)ng=null;
  var key=rid+(form.ToString()!=fk.ToString()?"f"+form:"")+(ng==null?"":ng==0?"m":"w")+branch+(item>0?"i"+item:"")+(gmax?"g":"");int pick=-1;string teraT="";if(picks.ValueKind==JsonValueKind.Object&&picks.TryGetProperty(g.Key,out var pg)&&pg.TryGetProperty(id,out var pv)){pick=pv[0].GetInt32();teraT=pv[1].GetString();if(pick>0)key+="a"+pick;if(teraT!="")key+="t"+teraT;}target[id]=key;order.Add((id,(ushort)tsp,tf,sp,form,key));if(res.ContainsKey(key))continue;
  string why="",how="";
  PKM Try(IEncounterable enc,byte? want){for(int n=0;n<(branch==""&&want==null&&sp!=201?1:400);n++){
   PKM q;try{var c=EncounterCriteria.Unrestricted with{LevelMin=enc.LevelMin,LevelMax=enc.LevelMin};if(want!=null)c=c with{Gender=(Gender)want.Value};q=((IEncounterConvertible)enc).ConvertToPKM(tr,c);}catch(Exception x){why=x.GetType().Name;return null;}
   if(q.GetType()!=own)q=EntityConverter.ConvertToType(q,own,out _);if(q==null||q is GBPKML{Japanese:true}||q.Format>2&&q.Language!=2){why="other language";return null;}
   if(q.IsEgg)q.ForceHatchPKM(tr);if(q.Species!=sp){why="other species";return null;}if(q.Form!=form){if(sp==201){why="other form";continue;}q.Form=form;q.RefreshAbility(q.AbilityNumber>>1);}
   if(branch is "rare"){q.EncryptionConstant-=q.EncryptionConstant%100;}
   if(want!=null&&q.Gender!=want||!Fits(q,branch))continue;
   if(item>0)q.HeldItem=item;if(gmax&&q is IGigantamax gm)gm.CanGigantamax=true;if(q is PA9 p9)p9.SetPlusFlags(p9.PersonalInfo,PlusRecordApplicatorOption.LegalCurrent);
   Finish(q);if(save.EvaluateCompatibility(q).Count>0){why="the game cannot hold it: "+string.Join("; ",save.EvaluateCompatibility(q));if(item>0){item=0;n--;}continue;}var la=new LegalityAnalysis(q);if(la.Valid)return q;why=enc.GetType().Name+": "+string.Join(" / ",la.Report().Replace("\r","").Split('\n').Take(3));
  }return null;}
  PKM best=null;
  var same=V.Values.Where(v=>v.Context==ctx&&v!=ver&&GameData.GetPersonal(v).IsPresentInGame(sp,form)).ToArray();
  var all=new List<(IEncounterable e,int rank)>();
  foreach(var(vs,other)in new[]{(new[]{ver},0),(same,1)}){if(vs.Length==0)continue;var pk=EntityBlank.GetBlank(tr);pk.Species=sp;pk.Form=form;pk.CurrentLevel=100;
   foreach(byte gender in pk.PersonalInfo.IsDualGender?new byte[]{0,1}:new[]{pk.PersonalInfo.FixedGender()}){pk.Gender=gender;try{foreach(var x in EncounterMovesetGenerator.GenerateEncounters(pk,tr,Array.Empty<ushort>(),vs))if(!x.IsShiny&&x.Species==sp)all.Add((x,x is MysteryGift||x.GetType().Name.Contains("Event")?4+other:x.GetType().Name.Contains("Trade")?2+other:other));}catch(Exception x){log.Add(id+": "+x.Message);}}}
  // the game's own ones first, then those of its sister games, trades with characters, and events last; within each the lowest level
  foreach(var grp in all.GroupBy(x=>x.rank).OrderBy(x=>x.Key)){foreach(var x in grp.OrderBy(x=>x.e.LevelMin).ThenBy(x=>x.e.Form==form?0:1).ThenBy(x=>x.e is IEncounterEgg?0:1).Take(80)){best=Try(x.e,ng??(table[sp,form].IsDualGender?(byte)0:null));if(best==null&&ng==null)best=Try(x.e,null);if(best!=null){how=x.e.LongName;break;}}if(best!=null)break;}
  bool found=best!=null,good=found;byte? g0=ng??(table[sp,form].IsDualGender?(byte)0:null);
  // the rules come before being legal
  if(found){bool low=best.CurrentLevel>1,swap=g0!=null&&best.Gender!=g0;
   if(low||swap){
    if(swap){if(gen is 3 or 4 or 5)best.SetPIDGender(g0.Value);best.Gender=g0.Value;}
    if(low){best.CurrentLevel=1;if(best.MetLevel>1)best.MetLevel=1;if(best is IObedienceLevel ob&&ob.ObedienceLevel>1)ob.ObedienceLevel=1;}
   }
   // no nickname, and exactly the moves the game teaches by Lv. 1 (the last four, as the game does it)
   bool egg=best.WasEgg||best.EggLocation!=0;var before=new[]{best.Move1,best.Move2,best.Move3,best.Move4};var m1=First(sp,form);bool other=m1[0]!=0&&!m1.AsSpan().SequenceEqual(before);
   if(m1[0]==0)log.Add($"{id}: no Lv. 1 moves");if(other){best.SetMoves(m1);if(gen>5&&!egg){best.RelearnMove1=best.RelearnMove2=best.RelearnMove3=best.RelearnMove4=0;}if(best is PA9 a1)a1.SetPlusFlags(a1.PersonalInfo,PlusRecordApplicatorOption.LegalCurrent);}
   var nm=SpeciesName.GetSpeciesNameGeneration(sp,2,best.Format);bool nick=best.IsNicknamed||best.Nickname!=nm;if(nick){log.Add($"{id}: was {best.Nickname}");best.ClearNickname();}
   if(low||swap||other||nick){
    Finish(best);good=new LegalityAnalysis(best).Valid;if(best.CurrentLevel!=1||g0!=null&&best.Gender!=g0||save.EvaluateCompatibility(best).Count>0)log.Add($"{id}: BAD Lv{best.CurrentLevel} {best.Gender}");}}
  if(!found){ // PKHeX knows no way to get it there: a plain one that the game itself can still use
   var q=EntityBlank.GetBlank(tr);q.Species=sp;q.Form=form;q.Language=2;q.OriginalTrainerName=tr.OT;q.TID16=tr.TID16;q.SID16=tr.SID16;q.Version=ver;q.Ball=4;byte lv=1;q.CurrentLevel=lv;if(gen>2){q.MetLevel=lv;q.PID=0x12345678;q.EncryptionConstant=0x12345678;}q.Gender=ng??(q.PersonalInfo.IsDualGender?(byte)0:q.PersonalInfo.FixedGender());q.RefreshAbility(0);q.ClearNickname();if(q is PK9 q9)q9.TeraTypeOriginal=(MoveType)q9.PersonalInfo.Type1;
   if(item>0)q.HeldItem=item;if(gmax&&q is IGigantamax gm)gm.CanGigantamax=true;var mv=First(sp,form);if(mv[0]==0)mv[0]=33;q.SetMoves(mv);
   Finish(q);best=q;log.Add($"{id}: plain [{all.Count}] {why}");if(save.EvaluateCompatibility(q).Count>0)log.Add(id+": BAD "+string.Join(";",save.EvaluateCompatibility(q)));}
  // caught, not hatched: at Lv. 1, in the first place of the story where it (or, if it never appears itself, its line) can be had; else in the hero's first town
  var (pid,pname,pkind)=Place(sp,rf,rid);bool stores=gen>2||ver==GameVersion.C;if(pkind!="")how=pkind;else how="Not in this game";
  if(gen>2){best.Version=ver;best.EggLocation=LocationEdits.GetNoneLocation(best);best.EggMetDate=null;best.OriginalTrainerFriendship=best.PersonalInfo.BaseFriendship;if(best is ITechRecord)((ITechRecord)best).ClearRecordFlags();}
  if(pick>=0&&best.PersonalInfo.AbilityCount>pick&&(gen==5&&best is PK5{HiddenAbility:var hid}&&hid!=(pick==2)||best.AbilityNumber!=1<<pick)){ // the Ability the build is made for
   if(best is PK5 h5&&pick<2)h5.HiddenAbility=false;for(int n=0;n<4000;n++){best.SetAbilityIndex(pick);if((gen>5||!best.IsShiny)&&Fits(best,branch))break;}
   if(best.AbilityNumber!=1<<pick||best.IsShiny||g0!=null&&best.Gender!=g0||!Fits(best,branch))log.Add($"{id}: BAD ability {best.AbilityNumber} want {1<<pick}");}
  if(teraT!=""&&best is PK9 t9)t9.TeraTypeOriginal=Enum.Parse<MoveType>(teraT,true);
  if(gen>5){best.RelearnMove1=best.RelearnMove2=best.RelearnMove3=best.RelearnMove4=0;}
  if(stores){best.MetLocation=(ushort)pid;best.MetLevel=1;if(best is PK2 k2)k2.MetTimeOfDay=2;if(gen>3&&best.MetDate==null)best.MetDate=new DateOnly(2026,12,27);if(best is IObedienceLevel ob2)ob2.ObedienceLevel=1;} // without it PKHeX takes a Gen 9 file for a Gen 8 one
  if(best.Format>2&&best.IsShiny){for(int n=0;n<400;n++){best.SetUnshiny();if(Fits(best,branch))break;}if(best.IsShiny||!Fits(best,branch))log.Add($"{id}: BAD shiny");} // made at random, so one in thousands is
  Finish(best);good=new LegalityAnalysis(best).Valid;if(save.EvaluateCompatibility(best).Count>0||stores&&(best.MetLocation!=pid||best.MetLevel!=1)||best.WasEgg&&gen>2)log.Add($"{id}: BAD met {best.MetLocation}/{pid} {best.MetLevel} egg {best.WasEgg}");
  // how free the IVs are: the fewest perfect ones that keep a legal file legal; for DVs the lowest Attack that keeps it male
  if(gen<3){int lo=0;var gr=PersonalTable.C[sp].Gender;if(gr is not(0 or 254 or 255))while(lo<15&&lo*16+15<=gr)lo++;if(lo>0)need[key]=lo;
   if(good){var z=new Random(sp);for(int k=0;k<8&&good;k++){var c=best.Clone();SetIvs(c,Ivs(z,k%2==1,2,15,lo));Finish(c);if(gen==2&&g0!=null&&c.Gender!=0)log.Add($"{id}: BAD gender");good=new LegalityAnalysis(c).Valid;}}
  }else if(good){int k=2;for(;k<6;k++){var z=new Random(sp);bool all8=true;for(int n=0;n<10&&all8;n++){var c=best.Clone();SetIvs(c,Ivs(z,n%2==1,k,31,0));Finish(c);all8=new LegalityAnalysis(c).Valid;}if(all8)break;}
   if(k==6)good=false;else if(k>2)need[key]=k;}
  if(good)legal++;slot[key]=best.Format>2?Math.Max(0,best.AbilityNumber>>1):-1;
  ext=best.Extension;var buf=new byte[1024];int len=best.WriteDecryptedDataStored(buf);res[key]=Convert.ToBase64String(buf,0,len);info[key]=Info(best,good,how,pname,stores);
 }
 string[] Info(PKM p,bool good,string how,string place,bool stores){
  string L(params int[] v)=>string.Join('/',v);var forms=FormConverter.GetFormList(p.Species,str.types,str.forms,GameInfo.GenderSymbolASCII,ctx);string Loc(bool egg,ushort l)=>l==0?"":GameInfo.GetLocationName(egg,l,p.Format,p.Generation,p.Version);
  string Mv(params ushort[] m)=>string.Join('/',m.Where(x=>x!=0).Select(x=>str.movelist[x]+":"+p.GetMovePP(x,0)));var pi=p.PersonalInfo;
  var ev=p is IAwakened a?L(a.AV_HP,a.AV_ATK,a.AV_DEF,a.AV_SPA,a.AV_SPD,a.AV_SPE):p is IGanbaru b?L(b.GV_HP,b.GV_ATK,b.GV_DEF,b.GV_SPA,b.GV_SPD,b.GV_SPE):L(p.EV_HP,p.EV_ATK,p.EV_DEF,p.EV_SPA,p.EV_SPD,p.EV_SPE);
  string Date(DateOnly? d)=>d?.ToString("yyyy-MM-dd")??"";int ch=p.Characteristic;
  var rib=RibbonInfo.GetRibbonInfo(p).Where(r=>r.HasRibbon).Select(r=>str.Ribbons.GetName(r.Name)).ToArray();
  return new[]{str.specieslist[p.Species],p.Form<forms.Length?forms[p.Form]:"",p.Nickname,p.EXP.ToString(),p.CurrentLevel.ToString(),gen>2?str.natures[(int)p.Nature]:"",p.HeldItem>0&&gen>1?items[p.HeldItem]:"",gen>2&&p.Ability>0?str.abilitylist[p.Ability]:"",gen>1?p.Gender==0?"Male":p.Gender==1?"Female":"None":"",gen>1?p.OriginalTrainerFriendship.ToString():"",
   gen>2?p.PID.ToString("X8"):"",p.IsShiny?"Yes":"No",gen>2?str.gamelist[(int)p.Version]:"",place+(stores?"":" (this game doesn’t save it)"),gen>2?str.balllist[p.Ball]:"",Date(p.MetDate),(stores?p.MetLevel.ToString():""),Loc(true,p.EggLocation),Date(p.EggMetDate),p.FatefulEncounter?"Yes":"No",
   L(pi.HP,pi.ATK,pi.DEF,pi.SPA,pi.SPD,pi.SPE),L(p.IV_HP,p.IV_ATK,p.IV_DEF,p.IV_SPA,p.IV_SPD,p.IV_SPE),ev,L(p.Stat_HPMax,p.Stat_ATK,p.Stat_DEF,p.Stat_SPA,p.Stat_SPD,p.Stat_SPE),gen is >1 and <8?str.types[p.HPType+1]:"",gen>3&&ch>=0&&ch<str.characteristics.Length?str.characteristics[ch]:"",
   Mv(p.Move1,p.Move2,p.Move3,p.Move4),Mv(p.RelearnMove1,p.RelearnMove2,p.RelearnMove3,p.RelearnMove4),p.OriginalTrainerName,p.DisplayTID.ToString(),gen>2?p.DisplaySID.ToString():"",gen>2||p.Version==GameVersion.C?p.OriginalTrainerGender==0?"Male":"Female":"",gen>5?p.EncryptionConstant.ToString("X8"):"",string.Join(", ",rib),
   p is IScaledSize z&&gen>7?z.HeightScalar+"/"+z.WeightScalar:"",how,good?"":"no",p is ITeraType t?((MoveType)t.TeraTypeOriginal).ToString():"",p is IGigantamax gx&&gx.CanGigantamax?"Yes":""};
 }
 // what pack.py weighs to choose Attack or Sp. Atk: the rolled Pokémon's base stats, types, ability and moves in this game
 var src=GameData.GetLearnSource(ver);int[] ptTutor=[7,8,9,129,173,180,189,196,200,205,210,235,239,246,253,257,270,271,276,282,283,291,314,324,334,340,380,387,389,393,401,402,410,414,428,441,442,466];
 foreach(var o in order){
  int tk=0;if(o.f!=""){var forms=FormConverter.GetFormList(o.sp,str.types,str.forms,GameInfo.GenderSymbolASCII,ctx);tk=Array.FindIndex(forms,x=>N(x)==N(o.f));if(tk<0)tk=Array.FindIndex(forms,x=>N(x).StartsWith(N(o.f)));if(tk<0)tk=Form(o.id,o.sp,o.f);if(tk<0)tk=0;}
  if(o.sp==386&&gen==3)tk=o.rform;if(o.f==""&&!Usable(o.sp,0))for(byte k=1;k<8;k++)if(Usable(o.sp,k)){tk=k;break;}
  if(o.sp is 746 or 964&&Usable(o.sp,1))tk=1; // Wishiwashi and Palafin fight in their strong form
  var pi=table[o.sp,(byte)tk];int bf=o.f.StartsWith("Mega")||o.f is "Primal" or "Crowned" or "Gigantamax" or "Ultra"?Form(o.id,o.sp,o.f):tk;var lvl=new SortedSet<int>();var tm=new SortedSet<int>();
  foreach(var(s,f)in new[]{(o.sp,(byte)bf),(o.root,o.rform)}){
   foreach(var m in First(s,f))if(m>0)lvl.Add(m);foreach(var m in src.GetLearnset(s,f).GetMoveRange(100))lvl.Add(m);
   var pk=EntityBlank.GetBlank(tr);pk.Species=s;pk.Form=f;pk.CurrentLevel=100;var ok=new bool[1024];var evo=new EvoCriteria{Species=s,Form=f,LevelMin=1,LevelMax=100};
   src.GetAllMoves(ok,pk,evo,MoveSourceType.Machine);
   // PKHeX keeps no tutor list for Diamond, Pearl and Platinum: Platinum's own tutors, with HeartGold's list of who can learn them
   if(ver==GameVersion.Pt){var hg=new bool[1024];if(PersonalTable.HGSS.IsPresentInGame(s,f))GameData.GetLearnSource(GameVersion.HG).GetAllMoves(hg,pk,evo,MoveSourceType.SpecialTutor);foreach(var m in ptTutor)ok[m]|=hg[m];}
   else if(ver is not(GameVersion.D or GameVersion.P))src.GetAllMoves(ok,pk,evo,MoveSourceType.TypeTutor|MoveSourceType.SpecialTutor|MoveSourceType.EnhancedTutor);
   for(int m=1;m<ok.Length;m++)if(ok[m])tm.Add(m);}
  tm.ExceptWith(lvl);int si=slot[o.key];string ab=si>=0&&pi.AbilityCount>0?str.abilitylist[pi.GetAbilityAtIndex(Math.Min(si,pi.AbilityCount-1))]:"";
  rate[o.id]=new{a=pi.ATK,s=pi.SPA,b=new[]{pi.HP,pi.DEF,pi.SPD,pi.SPE},t=new[]{pi.Type1,pi.Type2}.Select(x=>((MoveType)x).GetMoveTypeGeneration((byte)gen).ToString().ToLowerInvariant()).Distinct(),ab,abs=gen<3?new string[0]:Enumerable.Range(0,Math.Min(3,table[o.sp,(byte)bf].AbilityCount)).Select(k=>str.abilitylist[table[o.sp,(byte)bf].GetAbilityAtIndex(k)]).ToArray(),l=lvl,m=tm,f=tk};
 }
 File.WriteAllText($"{outDir}/{g.Key}.json",JsonSerializer.Serialize(new{ext,ch=Enumerable.Range(0,6).Select(k=>str.characteristics[k*5+1]),t=target,m=res,i=info,k=need,o=rate,gen}));File.WriteAllLines($"{outDir}/{g.Key}.log",log);
 Console.WriteLine($"{g.Key} .{ext} targets {target.Count}/{g.Value.Length} files {res.Count} legal {legal} notes {log.Count}");
});
