"""Who to train for the next boss (pure): first the ones that can beat that boss's whole team alone, the lowest level that does it first, then the
others by how much of the team they beat AT the level cap, with the evolution and level-up moves they can have by then. The model sees the order, the
Exp. Share follows it, and after a loss the code trains by it (house_rules.train_first)."""
from functools import lru_cache

from game.constants import MOVE_NAMES
from knowledge.data.base_stats import BASE_STATS
from knowledge.data.gym_teams import TRAINER_TEAMS
from knowledge.leafgreen_data import GEN3_CATEGORY, MOVE_TYPE
from knowledge.data.levelup_learnsets import LEVEL_UP
from knowledge.move_semantics import accuracy_of, move_score
from knowledge.data.rom_extra import EVOLUTIONS, SHIP_RIVAL
from knowledge.data.species_data import SPECIES_DATA
from knowledge.stall import FoeState, best

TEAMS = {**TRAINER_TEAMS, **dict(SHIP_RIVAL.values())}
LEAGUE = ("Lorelei", "Bruno", "Agatha", "Lance")
TURNS = 25                                                  # one Pokémon fights no longer than this in the estimate: its PP run out
LOW_ROLL = 0.85                                             # the lowest damage roll
NEAR = 1                                                    # this many levels under the cap counts as trained: go on with the next one


def foes(boss: str, rival: str = "") -> list:
    """The boss's party. For the Champion: the Elite Four too, they are fought in one go."""
    if boss in TEAMS:
        return TEAMS[boss]
    out = [m for n in LEAGUE for m in TRAINER_TEAMS[n]]
    return out + TRAINER_TEAMS.get(rival or "Gary (Charmander)", [])


def form_at(species: int, level: int) -> int:
    """What `species` has become by `level` through levelling alone."""
    for _ in range(3):
        nxt = next((evo for lv, evo in EVOLUTIONS.get(species, ()) if lv and lv <= level), None)
        if nxt is None:
            return species
        species = nxt
    return species


def _stats(species: int, level: int) -> tuple:
    base = BASE_STATS[species][0]                           # HP, Atk, Def, Spe, SpA, SpD
    return (base[0] * 2 * level // 100 + level + 10, *(b * 2 * level // 100 + 5 for b in base[1:]))


def _best_hit(moves, me: int, my_level: int, foe: int, foe_level: int, lands: bool = False) -> float:
    """The share of the foe's HP the best of `moves` takes in one turn, misses averaged in (`lands`: when it hits)."""
    a, d = _stats(me, my_level), _stats(foe, foe_level)
    best = 0.0
    for m in moves:
        power = move_score(m, SPECIES_DATA[me][1], SPECIES_DATA[foe][1], user_level=my_level, foe_level=foe_level) / (accuracy_of(m) / 100 if lands else 1)
        phys = GEN3_CATEGORY.get(MOVE_TYPE.get(m, ""), "Physical") == "Physical"
        best = max(best, (2 * my_level / 5 + 2) * power * (a[1] / d[2] if phys else a[4] / d[5]) / 50 / d[0])
    return best


@lru_cache(maxsize=512)
def score(species: int, moves: tuple, boss: str, level: int) -> float:
    """> 0; higher = better against the whole team. Damage dealt over damage taken, averaged over the foes."""
    me = form_at(species, level)
    if me not in BASE_STATS or me not in SPECIES_DATA:
        return 0.0
    line = {species, me, form_at(species, max(1, level - 8))}
    known = {m for m in moves if m} | {MOVE_NAMES[mv] for sp in line for lv, mv in LEVEL_UP.get(sp, ()) if lv <= level and mv in MOVE_NAMES}
    total, team = 0.0, foes(boss)
    for foe, foe_level, foe_moves in team:
        deal = min(1.0, _best_hit(known, me, level, foe, foe_level))
        take = min(1.0, max(0.08, _best_hit(foe_moves, foe, foe_level, me, level)))
        total += deal / take ** 0.5
    return total / max(1, len(team))


def _knows(species: int, moves: tuple, now: int, level: int) -> set:
    """`moves` and what it learns between level `now` and `level`; no known moves = everything it learns up to `level`."""
    since = now if any(moves) else 0
    return {m for m in moves if m} | {MOVE_NAMES[mv] for sp in {species, form_at(species, level)} for lv, mv in LEVEL_UP.get(sp, ()) if since < lv <= level and mv in MOVE_NAMES}


def hits(me: int, known, level: int, foe: int, foe_level: int, foe_moves) -> tuple:
    """(what our best attack takes of the foe, what its best takes of us, do we move first, its max HP over ours). Careful: the lowest roll for us; the foe rolls highest and never misses."""
    mine, theirs = _stats(me, level), _stats(foe, foe_level)
    return LOW_ROLL * _best_hit(known, me, level, foe, foe_level), _best_hit(foe_moves, foe, foe_level, me, level, lands=True), mine[3] > theirs[3], theirs[0] / mine[0]


@lru_cache(maxsize=4096)
def beaten(members: tuple, boss: str) -> float:
    """How many of the boss's Pokémon `members` ((species, moves, level now, level to fight at), …) beat one after the other, from full HP; a part of the last one
    counts. Each plays the better of attacking and draining (knowledge.stall); the seed and the poison stay on the foe for the next one."""
    team = foes(boss)
    i, foe = 0, FoeState()
    for species, moves, now, level in members:
        me, hp, turns = form_at(species, level), 1.0, TURNS
        if me not in BASE_STATS or me not in SPECIES_DATA:
            continue
        known = _knows(species, moves, now, level)
        while i < len(team) and hp > 0 and turns > 0:
            other, other_level, other_moves = team[i]
            _plan, (hp, foe, used) = best(hp, foe, *hits(me, known, level, other, other_level, other_moves), known, SPECIES_DATA[other][1], turns)
            turns -= used
            if foe.left <= 1e-9:
                i, foe = i + 1, FoeState()
    return float(len(team)) if i == len(team) else i + 1 - foe.left


def _member(p, level: int = 0) -> tuple:
    return p.species_id, tuple(p.move_names or ()), p.level, level or p.level


def win_level(p, boss: str, top: int):
    """The lowest level up to `top` at which `p` beats the boss's whole team alone, or None."""
    return next((lv for lv in range(p.level, top + 1) if beaten((_member(p, lv),), boss) >= len(foes(boss))), None)


def order(party, boss: str, level: int) -> list:
    """The party, best against `boss` first. The League is no fight for one Pokémon: there the matchup score decides."""
    def key(p):
        fit = -score(p.species_id, tuple(p.move_names or ()), boss, level)
        if boss not in TEAMS:
            return (fit,)
        alone = win_level(p, boss, level)
        return (0, alone, fit) if alone else (1, -beaten((_member(p, max(level, p.level)),), boss), fit)
    return sorted(party, key=key)


def best_now(party, boss: str) -> list:
    """The party as it would fight `boss` today: who beats most of the team alone goes first."""
    return sorted(party, key=lambda p: -beaten((_member(p),), boss))


def can_win(party, boss: str) -> bool:
    """Does the healed party beat `boss` at its present levels, by the estimate above?"""
    return beaten(tuple(_member(p) for p in best_now(party, boss)), boss) >= len(foes(boss))


def trainee(ranked, top: int, skip: int = 0):
    """The first in the order that still has room under the cap (`skip` = 1: the one after it), or None."""
    room = [p for p in ranked if p.level < top - NEAR]
    return room[min(skip, len(room) - 1)] if room else None
