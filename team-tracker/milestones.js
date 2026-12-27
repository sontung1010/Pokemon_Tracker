// What a run can clear, per game. Battles only, picked from pokemonpostgame.com (Scarlet/Violet and Legends: Z-A from other guides).
// [games, main story, [[id, post-game battle]...], League rematch or '', [trainer sprite or '', strongest trainer, short name, id if not 'boss'] or null when the League rematch already is that]
// Ids are saved in runs: never rename or reuse one.
// Streak facilities (Battle Frontier, Trainer Tower, Battle Tower and the like) are left out on purpose. Their retired ids: tower silver gold hill ttower palmer subway maison tree.
const MILES=(()=>{
  const kanto=['kanto','All 8 Kanto badges'],stark=['stark','Stark Mountain'];
  return Object.fromEntries([
    ['red blue yellow','Elite Four and Champion Blue',[],'Elite Four and Blue again',null],
    ['gold silver crystal','Elite Four and Champion Lance',[kanto],'Elite Four and Lance again',['red-gen2','Red on Mt. Silver','Red']],
    ['ruby sapphire','Elite Four and Champion Steven',[],'Elite Four and Steven again',null],
    ['emerald','Elite Four and Champion Wallace',[],'Elite Four and Wallace again',['steven','Steven in Meteor Falls','Steven']],
    ['firered leafgreen','Elite Four and Champion Blue',[['sevii','Team Rocket on the Sevii Islands']],'Elite Four and Blue at higher levels',null],
    ['diamond pearl','Elite Four and Champion Cynthia',[stark],'Elite Four and Cynthia again',['barry','Barry in the Fight Area (Lv. 74 after 20 League wins)','Barry']],
    ['platinum','Elite Four and Champion Cynthia',[stark],'Elite Four and Cynthia, after Stark Mountain',['barry','Barry in the Survival Area (Lv. 85 after 20 League wins)','Barry','rival']],
    ['heartgold soulsilver','Elite Four and Champion Lance',[kanto,['gyms','All 16 Gym Leader rematches']],'Elite Four and Lance, after Kanto',['red','Red on Mt. Silver','Red']],
    ['black white','N and Ghetsis at N’s Castle',[['cheren','Cheren on Victory Road']],'Elite Four rematch and Champion Alder',['cynthia','Cynthia in Undella Town','Cynthia']],
    ['black2 white2','Elite Four and Champion Iris',[['colress','Colress at the P2 Laboratory'],['benga','Benga in Black Tower or White Treehollow'],['pwt','World Tournament: Champions']],'Elite Four and Iris again',['cynthia','Cynthia in Undella Town','Cynthia']],
    ['x y','Elite Four and Champion Diantha',[['looker','Looker’s missions']],'Elite Four and Diantha again',['','Serena or Calem in Kiloude City','Rival','rival']],
    ['omegaruby alphasapphire','Elite Four and Champion Steven',[['delta','Delta Episode']],'Elite Four and Steven with Megas, after the Delta Episode',['wally','Wally at the Battle Resort','Wally']],
    ['sun moon','Elite Four and Professor Kukui',[],'Elite Four and a title defense',['red','Red or Blue at the Battle Tree','Red or Blue']],
    ['ultrasun ultramoon','Elite Four and Hau',[['rocket','Rainbow Rocket: Giovanni']],'Elite Four and a title defense',['red','Red or Blue at the Battle Tree','Red or Blue']],
    ['letsgopikachu letsgoeevee','Elite Four and Champion Trace',[['blue','Trainer Blue'],['green','Green in Cerulean Cave']],'Elite Four and Trace again',['red','Red, after 6 Master Trainers','Red']],
    ['sword shield','Champion Cup and Leon',[['sord','Sordward and Shielbert'],['star','Galarian Star Tournament (DLC)'],['boss','Leon at the Battle Tower']],'Champion tournament again',['','Mustard at full strength, on the Isle of Armor (DLC)','Mustard','mustard']],
    ['brilliantdiamond shiningpearl','Elite Four and Champion Cynthia',[stark,['gyms','All 8 Gym Leader rematches']],'Elite Four and Cynthia again',null],
    ['legendsarceus','Dialga and Palkia',[['arceus','Arceus'],['tenacity','Training Grounds: Path of Tenacity'],['reverie','Eternal Battle Reverie']],'',['volo','Volo and Giratina','Volo']],
    ['scarlet violet','The Way Home, in Area Zero',[['gyms','All 8 Gym Leader rematches'],['ace','Academy Ace Tournament'],['teal','The Teal Mask story (DLC)']],'Elite Four in the League Club Room (DLC)',['','Champion Kieran at Blueberry Academy (DLC)','Kieran']],
    ['legendsza','Main story, up to the credits',[['rival','Infinite Z-A Royale: rival in the 15th Reward Match'],['zygarde','Zygarde'],['dimension','Mega Dimension story (DLC)']],'',['','L, after Xerneas and Yveltal','L']],
    ['other','Main story',[['post','Post-game battles']],'Elite Four and Champion again',['','The strongest trainer','Strongest']]
  ].flatMap(([ids,main,post,e4,ace])=>{
    const l=[{id:'main',kind:'Main game',label:main,item:'champion'},...post.map(([id,label])=>({id,kind:'Post-game',label,item:'macho-brace'}))];
    if(e4)l.push({id:'e4',kind:'League rematch',label:e4,item:'vs-seeker'});
    if(ace)l.push({id:ace[3]||'boss',ace:1,kind:'Strongest trainer',label:ace[1],item:'rainbow-wing',who:ace[0],short:ace[2]});
    return ids.split(' ').map(g=>[g,l]);
  }));
})();
