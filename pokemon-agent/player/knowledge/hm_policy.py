"""The player's rule on HM moves (pure). The main six learn only good ones that fit their stats; an HM helper from the PC learns the rest."""
from game.constants import SPECIES_NAMES
from knowledge import house_rules
from knowledge.data.base_stats import BASE_STATS
from knowledge.leafgreen_data import GEN3_CATEGORY, MOVE_TYPE
from knowledge.tmhm import HM_MOVES, ITEM_HM01
from knowledge.data.tmhm_learnsets import can_learn
from knowledge.training_order import form_at

GOOD = ("Surf", "Fly", "Waterfall", "Dive")               # 1: fine when the stats fit
LAST_RESORT = ("Strength", "Rock Climb")                  # 2: only when no helper can do it
HELPER_ONLY = ("Cut", "Flash", "Rock Smash", "Whirlpool", "Defog")       # 3: never on the main six
WEAKER_THAN_SURF = ("Waterfall", "Dive")                  # the same type, so in Gen III the same stat, with less power
CUT_GYMS = {(9, 6), (10, 16)}                             # Vermilion's and Celadon's gyms stand behind a Cut tree: the helper may have to come in


def learns(species: int, move: str) -> bool:
    return move in HM_MOVES and can_learn(species, ITEM_HM01 + HM_MOVES.index(move))


def fits(species: int, move: str) -> bool:
    """Does the move use the better attacking stat of the line's last form? (Gen III: the TYPE decides physical or special.)"""
    base = BASE_STATS.get(form_at(species, 100), BASE_STATS.get(species))
    if not base:
        return True
    atk, spa = base[0][1], base[0][4]
    mine, other = (atk, spa) if GEN3_CATEGORY.get(MOVE_TYPE.get(move, "NOR")) == "Physical" else (spa, atk)
    return mine >= 0.9 * other


def refusal(move: str, mon, helper_ready: bool) -> str:
    """Why this member of the main six should not learn `move` ('' = it may). `helper_ready`: a helper that can learn it is at hand."""
    who = mon.species_name
    if move in HELPER_ONLY:
        return f"The player's rule: {move} is never taught to the main team ({who})."
    if move in LAST_RESORT and helper_ready:
        return f"The player's rule: {move} goes to an HM helper, not to {who}."
    if move in WEAKER_THAN_SURF:
        return f"{move} uses the same stat as Surf and is weaker: {who} should have Surf, a helper takes {move}."
    if move in GOOD and not fits(mon.species_id, move):
        return f"{move} does not fit {who}'s stats (it attacks with its weaker stat)."
    return ""


def coverage(species: int) -> list:
    return [m for m in HM_MOVES if learns(species, m)]


def best_helper(boxed, move: str):
    """The boxed Pokémon (dicts of read_boxes) to use as the helper for `move`: the one that knows it already, else the one that covers the most HM moves the main team must not learn."""
    able = [m for m in boxed if learns(m["species_id"], move)]
    return max(able, key=lambda m: (move in (m.get("move_names") or []), sum(h in HELPER_ONLY + LAST_RESORT for h in coverage(m["species_id"])), -m.get("level", 0)), default=None)


def where_to_catch(move: str, limit: int = 3) -> str:
    """'Nidoran-F (Route3), …': easy wild Pokémon that learn `move`, the widest coverage first."""
    from knowledge.data.wild_locations import MAP_LABELS, WILD_LOCATIONS
    rows = []
    for sid, spots in WILD_LOCATIONS.items():
        grass = [(lo, MAP_LABELS.get((b, m), "")) for b, m, how, lo, _hi in spots if how == "grass" and lo <= 12]
        if learns(sid, move) and grass:
            lo, label = min(grass)
            rows.append((-sum(h in HELPER_ONLY + LAST_RESORT for h in coverage(sid)), lo, f"{SPECIES_NAMES.get(sid, sid)} ({label})"))
    return ", ".join(r[2] for r in sorted(rows)[:limit])


def leaver(party, ranked, rooted=(), keep_moves=("Surf", "Fly", "Waterfall")):
    """The main member that makes room: the last one in the training order that carries no HM move we travel with. `rooted`: personalities that must stay
    (0 EXP: the PC works the level out again from the EXP, and a level 1 Pokémon with none comes back as level 0). None when nobody may go."""
    order = [p for p in ranked or party if not house_rules.is_helper(p) and p.personality not in rooted]
    free = [p for p in order if not set(keep_moves) & set(p.move_names or [])]
    return (free or order or [None])[-1]
