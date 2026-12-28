"""Who to train for the next boss (pure): the six ranked by how well each would do against that boss's team AT the level cap,
with the evolution and level-up moves it can have by then. A suggestion for the model, and the order the Exp. Share follows."""
from functools import lru_cache

from game.constants import MOVE_NAMES
from knowledge.data.base_stats import BASE_STATS
from knowledge.data.gym_teams import TRAINER_TEAMS
from knowledge.leafgreen_data import GEN3_CATEGORY, MOVE_TYPE
from knowledge.data.levelup_learnsets import LEVEL_UP
from knowledge.move_semantics import move_score
from knowledge.data.rom_extra import EVOLUTIONS
from knowledge.data.species_data import SPECIES_DATA

LEAGUE = ("Lorelei", "Bruno", "Agatha", "Lance")
NEAR = 1                                                    # this many levels under the cap counts as trained: go on with the next one


def foes(boss: str, rival: str = "") -> list:
    """The boss's party. For the Champion: the Elite Four too, they are fought in one go."""
    if boss in TRAINER_TEAMS:
        return TRAINER_TEAMS[boss]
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


def _best_hit(moves, me: int, my_level: int, foe: int, foe_level: int) -> float:
    """The share of the foe's HP the best of `moves` takes in one turn."""
    a, d = _stats(me, my_level), _stats(foe, foe_level)
    best = 0.0
    for m in moves:
        power = move_score(m, SPECIES_DATA[me][1], SPECIES_DATA[foe][1], user_level=my_level, foe_level=foe_level)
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


def order(party, boss: str, level: int) -> list:
    """The party, best against `boss` first."""
    return sorted(party, key=lambda p: -score(p.species_id, tuple(p.move_names or ()), boss, level))


def trainee(ranked, top: int, skip: int = 0):
    """The first in the order that still has room under the cap (`skip` = 1: the one after it), or None."""
    room = [p for p in ranked if p.level < top - NEAR]
    return room[min(skip, len(room) - 1)] if room else None
