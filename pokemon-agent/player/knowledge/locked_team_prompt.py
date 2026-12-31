"""The system prompt for a locked team: the general advice to catch, box, swap and fill the Pokédex is taken out, so it never argues
with the player's rules. Each edit is (start of the passage, start of what follows it, replacement)."""

EDITS = (
    ("- **Nicknames:**", "\n- **", "- **Nicknames:** none. The player wants the original names."),
    ("3. **Catch** — a team", "\n4. **Level the team", "3. **The team is set.** Use and train the six you have. Never look for other Pokémon."),
    ("4. **Level the team that fights**", "\n5. **", "4. **Train by priority**, not evenly: THE PLAYER'S RULES at the end give the order. XP is split between every Pokémon that was on the field, so lead with the\n"
     "   trainee and switch to a stronger one on the first turn: both gain, and the weak one is never hurt. Works in trainer battles too."),
    ("5. **", "\n6. **Then**", "5. **Completing the Pokédex is NOT a goal.** Catch each new species you meet until the game has paid with the Exp. Share (THE PLAYER'S RULES), no more."),
    ("## The PC (box storage)", "\n## Decision Priority", ""),
    ("4. **To CATCH a wild Pokémon", "\n   Reading `Your moves`", "4. **Do not `catch()`** unless the observation says this species is worth a ball. The team never changes."),
    ("**Judge your specimens.**", "\n**Tag-switch XP.**", ""),
    ("**Team gaps.**", "\n**Tag-switch XP.**", ""),
    ("A status move (Sleep Powder", "\n3. **In a WILD", "Read the fight before choosing: how hard the foe hits, how long you can stay in, what it is immune to. Status and "
     "draining moves are real ways to win, above all against a boss at a low level: Sleep Powder to stop it, Leech Seed + Toxic / Poison Powder to wear it down while you hold on. "
     "Do not repeat a status the foe already has. Self-Destruct and Explosion are never used."),
    ("3. **In a WILD battle you don't need", "\n4. **", "3. **Wild Pokémon you meet on the way are the training: fight them** while the active Pokémon is under the level cap and can win or be switched out. "
     "`flee_battle()` when the team is hurt, the foe is too strong, or the active one is near the cap. You CANNOT flee a TRAINER battle."),
    ("5. Switch when a \"Better matchup", " The \"Party vs", "5. A switch gives the foe a free hit: do it when it wins the fight, saves a Pokémon or shares experience, not just because a type match-up is bad."),
    ("## The Celadon Game Corner", "\n## ", "## The Celadon Game Corner\nOnly when it is needed: a TM sold there (`shop(item='TM24')` …) would decide the next boss and no other move will do. Otherwise do not play.\n"),
)
LEVEL_EDITS = (
    ("## Preparing for a Gym", "\n## Keep the whole team level", """## Preparing for a Gym
- Going in at a LOW level is what the player wants: plan with types, moves and the lead, not with extra levels.
- `heal()`, then go to the Gym and `save_state` before the leader.
- **Inside the gym, `go_to` does nothing: call `challenge_leader()` to fight the Leader.** Then attack with `use_move`.
- If all of the six in the party faint, the code takes the game back to the last checkpoint by itself. Never `load_state`; change the plan (lead, switches, heal, training).
"""),
    ("## Keep the whole team level", "\n**", "## Training\nLevels need not be even. `grind(pokemon='<name>', level=<N>)` trains one Pokémon: it leads, and a stronger teammate finishes the fights it cannot win. "
     "Follow the TRAINING ORDER in THE PLAYER'S RULES.\n"),
)
POST_GAME = """### The game is cleared
You are the Champion, and the player wants the rematch: finish the Team Rocket story on the Sevii Islands (`quest()` names each step), then beat the Elite Four and the Champion again.
The Pokédex, the legendaries and the other side quests are not goals.
"""


def lock(text: str, levels: bool = False) -> str:
    """`text` with the passages above replaced (`levels`: the level advice too). A passage that is not there is left alone."""
    for start, stop, new in EDITS + (LEVEL_EDITS if levels else ()):
        base = text.find("## Play like a Pokémon trainer") if start == "5. **" else 0
        i = text.find(start, max(0, base))
        j = text.find(stop, i + len(start)) if i >= 0 else -1
        if j >= 0:
            text = text[:i] + new + text[j:].removeprefix("\n" if not new else "")
    text = text.replace("for items, levels and Pokédex entries", "for items and moves")
    from knowledge.house_rules import no_pacing
    if no_pacing():
        text = text.replace("`grind(pokemon='<name>', level=<N>)` trains one Pokémon: it leads, and a stronger teammate finishes the fights it cannot win. ",
                            "Put the Pokémon to train in front with `reorder_party(first='<name>')` and travel on: it fights what you meet, a stronger teammate finishes the fights it cannot win. "
                            "Never walk up and down for experience. ")
    if levels:
        text = text.replace("over an unhealed, undersized,\n   under-levelled team just because the route is open — that is how runs die at a gym or on a blackout.", "over an unhealed team.")
        text = text.replace("After a loss you wake up healed at a Pokémon Center with the Exp you earned: do NOT load_state (it throws that Exp away) — train or change strategy, then try again.",
                            "When all of the six in the party faint, the code goes back to the last checkpoint by itself: never load_state — train or change strategy, then try again.")
    return text.replace(" Catch worthwhile wild Pokémon yourself with `catch()` when `grind` hands you one.", "")
