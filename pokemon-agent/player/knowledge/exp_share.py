"""On the way to the Exp. Share (pure): Oak's aide on Route 15 gives it for 50 species, and whoever holds it gains half of every fight without being in it. The player wants it as early as
possible (2026-12-31): so a locked team goes and looks for new species too, the nearest place with the most of them first (quest('hunt new'))."""
from knowledge.data.hunt_spots import HUNT_SPOTS
from knowledge.hunt import GONE, SAFARI
from knowledge.held_items import EXP_SHARE

COMMON = 10                # percent of a map's encounters: rarer ones are taken when they turn up, not looked for
METHOD = "grass"           # tall grass and cave floors: no rod, no Surf needed


def held(party) -> bool:
    return any(getattr(p, "held_item", 0) == EXP_SHARE for p in party)


def new_places(owned, best_level: int, shut=()) -> dict:
    """{map: [(percent, species, spot), …] most common first} of the species not in `owned`, where the team's best Pokémon is not outgrown."""
    out: dict = {}
    for sid, spots in HUNT_SPOTS.items():
        for spot in spots if sid not in owned else ():
            mp = (spot[0], spot[1])
            if spot[2] == METHOD and spot[5] >= COMMON and spot[4] <= best_level and mp not in GONE and mp not in SAFARI and mp not in shut:
                out.setdefault(mp, []).append((spot[5], sid, spot))
    return {mp: sorted(rows, reverse=True) for mp, rows in out.items()}


def nearest(places: dict, distance):
    """(map, its rows): few steps to it and many encounters that are new; None = nowhere. `distance(map)`: maps on the way, None = no way there now."""
    best = None
    for mp, rows in places.items():
        steps = distance(mp)
        if steps is None:
            continue
        key = (steps + 100 / min(100, sum(r[0] for r in rows)), mp)
        if best is None or key < best[0]:
            best = key, mp, rows
    return best and best[1:]
