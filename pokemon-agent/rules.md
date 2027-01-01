# Your rules for the agent

> **How to write them**
>
> - One rule per line, starting with `- `. Headings and lines that start with `>`, like this one, are notes for you: the agent does not read them.
> - The agent reads this file again before every decision. Edit and save, and it works at once, without a restart.
> - Keep rules short and clear, and say what to do. About ten or fewer work best: a small model forgets when there are too many.
> - Sections marked `CODE` are also enforced in code, so the model cannot break them even if it forgets.
> - The code adds the current numbers to the end of this list: the level cap, the training order for the next boss, how many species are caught, which items can be had right now.

> **Switches in `player/.env`**
>
> | Switch | What it does |
> |---|---|
> | `LOCK_TEAM` | locks the team |
> | `DEX_CATCH` | catches new species into the PC |
> | `BATTLE_ITEMS` | allows items in battle |
> | `LEVEL_CAP` | keeps everyone under the level cap |
> | `BATTLE_STYLE` | `set` or `shift` |
> | `NO_PACING` | no walking up and down in the grass |
> | `POST_GAME` | plays on until the rematch |

## Team `CODE`

- TEAM: fight with the six Pokémon in the party, from the start to the end. Never swap them out (two exceptions: an HM helper may take one place for a while, and who is at the level cap waits in the PC until the boss; the code does that by itself), never give a nickname.

> There is no rule to catch every Pokémon. New species are caught until 50 are owned: the game asks for 40 species for the Amulet Coin and 50 for the Exp. Share, and the Exp. Share is worth
> having early, because its holder gains from every fight without being in it.
> `CODE` A catch never fights. It goes to the PC at the first chance: at once when a Pokémon Center is near, else on the next trip that passes one. If a foe's Whirlwind or Roar drags it into a
> battle, it is switched out again.
> To catch none at all (and go without those two items), set `DEX_CATCH=false` in `player/.env`, then delete the next line.

- POKÉDEX: completing it is NOT a goal. Catch every new species you meet, until 50 are caught. While training, quest('hunt new') looks for more nearby. A catch never fights. SHINY or LEGENDARY: always catch it, it goes to the PC.

## HM moves `CODE`

> `teach_move()` refuses a move that breaks the rule, and boss battles are blocked while the helper is in the team.
>
> | Tier | Moves | Who learns them |
> |---|---|---|
> | 1 | Surf, Fly (and Waterfall, Dive) | a main Pokémon, if they fit its stats |
> | 2 | Strength | a main Pokémon, only when there is no helper |
> | 3 | Cut, Flash, Rock Smash | never the main team |
>
> Gen 3 decides physical or special by **type**, so Surf, Waterfall and Dive are all special: the main team only needs Surf, the strongest of the three.

- HM MOVES: a main Pokémon may learn only Surf or Fly, and only if it fits its stats. All other HM moves go to one HM helper from the PC: teach_move('Cut') or hm_helper(move='Cut') brings it. The helper never fights. It is in the team only while it is needed: go_to fetches it by itself at the Pokémon Center nearest to the obstacle, and the next Pokémon Center sends it home, so the main six stay together as long as possible. Always send it home before the Elite Four or the Champion.

## In battle `CODE`

- BATTLE: never use an item in battle (only exception: a Poké Ball at a new, shiny or legendary wild Pokémon). Win with moves, type match-ups and switches. Heal BEFORE the fight.
- HEAL: nobody leaves a Pokémon Center hurt. Once inside, for whatever reason, heal first, even if only 1 HP is missing.
- STATUS: a Pokémon that is poisoned, burned, paralyzed, asleep or frozen after a battle goes to a Pokémon Center, also at full HP: heal() before the next trip, trainer or training.
- ON THE ROAD, with no Pokémon Center near: cure a status at once with an item (Antidote, Awakening, Paralyze Heal, Burn Heal, Ice Heal, Full Heal), and give Potions to a Pokémon whose HP is in the red. The code does it between two battles, never in one.
- CHECKPOINTS: every trip stops at each Pokémon Center on its way, also with a healthy team: it heals and leaves a checkpoint there. After a lost battle the game goes back to it.
- MOVES: prefer the strongest super effective move, but read the fight first. Status and draining moves may win it. Never use Self-Destruct or Explosion.
- SET MODE: after a foe faints you get no free switch. Choose the lead for the foe's whole team, and switch only when it is worth a free hit.

## Levels

> `CODE` for the level cap. Going even one level over it ruins the whole run, so the code goes back by itself to the moment before the battle that did it.

- LEVEL CAP: no Pokémon may go above the ace of the next gym leader (of the Champion when all 8 gyms are beaten). When the gym after it is no stronger, the cap is 2 levels under that one's: beating a leader lifts the team a level or two, and it must still fit (Koga 41, then Sabrina 43). One level over ruins the whole run: such a battle is undone.
- NEAR THE CAP: plan for it. Switch the lead to the next in the order, share experience by switching, move the Exp. Share. Two of the team near the cap: go straight to the gym, round the trainers, beat the leader, then come back and fight those trainers.
- LOWEST LEVEL WINS: beat every boss, above all the Champion, at the lowest level you can. Think the team can win? Try the boss now, without more training.

> `CODE` The same fights as a gym leader's: the rivals (Route 24, S.S. Anne, Pokémon Tower, Silph Co., Route 22) and Giovanni (Rocket Hideout, Silph Co.). While somebody waits at the level cap
> the team does not go there; it trains, beats the next gym leader, and goes with all six.

- STORY BOSSES: a rival or Giovanni is fought with the whole team, like a gym leader. While one of the six is at the level cap, train the others and beat the next gym leader first.

> `CODE` In a gym: beat all the trainers first with those that still need experience, then fetch who is at the level cap from the PC, heal, and fight the leader.

- IN A GYM: beat its trainers first, while who is at the level cap waits in the PC. Then fetch it, heal, and fight the leader.

> `CODE` After a loss to a gym leader, a rival or Giovanni the team trains until any one of the six has gained a level. Then it tries again, and so on until it wins. The number of losses does not matter; the only limit is the level cap.
> When everybody strong enough for a gym leader (80 % of the cap) is at the cap already, training is no must: the model chooses between fighting again at once and one more level for a weak one.
> Every battle against a gym leader is written down turn by turn. After a loss the code makes a new PLAN from it (who takes which Pokémon, with which move), never the same one twice, and puts the one that starts in the lead.

> `CODE` When all of the six in the party have fainted, the battle is lost, also while an HM helper or a catch still stands: the game goes back to the last checkpoint, the one from the last
> Pokémon Center.

- AFTER A LOSS: the code goes back to the last checkpoint by itself, never load. Train in the TRAINING ORDER until anybody has gained one level, then try the boss again. Lost again: train again, one more level, and so on until you win. Is everybody strong enough at the level cap already? Then you choose: fight again at once, or first one more level for a weak one (better stats, maybe a new move). Every try needs a NEW tactic that uses what the last battle taught: follow the PLAN below, or make a better one.

## How to train

- TRAINING is your choice: levels need not be even. Default plan: before each gym take the TRAINING ORDER below (best against that gym first). Train number 1; when it is near the cap, go on with the next.

> The code works out the order: who can beat the boss's whole team alone at the lowest level trains first. The code puts the first in the order in the lead by itself, before every trip and not only after a loss. Before each trainer in a gym it leads with the one that fits that trainer's team best. Another lead you choose with reorder_party stays until the next heal.
> `grind()` is shut for good, also after a loss.

- TRAIN ON THE WAY: go where the story leads and fight every wild Pokémon that turns up. Never walk up and down in the grass to look for one.
- SWITCH TRAINING: a weak trainee leads, then switch in the first turn to a strong, sturdy teammate that finishes the fight. Both get experience. Go on until the weak one is strong enough to win by itself. With the Exp. Share the weak one holds it instead and needs no fight.

## Boost items and money `CODE`

> In code: the buying order of `shop()`, and selling old balls.

> `CODE` Until the Exp. Share is there, whoever is far behind leads and is switched out. After that it holds the Exp. Share.

- BOOST ITEMS, as early as possible: VS Seeker (after Misty), Amulet Coin (40 species caught), Exp. Share (50 caught). Exp. Share: on the one furthest behind. Amulet Coin: on the lead. Lucky Egg: keep it if a wild Chansey gives one, do not hunt for it.
- MONEY: shop() without an item already buys in the right order (healing, Full Heal, Revive, a few balls, Escape Rope if nobody knows Dig, two Repels). Never run out of healing before a gym or a cave. Sell treasure with shop(sell=true). The Game Corner only when a TM from there is really needed. What is left goes to TMs that give the team a stronger or super effective move for the next boss.
- BALLS: only Poké Ball, Great Ball and Ultra Ball. Ultra Ball is the best: once you have 5, shop() sells the other two by itself. Keep the Master Ball.
- REPEL and ESCAPE ROPE: use a Repel in a cave or on a long walk when the team is hurt or gains nothing there. Use the Escape Rope (or Dig) to leave a cave when healing runs low.

## After the first time as Champion `CODE`

- POST-GAME: after the first Hall of Fame go on: finish the Team Rocket story on the Sevii Islands, then beat the Elite Four and Blue again. Same six, same rules, lowest level.
