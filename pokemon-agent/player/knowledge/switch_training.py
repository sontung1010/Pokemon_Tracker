"""Switch training (pure): the weak one leads, a strong one comes in on the first turn and finishes the fight, and both get half of the experience (the player, 2026-12-31: Goldeen L13 and
Sandshrew L7 had stayed behind while one Pokémon after the other went to the cap).

Weak = a pupil: under STRONG of the level cap, with somebody GAP levels above it who can finish. The switch comes before the foe's move, so the strong one takes the hit and the pupil is safe.
Among the pupils the training order decides. Somebody at the cap may finish too, while a share of the experience still fits under the cap (cap_plan.room)."""
from game.state import can_battle
from knowledge import cap_plan
from knowledge.house_rules import is_helper, rests

STRONG = 0.8               # of the level cap: from here on it trains by itself
GAP = 5                    # so many levels a finisher stands above the pupil
FIT = 0.4                  # share of HP a finisher needs
ALONE = 0.5                # a pupil that would win with this share of its HP left fights by itself: all of the experience
SAFE = 0.15                # and a finisher should have this much left


def strong_from(top: int) -> int:
    return max(2, round(top * STRONG))


def fit(p) -> bool:
    return bool(p.max_hp) and can_battle(p) and p.current_hp / p.max_hp >= FIT and not is_helper(p) and not rests(p)


def finishers(party, pupil) -> list:
    return [p for p in party if p is not pupil and p.level >= pupil.level + GAP and fit(p)]


def pupils(party, ranked, top: int) -> list:
    """Who is to be put in front, the first in the training order first; [] = nobody is that far behind, or nobody can finish for it. A pupil needs no HP to speak of: it is switched out."""
    return [p for p in ranked if p.level < strong_from(top) and can_battle(p) and not is_helper(p) and finishers(party, p)]


def needs_escort(party, top: int) -> bool:
    """Is nobody under the cap strong enough to finish the pupils' fights? Then one at the cap stays with them."""
    main = [p for p in party if not is_helper(p)]
    return any(p.level < strong_from(top) for p in main) and not any(strong_from(top) <= p.level < top for p in main)


def escort(full, exp_of, top: int, now=None):
    """Who of `full` (at the cap) goes along: the one with the most room for experience, or `now` as long as it has some; None = nobody has any left."""
    room = {p.personality: cap_plan.room(p.species_id, exp_of(p), top) for p in full}
    able = [p for p in full if room[p.personality] >= cap_plan.share(top)]
    if now is not None and now in able:
        return now
    return max(able, key=lambda p: room[p.personality], default=None)


def plan(party, me_i: int, foe, top: int, wild: bool, new: bool = False) -> tuple:
    """While a pupil is out against `foe` (a matchup.Foe): ('stay' | 'switch' | 'flee' | '', the slot to switch to, the text for the model). '' = it is no pupil, or nothing is known of the foe.
    `new`: a species that is to be caught, so nobody finishes it; the strong one only takes the hits while the balls fly."""
    from knowledge.matchup import _duel, best_attack, label
    me = party[me_i]
    if not foe.types or not foe.level or not any(foe.moves) or is_helper(me) or me.level >= strong_from(top):
        return "", None, ""
    if best_attack(me, foe.types, foe.level, foe.ability)[0] and _duel(me, foe)[1] >= ALONE:
        if new:
            return "", None, ""
        return "stay", None, f"TRAINING (computed): {label(me)} beats this one by itself: stay in, it gets all of the experience."
    team = [(_duel(p, foe, walks_in=True), i, p) for i, p in enumerate(party) if any(p is q for q in finishers(party, me)) and best_attack(p, foe.types, foe.level, foe.ability)[0]]
    if team:
        (_part, left), i, p = max(team, key=lambda t: (t[0], -t[1]))
        if left >= SAFE and new:
            return ("switch", i, f"NEW SPECIES (computed): switch_pokemon('{i + 1}') first. {label(me)} L{me.level} would be beaten while you throw, {label(p)} L{p.level} can take it. "
                    "Then weaken the wild one and catch() it.")
        if left >= SAFE:
            return ("switch", i, f"SWITCH TRAINING (computed): switch_pokemon('{i + 1}') NOW, in the first turn. {label(p)} L{p.level} finishes this fight with about {left:.0%} HP left, "
                    f"and {label(me)} L{me.level} gets half of the experience without a scratch.")
    if wild:
        return "flee", None, f"TOO STRONG (computed): {label(me)} L{me.level} would lose, and nobody can finish it safely: flee_battle()."
    return "", None, ""


def bad_entry(party, target_i: int, now_i: int | None, foe) -> str:
    """Why party[target_i] should not be SENT INTO this fight ('' = fine): it would be beaten without doing much, and somebody else does clearly better."""
    from knowledge.matchup import _duel, best_attack, label
    if not foe.types or not foe.level or not any(foe.moves):
        return ""

    def does(i, p) -> tuple:
        return _duel(p, foe, walks_in=i != now_i) if best_attack(p, foe.types, foe.level, foe.ability)[0] else (0.0, 0.0)
    mon = party[target_i]
    part, left = does(target_i, mon)
    if left > 0 or part >= 0.5:
        return ""
    rest = [(does(i, p), i, p) for i, p in enumerate(party) if i != target_i and can_battle(p) and not is_helper(p) and not rests(p)]
    if not rest:
        return ""
    (best, _left), i, p = max(rest, key=lambda t: (t[0], -t[1]))
    if best < part + 0.3:
        return ""
    who = f"{label(p)} L{p.level}"
    return (f"{label(mon)} L{mon.level} would faint against {foe.name.title()} L{foe.level} and take about {part:.0%} of its HP. "
            + (f"Stay in with {who}: use_move." if i == now_i else f"Better: switch_pokemon('{i + 1}') = {who}.") + " (Asked again, the switch is made.)")
