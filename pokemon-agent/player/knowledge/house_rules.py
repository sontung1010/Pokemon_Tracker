"""The player's own rules. ../rules.md goes into every prompt; the switches below are enforced in code (set them in .env).

LOCK_TEAM=true      no swapping, and no catching but for DEX_CATCH. If the save has no National Pokédex, catching opens again after the first Hall of Fame (the Sevii story asks for 60 species): catches go to the PC.
DEX_CATCH=true      with a locked team, new species may still be caught until 50 are owned: Oak's aides pay with the Amulet Coin (40) and the Exp. Share (50). They stay in the PC.
BATTLE_ITEMS=false  no Bag item during a battle.
LEVEL_CAP=true      nobody trains past the next boss's ace (2 levels less when the gym after it is no stronger), and no advice to train before a boss has been lost to.
NO_PACING=true      no walking up and down in grass for experience: grind() stays shut.
After a loss to a gym leader the team trains first, in the training order, on a walk past wild Pokémon (train_first): one more level for anybody, then it tries again.
Everybody strong enough at the cap already (settled): no must; the model fights again with a new plan (knowledge/boss_plan.py) or gives a weak one a level first (choice).
POST_GAME=true      the run goes on after the first Hall of Fame until the Elite Four and Blue are beaten again with their stronger teams."""
import os
from pathlib import Path

from knowledge import boss_plan

PATH = Path(os.environ.get("RULES_FILE") or Path(__file__).resolve().parents[2] / "rules.md")
LESSONS = PATH.with_name("experience.md")            # what the player taught or a run learned: also the text for later training
LOCKED = "The player has locked the team: no swapping, and nothing to catch here. Go on with the Pokémon you have."
RULES_HEAD, NOW_HEAD = "## THE PLAYER'S RULES", "## THE PLAYER'S RULES IN NUMBERS, right now"      # the second part changes as you play: system_prompt.split_live
DEX_GOAL = 50                                       # species caught for the last aide's gift, the Exp. Share
_main: set = set()                                  # the player's six, by personality value (journal: main_team)
_wanted = ""                                       # the HM move a helper is still to be caught for
_caught = 0                                         # set by block()
_resting: set = set()                               # personality values of the Pokémon one more beaten foe takes over the cap (agent/skills/cap_watch.py)
_away: list = []                                    # the main six that wait in the PC now (agent/skills/cap_bench.py)
_where, _shut = "", ()                                # where the trainers are that still pay, and the story places that wait for the whole team (agent/skills/story_team.py)
_top = 0                                            # the level cap in force (agent/skills/story_team.py)
_pupils = 0                                         # trainers to beat in the boss's gym before he is challenged, set in his town (agent/skills/cap_bench.py)
NO_ITEMS = "The player's rule: no items in battle. Use use_move, switch_pokemon or (wild only) flee_battle. Items are fine outside battle."
ROAD_LEVELS = 30                                    # levels the team gains together before the rival on the way to the next gym is fought in any case: the estimate may be wrong
ROAD_RETRY = 6                                      # and after a battle with him that came to nothing
RETRY_LEVELS = 1                                    # levels the team gains together after a loss before the boss is tried again, however often he won (the player, 2027-01-01: try, train, repeat)
WALKS = {"Brock": "Call go_to('Viridian City'), then go_to('Pewter City'): the way there and back leads through Viridian Forest."}
WALK = "Walk with go_to through a route or cave with wild Pokémon to the place behind it, and back."
CAP_GAP = 2                                         # levels between the cap of one gym and that of the next, at least
CHAMPION_ACE, REMATCH_ACE = 63, 75                  # Blue's best Pokémon, first time and rematch (read from the ROM)
FLAG_NETWORK_MACHINE = 0x844                        # the last Sevii Islands step: the League's stronger teams are open
_cleared = False                                    # set by block() from the journal, for the callers that have no journal at hand


def _on(name: str, default: str = "") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


def team_locked() -> bool:
    return _on("LOCK_TEAM") and not _cleared


def dex_catch() -> bool:
    """May a locked team still catch NEW species (for the aides' gifts)? They go to the PC because the party is full."""
    return _on("DEX_CATCH") and _caught < DEX_GOAL


def no_pacing() -> bool:
    """No grind() in the grass: the player fights what turns up on the way."""
    return _on("NO_PACING")


def legendary(species: int) -> bool:
    from knowledge.one_shot import LEGENDS, ROAMERS
    return species in LEGENDS or species in ROAMERS


def always_catch(foe) -> bool:
    """Shiny and legendary Pokémon are caught whatever the other rules say; they go to the PC."""
    return bool(getattr(foe, "is_shiny", False)) or legendary(foe.species_id)


def gym_run(ltm, party) -> bool:
    """Close to the cap: go straight to the boss, round the trainers (knowledge.cap_plan)."""
    from knowledge.cap_plan import gym_run as ready
    if road_wait(ltm, party):                         # somebody stands in between, and those who may still fight are not ready for him: no way round trainers
        return False
    if _pupils or benches() and (train_first(ltm, party) or settled(ltm, party)):              # who is at the cap waits in the PC: the others still train after a loss
        return False
    return ready([p.level for p in whole(party) if not is_helper(p)], cap(ltm)[0])


def swaps_locked() -> bool:
    return _on("LOCK_TEAM")


def no_battle_items() -> bool:
    return not _on("BATTLE_ITEMS", "true")


def is_helper(mon) -> bool:
    """Is this party member not one of the player's six (an HM helper, or a catch on its way to the PC)?"""
    return bool(_main) and getattr(mon, "personality", None) not in _main


def set_resting(ids) -> None:
    global _resting
    _resting = set(ids)


def rests(mon) -> bool:
    """Must this one stay out of the fight? One more beaten foe would take it over the level cap, and a share is enough: whoever was sent in against a foe gets one."""
    return getattr(mon, "personality", None) in _resting


def set_away(mons) -> None:
    global _away
    _away = list(mons)


def set_pupils(n: int) -> None:
    global _pupils
    _pupils = n


def set_training(where: str, shut, top: int = 0) -> None:
    global _where, _shut, _top
    _where, _shut, _top = where, tuple(shut), top


def cap_now() -> int:
    """The level cap for the callers that have no journal at hand; 0 = not known."""
    return _top


def benches() -> bool:
    """Can one at the cap wait in the PC (a locked, full team)? Then the others go on training after a loss."""
    return level_rule() and swaps_locked() and bool(_main)


def whole(party) -> list:
    """The party and those of the six that wait in the PC: a level total must not drop because somebody was put away."""
    here = {getattr(p, "personality", None) for p in party}
    return [*party, *(p for p in _away if p.personality not in here)]


def next_boss(ltm) -> str:
    """Whose team to train for: the rival on the way to the next gym while he is not beaten (journal: road_boss, set in cap_watch), else the boss."""
    return (getattr(ltm, "data", None) or {}).get("road_boss") or cap(ltm)[1]


def helper_wanted(species: int) -> bool:
    """Is a helper still missing, and could this wild species be it?"""
    if not _wanted:
        return False
    from knowledge.hm_policy import learns
    return learns(species, _wanted)


def level_rule() -> bool:
    return _on("LEVEL_CAP")


def cap(ltm) -> tuple[int, str]:
    """(level cap, for whom) for the journal's progress: the ace's level, but always CAP_GAP under the cap of the gym after it. Koga and Sabrina both have L43: the fight with Koga lifts the team a
    level or two, and it would stand over Sabrina's cap (the player, 2027-01-02)."""
    from knowledge.leafgreen_data import GYMS
    from knowledge.readiness import GYM_ACE_LEVEL
    data = getattr(ltm, "data", None) or {}
    beaten = set(data.get("gyms_beaten", []))
    if "hall_of_fame" in data.get("milestones", []):
        return REMATCH_ACE, "Champion Blue (rematch)"
    ahead = [g["leader"] for g in GYMS if g["leader"] not in beaten]
    if not ahead:
        return CHAMPION_ACE, "Champion Blue"
    top = CHAMPION_ACE
    for leader in reversed(ahead):
        top = min(GYM_ACE_LEVEL[leader], top - CAP_GAP)
    return top, ahead[0]


def cap_why(ltm) -> str:
    """Where the cap comes from, for the texts that name it."""
    from knowledge.readiness import GYM_ACE_LEVEL
    top, who = cap(ltm)
    ace = GYM_ACE_LEVEL.get(who, top)
    return f"{who}'s ace" if ace <= top else f"{who}'s ace is L{ace}; lower, because beating {who} lifts the team a level or two and it must still fit the cap of the gym after that"


def capped_wild(ltm, level: int, tried_to_flee: bool, rest: bool) -> str:
    """Why the active Pokémon may not fight on in a WILD battle ('' = it may): it is at the cap, and this foe's experience takes it over (`rest`: rests()). With room left it may: it is the one
    that finishes the fights of the weak ones (switch_training.escort). Being at the cap was enough to refuse once, while switch_pokemon said "stay in with it" (2027-01-01)."""
    if not level_rule() or tried_to_flee or not rest:
        return ""
    top, who = cap(ltm)
    if level < top:
        return ""
    return (f"LEVEL CAP: your active Pokémon is L{level}, the cap is L{top} ({cap_why(ltm)}), and even a share of this foe's experience takes it over. "
            "Call flee_battle(). (A caught Pokémon gives no experience: catch() is fine.)")


def capped_candy(ltm, mon) -> str:
    """Why `mon` may not eat a Rare Candy ('' = it may)."""
    top, who = cap(ltm)
    return f"LEVEL CAP: {mon.species_name} is L{mon.level}, the cap is L{top} ({cap_why(ltm)}). No Rare Candy." if level_rule() and mon.level >= top else ""


def goal(rt):
    """Goal predicate for POST_GAME: the League beaten again after the Network Machine (its trainers then use their stronger teams)."""
    def done(_state, ltm) -> bool:
        try:
            from game.constants import Addr
            if not rt.reader.read_flag(FLAG_NETWORK_MACHINE):
                return False
            n = rt.reader.read_game_stat(Addr.GAME_STAT_ENTERED_HOF)
            if n is None:
                return False
            if ltm.data.get("hof_before_rematch") is None:
                ltm.data["hof_before_rematch"] = n
            return n > ltm.data["hof_before_rematch"]
        except Exception:
            return False
    return done


def training(ltm, party) -> list:
    """The party in training order for the next boss (best first); [] when the level rule is off."""
    if not level_rule() or ltm is None or not party:
        return []
    from knowledge.training_order import order
    top, who = cap(ltm)[0], next_boss(ltm)
    party = [p for p in party if not is_helper(p) and (who == cap(ltm)[1] or p.level < top)]          # only the boss himself is worth the last step over the cap
    return order(party, who, min(top, 100))


def road_again(ltm, party) -> None:
    """The battle with that rival was lost, or won only with one who went over the cap: not again before the team has gained ROAD_RETRY levels, whatever the estimate says."""
    ltm.data["road_need"] = sum(p.level for p in whole(party) if not is_helper(p)) + ROAD_RETRY


def road_wait(ltm, party) -> str:
    """Why the rival on the way to the next gym has to wait, and how to train ('' = go): until those under the cap can beat him without the others, or have gained ROAD_LEVELS."""
    from knowledge.training_order import can_win, trainee, win_level
    data = getattr(ltm, "data", None) or {}
    who = data.get("road_boss")
    if not who or not level_rule() or not party:
        return ""
    top = cap(ltm)[0]
    six = [p for p in whole(party) if not is_helper(p)]
    ranked = training(ltm, party)
    now = trainee(ranked, top)
    levels = sum(p.level for p in six)
    if now is None or levels >= data.get("road_need", 0) and (levels - data.get("road_from", 0) >= ROAD_LEVELS or can_win(ranked, who)):
        return ""
    out = ", ".join(p.species_name for p in six if p.level >= top)
    goal = win_level(now, who, top)
    return (f"TRAIN FIRST for the {who.split(' (')[0]}" + (f": {out} must stay out of that fight (level cap), and the others are too weak without it. " if out else ": the team is too weak for him. ")
            + f"{now.species_name} L{now.level} leads and trains" + (f" to L{goal}: there it can beat his whole team alone. " if goal else ". ")
            + "Fight the trainers near him: quest('sweep S.S. Anne'), then quest('sweep Routes 6-8'). A foe too strong for the lead: switch on turn 1, both gain. heal() when hurt. "
              "quest('cut') opens by itself when the team is ready.")


def how_to_train(ltm, party) -> str:
    """Who leads and where to go: the pupils by switch training or with the Exp. Share, else the first in the training order."""
    from knowledge.exp_share import held
    from knowledge.switch_training import finishers, pupils
    from knowledge.training_order import trainee, win_level
    top, who = cap(ltm)
    ranked = training(ltm, party)
    weak, now = pupils(party, ranked, top), trainee(ranked, top)

    def leads(p) -> str:
        goal = win_level(p, who, top)
        return f"{p.species_name} L{p.level} leads and trains" + (f" to L{goal}: there it can beat {who}'s whole team alone. " if goal else ". ")
    if weak and held(party):
        out = f"{weak[0].species_name} L{weak[0].level} holds the Exp. Share and gains without fighting; the strong ones fight. "
    elif weak:
        mates = ", ".join(f"{p.species_name} L{p.level}" for p in sorted(finishers(party, weak[0]), key=lambda p: -p.level)[:2])
        out = f"{leads(weak[0])}SWITCH TRAINING: switch to a strong one ({mates}) in the first turn, it finishes the fight and both gain. "
    elif now:
        out = leads(now)
    else:
        out = ""
    return out + (_where or WALKS.get(who, WALK)) + " heal() when hurt, then go on."


def settled(ltm, party) -> list:
    """After a loss to the next gym leader: is everybody who is strong enough for him at the level cap already, and is that half of the team? Then training is no must any more: the weak ones, in
    training order (the player, 2027-01-01: fight again at once with a new tactic, or first give a weak one a level; the model chooses). [] = no."""
    from knowledge.switch_training import strong_from
    from knowledge.training_order import NEAR
    if not level_rule() or ltm is None or not party:
        return []
    top, who = cap(ltm)
    if who.startswith("Champion") or not ((getattr(ltm, "data", None) or {}).get("boss_losses") or {}).get(who, 0):
        return []
    six = [p for p in whole(party) if not is_helper(p)]
    able = [p for p in six if p.level >= strong_from(top)]
    return [p for p in training(ltm, party) if p.level < strong_from(top)] if len(able) * 2 >= len(six) and all(p.level >= top - NEAR for p in able) else []


def choice(ltm, party, step: str) -> str:
    """The two ways after a loss with a settled() team ('' = it is not)."""
    weak = settled(ltm, party)
    if not weak:
        return ""
    who = cap(ltm)[1]
    return (f"YOUR CHOICE after the loss to {who}: everybody strong enough is at the level cap, so there is no need to train. EITHER call quest('{step}') now and win by the new PLAN, OR first give a weak "
            f"one a level ({', '.join(f'{p.species_name} L{p.level}' for p in weak)}): better stats, maybe a new move. For that: {how_to_train(ltm, party)} Lost again: a new plan again, until you win.")


def train_first(ltm, party) -> str:
    """Why the gym has to wait after a loss to its leader, and how to train ('' = go and fight): until anybody of the team is
    RETRY_LEVELS higher than at the last loss, or nobody has room under the cap. No estimate and no count of the losses: bosses are to be beaten at the lowest level that works."""
    from knowledge.leafgreen_data import GYM_MAP_LEADER
    from knowledge.training_order import trainee
    data = getattr(ltm, "data", None) or {}
    top, who = cap(ltm) if level_rule() and party else (0, "")
    lost = (data.get("boss_losses") or {}).get(who, 0)
    if not lost or who.startswith("Champion") or not benches() and gym_run(ltm, party):
        return ""
    if settled(ltm, party):
        return ""
    ranked = training(ltm, party)
    now = trainee(ranked, top)
    at = next((v for k, v in (data.get("gym_losses") or {}).items() if GYM_MAP_LEADER.get(tuple(map(int, k.split("/")))) == who), 0)
    gained = sum(p.level for p in whole(party) if not is_helper(p)) - at
    if now is None or gained >= RETRY_LEVELS:
        return ""
    return f"TRAIN FIRST: you lost to {who}. One more level for anybody in the team, then try {who} again. {how_to_train(ltm, party)}"


def _training_line(ltm, party) -> str:
    from knowledge.training_order import trainee, win_level
    top, who = cap(ltm)[0], next_boss(ltm)
    ranked = training(ltm, party)
    if not ranked:
        return ""
    def goal(p) -> str:
        alone = None if who.startswith("Champion") else win_level(p, who, top)
        return f" (beats the whole team alone from L{alone})" if alone and alone > p.level else " (can beat the whole team alone now)" if alone else ""
    names = " > ".join(f"{p.species_name} L{p.level}{goal(p)}" for p in ranked)
    line = f"- TRAINING ORDER for {who} (computed, best first; you may change it): {names}."
    now = trainee(ranked, top)
    if not now:
        return line + " All are at the cap: go and fight."
    if no_pacing():
        from knowledge.exp_share import held
        from knowledge.switch_training import pupils
        if weak := pupils(party, ranked, top):
            if held(party):
                return line + f" {weak[0].species_name} is far behind and holds the Exp. Share: it gains without fighting, the others fight."
            return line + (f" {weak[0].species_name} is far behind, so it is put in the lead by itself: SWITCH TRAINING. In the first turn switch to the strong one the fight names; "
                           "it finishes, both gain, and the weak one is not hit.")
        return line + f" {now.species_name} is put in the lead by itself: travel on and fight what you meet."
    return line + f" To train: grind(pokemon='{now.species_name}', level={min(top - 1, now.level + 4)})."


def block(ltm=None, party=(), step="", caught=None, boost="") -> str:
    """The rules section, read again for every decision, so an edit counts at once. Lines that start with # or > are notes for the player."""
    global _cleared, _caught, _main, _wanted
    from knowledge.story_bosses import gym_beat
    if caught is not None:
        _caught = caught
    if ltm is not None:
        if swaps_locked() and not ltm.data.get("main_team") and len(party) == 6:
            ltm.data["main_team"] = [p.personality for p in party]
        _main, _wanted = set(ltm.data.get("main_team") or []), ltm.data.get("helper_wanted") or ""
        done = ltm.data.get("milestones") or []
        _cleared = "hall_of_fame" in done and "national_dex" not in done      # only the National Pokédex asks for more species
    try:
        lines = [ln.rstrip() for ln in PATH.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.lstrip().startswith(("#", ">"))]
    except OSError:
        lines = []
    now = []
    if level_rule() and ltm is not None:
        top, who = cap(ltm)
        full = [p.species_name for p in party if p.level >= top]
        shut, room = ([p.species_name for p in party if p.level >= top and rests(p) is r] for r in (True, False))
        now.append(f"- LEVEL CAP NOW: L{top} ({cap_why(ltm)})." + (f" Already there: {', '.join(full)}." if full else " Everyone is under it.")
                   + (f" Keep {', '.join(shut)} out of every battle but {who}'s: one more beaten foe and it is undone." if shut else "")
                   + (f" Room for a little more experience, only to finish a fight for a weaker one: {', '.join(room)}." if room else ""))
        if line := _training_line(ltm, party):
            now.append(line)
        if _shut:
            now.append(f"- NOT BEFORE {who} IS BEATEN: {', '.join(_shut)}. A rival or Giovanni waits there, and those fights are for all six together.")
        if wait_pc := [p for p in _away if p.level >= top]:
            now.append(f"- IN THE PC at the level cap: {', '.join(f'{p.species_name} L{p.level}' for p in wait_pc)}. The code fetches it by itself just before {who}. Play with the others until then.")
        elif full and swaps_locked() and _main and any(p.level < top for p in party):
            now.append(f"- heal() at a Pokémon Center also puts {', '.join(full)} into the PC until {who}, so that the others get the experience.")
        if _pupils and not train_first(ltm, party) and not road_wait(ltm, party):
            now.append(f"- THE GYM of {who}: beat its trainers first ({_pupils} left), they give the others experience. Then the code fetches who waits in the PC, heals, and {who} comes last. "
                       "The gym's quest does all of it in this order: call it again after each battle.")
        if gym_run(ltm, party):
            now.append(f"- NEAR THE CAP: go straight to {who} now. Travel walks round trainers by itself; flee wild battles. The trainers are fought after the badge.")
        if (note := ltm.data.get("cap_note")) and party and (note[0] != top or not any(p.species_name and p.species_name in note[1] for p in party)):
            ltm.data["cap_note"] = note = None                   # whoever it names waits in the PC, or the cap has moved: it only confuses (2027-01-01: half of a 2,500-token thought)
        if note:
            now.append(note[1])
        if ltm.data.get("out_note"):
            now.append(ltm.data["out_note"])
        if swaps_locked() and (plan := boss_plan.make(ltm, [p for p in whole(party) if not is_helper(p)], who)):
            now.append(plan["text"])
    if team_locked():
        now.append(f"- {_caught} of {DEX_GOAL} species caught (Amulet Coin at 40, Exp. Share at 50). Every NEW species you meet: catch() it (weaken it first if it is strong), it goes to the PC. "
                   "The Exp. Share is worth it: its holder gains from every fight without being in it. Team healthy and nothing urgent, or training: quest('hunt new') goes to the nearest place with new "
                   "species." if dex_catch() else "- " + LOCKED)
    if boost:
        now.append(boost)
    if swaps_locked() and (mates := [p.species_name for p in party if is_helper(p)]):
        now.append(f"- NOT ONE OF THE SIX: {', '.join(mates)} (HM helper or a catch). It never fights, not even as the last one standing. The code puts it into the PC at the next Pokémon Center, and "
                   "fetches an HM helper when the way needs it. You need not call hm_helper().")
    if _wanted:
        now.append(f"- HM HELPER WANTED for {_wanted}: when you meet a wild Pokémon that the game says is worth a ball for it, catch it.")
    if no_battle_items():
        now.append("- Items in battle are switched off (a Poké Ball at a NEW wild species is the one exception). Ignore any advice to use one there.")
    if wait := train_first(ltm, party) or (road_wait(ltm, party) if step == "cut" else ""):
        now.append(f"- NEXT STEP: {wait}")
    elif step == gym_beat(cap(ltm)[1]) and not boss_plan.live() and (free := choice(ltm, party, step)):
        now.append(f"- NEXT STEP: {free}")
    elif step:
        now.append(f"- NEXT STORY STEP: call quest('{step}'). It walks there and tells you what to do. Healthy team and nothing urgent: call it. Do not walk in and out of buildings.")
    if not lines and not now:
        return ""
    try:
        learned = [ln.rstrip() for ln in LESSONS.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]
    except OSError:
        learned = []
    if learned:
        lines += ["\n## EXPERIENCE from earlier play: use it when it fits the fight", *learned]
    return f"\n\n{RULES_HEAD}: they outrank everything above. Follow every one, every turn\n" + "\n".join(lines) + f"\n\n{NOW_HEAD}\n" + "\n".join(now) + "\n"
