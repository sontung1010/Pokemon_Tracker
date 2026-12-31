"""The story's boss fights that are not Gym Leaders or the League — the rival at Silph Co. and Giovanni (Hideout and Silph Co.) (pure data, from the pokefirered decomp parties).

A fight with one of these used to start with whoever `travel_lead` had in front: the LOWEST-level Pokémon within 12 levels of the top, so an L26 Beedrill met the rival's L37 Pidgeot
(two of six watched Silph Co. fights ended on turn 1). `agent.skills.overworld._set_story_boss_lead` puts the best matchup in front before the trigger tile instead.

STAGES (below) are the places these fights happen in, with the rivals' other ones: the player wants the whole team there, as before a gym leader (2026-12-31: three of the six met the rival in
Pokémon Tower while the three strongest waited in the PC at the level cap)."""
from dataclasses import dataclass

# boss -> {the starter the RIVAL carries (it is the one that beats yours) or '' for a fixed team: [(species name, level)]}
BOSS_TEAMS: dict[str, dict[str, list[tuple[str, int]]]] = {
    "rival_silph": {
        "charmander": [("Pidgeot", 37), ("Exeggcute", 38), ("Gyarados", 35), ("Alakazam", 35), ("Charizard", 40)],
        "squirtle": [("Pidgeot", 37), ("Growlithe", 38), ("Exeggcute", 35), ("Alakazam", 35), ("Blastoise", 40)],
        "bulbasaur": [("Pidgeot", 37), ("Gyarados", 38), ("Growlithe", 35), ("Alakazam", 35), ("Venusaur", 40)],
    },
    "giovanni_hideout": {"": [("Onix", 25), ("Rhyhorn", 24), ("Kangaskhan", 29)]},
    "giovanni_silph": {"": [("Nidorino", 37), ("Kangaskhan", 35), ("Rhyhorn", 37), ("Nidoqueen", 41)]},
}

# the rival picks the starter that beats yours
RIVAL_OF = {"bulbasaur": "charmander", "charmander": "squirtle", "squirtle": "bulbasaur"}


def boss_team(boss: str, player_starter: str = "") -> list[tuple[str, int]]:
    """The boss's party [(species name, level)]; for a rival with a starter we cannot place, every starter's Pokémon at once (a blend is better than nothing). [] for an unknown boss."""
    variants = BOSS_TEAMS.get(boss)
    if not variants:
        return []
    if "" in variants:
        return list(variants[""])
    mine = str(player_starter or "").strip().lower()
    if RIVAL_OF.get(mine) in variants:
        return list(variants[RIVAL_OF[mine]])
    seen: dict[str, tuple[str, int]] = {}
    for team in variants.values():
        for name, lvl in team:
            seen.setdefault(name, (name, lvl))
    return list(seen.values())


@dataclass(frozen=True)
class Stage:
    """A place of the story with a boss in it. `foes`: his trainer numbers, one is enough (a rival has one per starter); all of `also` too, where a second boss stands."""
    key: str
    beat: str                  # its beat in knowledge.story_beats
    place: str
    who: str
    maps: frozenset
    foes: tuple
    also: tuple = ()
    door: tuple = ()           # the town in front of it: whoever starts against the boss is chosen there, where he steps in by himself


STAGES = (
    Stage("bridge", "ss_ticket", "Route 24", "your rival", frozenset({(3, 43), (3, 44), (30, 0)}), (332, 333, 334), door=(3, 3)),
    Stage("ship", "cut", "the S.S. Anne's Captain", "your rival", frozenset({(1, 11)}), (426, 427, 428)),
    Stage("hideout", "rocket_hideout", "the Rocket Hideout", "Giovanni", frozenset((1, i) for i in range(42, 47)), (348,)),
    Stage("tower", "pokemon_tower", "Pokémon Tower", "your rival", frozenset((1, i) for i in range(88, 95)), (429, 430, 431), door=(3, 4)),
    Stage("silph", "silph_co", "Silph Co.", "your rival and Giovanni", frozenset((1, i) for i in range(47, 59)), (432, 433, 434), also=(349,)),
    Stage("route22", "victory_road", "Route 22 on the way to the League", "your rival", frozenset({(3, 42)}), (435, 436, 437), door=(3, 1)),
)
BY_KEY = {s.key: s for s in STAGES}


def beaten(stage: Stage, won) -> bool:
    """`won(trainer number) -> bool`"""
    return any(won(t) for t in stage.foes) and all(won(t) for t in stage.also)


def stage_at(map_key) -> Stage | None:
    return next((s for s in STAGES if tuple(map_key or ())[:2] in s.maps), None)


def _before(beat: str) -> set:
    """Every beat of the story that has to be done before `beat`, itself included."""
    from knowledge.story_beats import BY_KEY as BEATS
    out, todo = set(), [beat]
    while todo:
        k = todo.pop()
        if k not in out and k in BEATS:
            out.add(k)
            todo += BEATS[k].needs
    return out


def way_to(beat: str) -> list:
    """The beats before `beat` and itself, in the order of the story."""
    from knowledge.story_beats import BEATS
    before = _before(beat)
    return [b.key for b in BEATS if b.key in before]


def gym_beat(leader: str) -> str:
    """The story beat of the next boss: his gym, or the League."""
    from knowledge.leafgreen_data import GYMS
    return next((g["leader"].split()[-1].lower() for g in GYMS if g["leader"] == leader), "elite_four")


def needed_for(stage: Stage, leader: str) -> bool:
    """Does the way to the next boss lead through this place? Then it can not wait until he is beaten."""
    return stage.beat in _before(gym_beat(leader))


def later(leader: str) -> list:
    """The places that can wait until after `leader`."""
    return [s for s in STAGES if not needed_for(s, leader)]
