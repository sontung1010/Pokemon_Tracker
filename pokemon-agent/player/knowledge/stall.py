"""Winning a fight by waiting (pure): Leech Seed and poison take a part of the foe's HP every turn while a Pokémon that its moves hardly touch holds on.
Gen III numbers, checked in the game on 2026-12-29 (a L8 Sableye beat Brock's Geodude this way without losing a point): Leech Seed and poison 1/8 of the foe's
max HP a turn, Toxic 1/16, 2/16, 3/16 …; what Leech Seed takes heals whoever stands opposite, also after a switch. A foe that is switched out loses the seed."""
from dataclasses import dataclass, replace

from knowledge.move_semantics import accuracy_of, status_blocked

SEED, TOXIC = "Leech Seed", "Toxic"
POISONS = (TOXIC, "Poison Powder", "Will-O-Wisp")            # one major status at a time; the best first
PART = 1 / 8
WORTH = 0.15                                                 # a plan must be this much better (in HP bars) than plain attacking to be named


@dataclass(frozen=True)
class FoeState:
    left: float = 1.0          # share of its HP
    seeded: bool = False
    status: str = ""           # "" none, "poison" 1/8 a turn (also a burn), "toxic" growing, "other" asleep / paralysed: no poison possible
    count: int = 0             # turns badly poisoned

    @property
    def draining(self) -> bool:
        return self.seeded or self.status in ("poison", "toxic")


def status_of(text: str) -> str:
    """memory_reader.decode_status -> FoeState.status"""
    text = (text or "").lower()
    return "toxic" if "badly" in text else "poison" if "poison" in text or "burn" in text else "" if text in ("", "healthy") else "other"


def openings(known, foe_types, foe: FoeState) -> list:
    """The status moves worth a turn or two first, as plans: () = attack at once."""
    seed = [SEED] if SEED in known and not foe.seeded and not status_blocked(SEED, foe_types) else []
    poison = next((m for m in POISONS if m in known and not status_blocked(m, foe_types)), "") if not foe.status else ""
    return [(), *([(SEED,)] if seed else []), *([(poison,)] if poison else []), *([(SEED, poison), (poison, SEED)] if seed and poison else [])]


def _tries(move: str) -> int:
    return 1 if accuracy_of(move) >= 85 else 2               # careful: a move that often misses is counted twice


def play(hp: float, foe: FoeState, deal: float, take: float, first: bool, share: float, plan=(), turns: int = 25) -> tuple:
    """(own HP left, FoeState, turns used) after `plan`, then attacks that take `deal` of the foe's HP a turn (0 = just wait). `take` = what the foe's best move takes
    of ours, `share` = its max HP over ours: Leech Seed heals by that."""
    todo, used = [(m, i + 1 == _tries(m)) for m in plan for i in range(_tries(m))], 0

    def act(foe):
        if not todo:
            return replace(foe, left=foe.left - deal)
        move, lands = todo.pop(0)
        if not lands:
            return foe
        return replace(foe, seeded=True) if move == SEED else replace(foe, status="toxic" if move == TOXIC else "poison", count=0)
    while foe.left > 0 and hp > 0 and used < turns:
        used += 1
        if first:
            foe = act(foe)
        if foe.left > 0:
            hp -= take
            if not first and hp > 0:
                foe = act(foe)
        if foe.seeded and foe.left > 0 and hp > 0:
            drained = min(PART, foe.left)
            hp, foe = min(1.0, hp + drained * share), replace(foe, left=foe.left - drained)
        if foe.status in ("poison", "toxic") and foe.left > 0:
            n = foe.count + 1
            foe = replace(foe, left=foe.left - (PART if foe.status == "poison" else min(n, 15) / 16), count=n)
    return hp, foe, used


def value(result: tuple) -> float:
    """> 0 = the foe is down (more HP left is better, then fewer turns), < 0 = it is not (and how much it has left)."""
    hp, foe, used = result
    return 1 + max(0.0, hp) - used / 100 if foe.left <= 1e-9 else -foe.left


def best(hp, foe, deal, take, first, share, known, foe_types, turns=25) -> tuple:
    """(plan, its result): the plan that ends best; attacking at once wins a tie."""
    done = [(p, play(hp, foe, deal, take, first, share, p, turns)) for p in openings(known, foe_types, foe)]
    return max(done, key=lambda d: (round(value(d[1]), 6), -len(d[0])))


def advice(foe_name, hp, foe, deal, take, first, share, usable, foe_types, holder: str = "", holder_take: float = 1.0) -> str:
    """The battle line ('' = attacking is as good). `usable` = moves with PP; `holder` = the teammate the foe hurts least."""
    plan, result = best(hp, foe, deal, take, first, share, usable, foe_types)
    swap = ""
    if holder and holder_take < take / 2:
        swap = f" The foe's best hit takes about {take:.0%} of you, only {holder_take:.0%} of {holder}: once the foe is " + \
               f"drained, switch_pokemon('{holder}') and hold there; the drain goes on and Leech Seed heals the one in front."
    if plan and (foe.draining or value(result) - value(play(hp, foe, deal, take, first, share)) >= WORTH):      # begun: finish it
        end = f"the foe is down in about {result[2]} turns" if value(result) > 0 else "it wears the foe down for the next one"
        return (f"STALL PLAN: {', then '.join(plan)}, then hold on (attack, or any move when no attack is left): {end}. Now: use_move('{plan[0]}')." + swap)
    waiting = play(hp, foe, 0.0, take, first, share)
    if foe.draining and not plan and deal < foe.left and (value(waiting) > 0 or swap):
        return (f"HOLD ON: {foe_name} loses HP every turn by itself" + (f"; waiting alone beats it in about {waiting[2]} turns" if value(waiting) > 0 else "")
                + ". Attack if you can, else use any move. Do not repeat a status it already has." + swap)
    return ""
