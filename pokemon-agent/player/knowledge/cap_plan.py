"""Staying under the level cap (pure): what a win would add, when to stop collecting experience, and which tiles a trainer watches."""
from knowledge.growth import exp_for_level, level_from_exp
from knowledge.data.growth_data import GROWTH_RATE
from knowledge.data.rom_extra import EXP_YIELD
from knowledge.training_order import NEAR

LEADER_IDS = {"Giovanni": 350, "Brock": 414, "Misty": 415, "Lt. Surge": 416, "Erika": 417, "Koga": 418, "Blaine": 419, "Sabrina": 420}
CHAMPION_IDS = (438, 439, 440, 739, 740, 741)
TRAINER_FLAG_START = 0x500
SHIP_RIVAL_MAP, SHIP_RIVAL_TILES = (1, 6), ((30, 6), (31, 6), (32, 6))          # S.S. Anne 2F: stepping there brings the rival (coord events in the ROM)
_FACING = {7: ((0, -1),), 8: ((0, 1),), 9: ((-1, 0),), 10: ((1, 0),)}          # MOVEMENT_TYPE_FACE_UP / DOWN / LEFT / RIGHT
_ALL_WAYS = ((0, -1), (0, 1), (-1, 0), (1, 0))


def exp_gain(foe_species: int, foe_level: int, sharers: int = 1) -> int:
    """Experience each of `sharers` Pokémon gets for beating one trainer's Pokémon."""
    return EXP_YIELD.get(foe_species, 100) * foe_level // 7 // max(1, sharers) * 3 // 2


def over_after(species: int, exp: int, gain: int, top: int) -> bool:
    return level_from_exp(species, exp + gain) > top


def room(species: int, exp: int, top: int) -> int:
    """How much experience still fits before it goes over the cap."""
    return exp_for_level(GROWTH_RATE.get(species, 0), min(100, top + 1)) - 1 - exp


def share(top: int) -> int:
    """What a shared win over an ordinary Pokémon around the cap brings: with less room than that nobody goes along to finish fights."""
    return exp_gain(0, top, 2)


def rests(species: int, exp: int, foes, top: int) -> bool:
    """Would beating one of `foes` ((species, level), …) alone take it over the cap? Alone, although a fight is mostly shared: who is out when a foe falls has a share in the next one too."""
    return any(over_after(species, exp, exp_gain(s, lv), top) for s, lv in foes)


def near(level: int, top: int) -> bool:
    return level >= top - NEAR


def gym_run(levels, top: int) -> bool:
    """Is it time to go straight to the boss, round the trainers? Somebody is at the cap, or two are close to it."""
    return any(lv >= top for lv in levels) or sum(near(lv, top) for lv in levels) >= 2


def sight_tiles(trainers, passable) -> set:
    """The tiles on which a trainer who still wants to fight would see the player. `trainers`: (x, y, movement type, range); one that turns or walks is
    taken to look every way. `passable(x, y)`: a wall ends the view."""
    out = set()
    for x, y, movement, reach in trainers:
        for dx, dy in _FACING.get(movement, _ALL_WAYS):
            for i in range(1, reach + 1):
                tile = (x + dx * i, y + dy * i)
                if not passable(*tile):
                    break
                out.add(tile)
    return out
