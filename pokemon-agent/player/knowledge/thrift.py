"""How a locked team spends its money (pure). The player's rule: healing, Revives and Full Heals first, a few balls of the best kind only,
Repels and Escape Ropes for the trips that need them, TMs with the rest."""
from knowledge import house_rules

ULTRA, GREAT, POKE = 2, 3, 4
ESCAPE_ROPE, DIG = 85, 91
REPELS = (83, 84, 86)                                     # Super, Max, Repel: cheapest per step first
ULTRA_ENOUGH = 5                                          # from this many Ultra Balls on, the weaker ones are sold


def ball_par():
    """How many balls to carry: None = the original policy, 0 = nothing left to catch."""
    if not house_rules.team_locked():
        return None
    return min(10, max(0, house_rules.DEX_GOAL - house_rules._caught)) if house_rules.dex_catch() else 0


def extras(bag, badges: int, sold, knows_dig: bool) -> list:
    """[(item id, how many to carry)] beyond the original policy, for what this mart sells."""
    if not house_rules.swaps_locked():
        return []
    out = []
    if ESCAPE_ROPE in sold and not knows_dig:
        out.append((ESCAPE_ROPE, 1 if badges < 4 else 2))
    repel = next((r for r in REPELS if r in sold), None)
    if repel and badges >= 1 and sum(bag.get(r, 0) for r in REPELS) < 2:
        out.append((repel, bag.get(repel, 0) + 2 - sum(bag.get(r, 0) for r in REPELS)))
    return out


def old_balls(bag) -> list:
    """[(item id, count)] of the balls to sell now that Ultra Balls do the job better."""
    if not house_rules.swaps_locked() or bag.get(ULTRA, 0) < ULTRA_ENOUGH:
        return []
    return [(b, bag[b]) for b in (GREAT, POKE) if bag.get(b, 0) > 0]
