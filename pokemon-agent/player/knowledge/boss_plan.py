"""A new plan for every try against a gym leader, made from the battles that were lost to them (pure). The player, 2027-01-01: when everybody strong enough is at the level cap, training changes
little: fight again and again until it is won, each time with a new tactic and with what the last battle taught.

A plan says who takes which of the leader's Pokémon. It is searched with the estimate of knowledge.training_order / stall, corrected by what the battles showed: agent/boss_try.py writes down every
turn (journal: boss_tries). A plan that begins like one that lost is not made again.

In the battle it is worked out anew from the HP that is left (advice, send_in): the plan is kept to unless it has become clearly worse than something else."""
import os
from functools import lru_cache
from types import SimpleNamespace

from game.constants import SPECIES_NAMES
from game.state import can_battle
from knowledge.cap_plan import LEADER_IDS
from knowledge.data.base_stats import BASE_STATS
from knowledge.data.species_data import SPECIES_DATA
from knowledge.leafgreen_data import MOVE_POWER, STATUS_MOVES, SUICIDE_MOVES
from knowledge.stall import FoeState, best
from knowledge.training_order import FIXED_DAMAGE, LEVEL_DAMAGE, foes, hits

KEEP = 12                   # tries that are remembered: none of them is repeated
WIDTH = 40                  # lines of play followed at the same time in the search
TRUST = 0.3                 # HP bars of evidence the estimate is worth: the more was seen, the less it counts
KEEP_PLAN, KEEP_IN = 0.5, 0.25        # so much better (in foes beaten) something else must be before the plan is left, and before a hit is taken for a switch
HEALED = -0.1               # a turn after which the foe has so much more HP: the leader healed it
TURNS = 25
_plan = None                # {"boss", "who": {foe's place: [personality, …]}, "text"}: the plan in force, set by house_rules.block
_key = None                 # what it was made from
_tries: list = []
_live = None                # the leader's battle that is on: {"boss", "foe": place of the one that is out, "left": [share of HP, …], "rows": its turns so far}, set by agent/boss_try.py
_picked: list = [None, None]           # the last answer of pick() and what it was for
LEADERS = {number: name for name, number in LEADER_IDS.items()}


# ── what the battles showed ──────────────────────────────────────────────────────
def tries_of(ltm, boss: str) -> list:
    return [t for t in (getattr(ltm, "data", None) or {}).get("boss_tries") or [] if t.get("boss") == boss]


def moves_of(p) -> tuple:
    pp = list(getattr(p, "pp", None) or [1] * 4)
    return tuple(m for m, q in zip(p.move_names or (), pp) if m and q and m not in SUICIDE_MOVES)


def _hurts(move: str) -> bool:
    return bool(move) and (move in LEVEL_DAMAGE or move in FIXED_DAMAGE or move not in STATUS_MOVES and MOVE_POWER.get(move, 0) > 0)


def _ratio(seen: float, expected: float) -> float:
    return (seen + TRUST) / (expected + TRUST)


def pair(p, place: int, foe: tuple, tries) -> tuple:
    """(deal, take, first, share) of `p` against the leader's Pokémon number `place`, as training_order.hits has it, corrected by the turns these two had against each other."""
    species, level, foe_moves = foe
    known = moves_of(p)
    deal, take, first, share = hits(p.species_id, known, p.level, species, level, foe_moves)
    dealt = due = taken = feared = 0.0
    for who, at, move, gave, got, end in (r for t in tries for r in t.get("rows", ())):
        if who != p.personality or at != place:
            continue
        feared += min(take, got) if end & 1 else take                       # the last hit took what was left: it says nothing against a higher estimate
        taken += max(0.0, got)
        if _hurts(move) and gave > HEALED and not (end & 1 and gave <= 0):     # healed by the leader, or down before its turn: says nothing about the move
            would = hits(p.species_id, (move,), p.level, species, level, foe_moves)[0]
            due += min(would, gave) if end & 2 else would
            dealt += max(0.0, gave)
    return deal * _ratio(dealt, due), take * _ratio(taken, feared), first, share


def heals(tries, place: int) -> float:
    """How many HP bars the leader gave this Pokémon back per battle it was out in."""
    met = [t for t in tries if any(r[1] == place for r in t.get("rows", ()))]
    rows = [r for t in met for r in t["rows"] if r[1] == place]
    hit = [r[3] for r in rows if r[2] and r[3] > 0]
    usual = sum(hit) / len(hit) if hit else 0.0                               # our move of that turn hid a part of it
    return sum(usual - r[3] for r in rows if r[3] <= HEALED) / len(met) if met else 0.0


def opening(attempt: dict) -> tuple:
    """((foe's place, who attacked it first), …) in the order of the battle: what makes a tactic."""
    out: dict = {}
    for who, place, move, *_ in attempt.get("rows", ()):
        if move:
            out.setdefault(place, who)
    return tuple(out.items())


def order_of(tries, count: int) -> list:
    """The places of the leader's Pokémon in the order they come out: as in the last battle, the rest as in the team."""
    seen = list(dict.fromkeys(r[1] for r in tries[-1].get("rows", ()) if r[1] < count)) if tries else []
    return seen + [i for i in range(count) if i not in seen]


# ── the search ───────────────────────────────────────────────────────────────────
@lru_cache(maxsize=20000)
def _fight(hp: float, left: float, seeded: bool, status: str, count: int, odds: tuple, known: tuple, types: tuple) -> tuple:
    plan, (hp, foe, _used) = best(hp, FoeState(left, seeded, status, count), *odds, known, types, TURNS)
    return plan, round(max(0.0, hp), 2), foe


def search(team, enemy, tries=(), left=None, out=None, first=None, banned=()) -> tuple:
    """(value, {foe's place: [personality, …]}) of the best way through. team: party members, by their present HP; enemy: [(species, level, moves), …]; left: {place: share of HP}; out: who is in the
    battle now (anybody else takes a hit on the way in; after a faint the change is free, for a new foe only with BATTLE_STYLE=shift); first: who has to go first; banned: openings that lost.
    value: the foes beaten, a part of the last one counts, then the HP that is left. None = there is no way that is not banned."""
    team = [p for p in team if p.max_hp and p.current_hp > 0 and p.species_id in BASE_STATS and p.species_id in SPECIES_DATA]
    line = [i for i in order_of(tries, len(enemy)) if left is None or left.get(i, 1.0) > 0]
    odds = {(p.personality, i): pair(p, i, enemy[i], tries) for p in team for i in line}
    known = {p.personality: moves_of(p) for p in team}
    bar = {i: (1.0 + heals(tries, i) if left is None else left.get(i, 1.0)) for i in line}
    lost = {frozenset(o) for o in banned if o}
    shift = os.environ.get("BATTLE_STYLE", "shift").strip().lower() != "set"
    nodes = [(0, None, {p.personality: round(p.current_hp / p.max_hp, 2) for p in team}, ())]         # foes beaten, the state of the one that is out, HP, picks
    done = []

    def value(node) -> float:
        beaten, foe, hp, _picks = node
        part = 1 - foe.left / max(1.0, bar[line[beaten]]) if foe is not None and beaten < len(line) else 0.0
        return beaten + max(0.0, part) + 0.1 * sum(hp.values()) / max(1, len(team))
    while nodes:
        grown = []
        for beaten, foe, hp, picks in nodes:
            able = [w for w, h in hp.items() if h > 0]
            if beaten == len(line) or not able:
                done.append((beaten, foe, hp, picks))
                continue
            place = line[beaten]
            for who in able:
                if not picks and first is not None and who != first:
                    continue
                now = picks + ((place, who),)
                if lost and foe is None:
                    opened = {}
                    for at, w in now:
                        opened.setdefault(at, w)
                    if frozenset(opened.items()) in lost:
                        continue
                deal, take, fast, share = odds[who, place]
                front = picks[-1][1] if picks else out                       # down by now: the change is free
                mine = hp[who] - (take if front is not None and who != front and hp.get(front, 0) > 0 and (not picks or not shift) else 0.0)
                state = foe or FoeState(bar[place])
                if mine > 0:
                    _opening, mine, state = _fight(round(mine, 2), round(state.left, 2), state.seeded, state.status, state.count, (round(deal, 3), round(take, 3), fast, round(share, 2)),
                                                   known[who], tuple(SPECIES_DATA[enemy[place][0]][1]))
                down = state.left <= 0.005
                grown.append((beaten + down, None if down else state, {**hp, who: max(0.0, mine) if down else 0.0}, now))          # out of turns counts as beaten: somebody else has to go on
        nodes = sorted(grown, key=value, reverse=True)[:WIDTH]
    if not done:
        return None, {}
    top = max(done, key=value)
    who: dict = {}
    for place, mon in top[3]:
        who.setdefault(place, []).append(mon)
    return value(top), who


# ── the plan in words ────────────────────────────────────────────────────────────
def _name(team, who: int) -> str:
    return next((p.species_name for p in team if p.personality == who), "?")


def _how(p, place: int, foe: tuple, tries=()) -> str:
    """The move, with a status move to open with when that is better."""
    from knowledge.matchup import best_attack
    known, types = moves_of(p), tuple(SPECIES_DATA[foe[0]][1])
    first, _hp, _foe = _fight(1.0, 1.0, False, "", 0, tuple(round(x, 3) if isinstance(x, float) else x for x in pair(p, place, foe, tries)), known, types)
    move = best_attack(SimpleNamespace(species_name=p.species_name, move_names=list(known), pp=[1] * len(known), level=p.level), types, foe[1])[0]
    return ", then ".join([*first, *([move] if move else [])])


def lesson(team, enemy, attempt: dict) -> str:
    """The last battle in one line, foe by foe."""
    bits = []
    for place, (species, _level, _moves) in enumerate(enemy):
        rows = [r for r in attempt.get("rows", ()) if r[1] == place]
        if not rows:
            continue
        did = []
        for who in dict.fromkeys(r[0] for r in rows):
            mine = [r for r in rows if r[0] == who]
            took, end = sum(max(0.0, r[3]) for r in mine), [r[5] for r in mine]
            used = list(dict.fromkeys(r[2] for r in mine if r[2]))
            did.append(_name(team, who) + (f" ({', '.join(used[:2])})" if used else "") + (" beat it" if any(e & 2 for e in end) else f" took {took:.0%}") + (" and fainted" if any(e & 1 for e in end) else ""))
        healed = sum(r[3] <= HEALED for r in rows)
        bits.append(f"{SPECIES_NAMES[species].title()}: {', '.join(did)}" + (f"; healed by the leader {healed}x" if healed else ""))
    return ". ".join(bits)


def make(ltm, team, boss: str) -> dict | None:
    """The plan for the next try against `boss`, and remember it. `team`: the player's six, also those in the PC; they fight healed. None = nothing lost to him yet, or nothing is known."""
    global _plan, _key, _tries
    lost = ((getattr(ltm, "data", None) or {}).get("boss_losses") or {}).get(boss, 0)
    if boss not in LEADER_IDS or not lost:
        _plan = _key = None
        return None
    tries = tries_of(ltm, boss)
    key = (boss, lost, len(tries), tuple(sorted((p.personality, p.species_id, p.level, tuple(p.move_names or ())) for p in team)))
    if key == _key or _live and _plan and _plan["boss"] == boss:              # not in the middle of the battle
        return _plan
    enemy = foes(boss)
    fresh = [SimpleNamespace(personality=p.personality, species_id=p.species_id, species_name=p.species_name, level=p.level, move_names=list(p.move_names or ()), current_hp=1, max_hp=1) for p in team]
    able = strong(fresh, max((p.level for p in fresh), default=0))
    bans = [opening(t) for t in tries]
    value, who = None, {}
    while value is None:
        value, who = search(able, enemy, tries, banned=bans)
        if value is None:
            if not bans:
                break
            bans = bans[1:]                                                    # every way was tried once: the oldest may come again
    _key, _tries = key, tries
    if not who:
        _plan = None
        return None
    by = {p.personality: p for p in able}
    steps = [f"{SPECIES_NAMES[enemy[i][0]].title()}: " + ", then ".join(f"{by[w].species_name} ({_how(by[w], i, enemy[i], tries)})" for w in mons) for i, mons in who.items()]
    sure = "should win" if int(value) >= len(enemy) else f"gets through about {value:.1f} of {len(enemy)}"
    lead = next(iter(who.values()))[0]
    text = f"- PLAN for try {lost + 1} against {boss} (computed from the battles before, never the same twice; you may make your own): {by[lead].species_name} starts. {'. '.join(steps)}. It {sure}."
    if tries:
        text += f"\n- THE LAST TRY: {lesson(team, enemy, tries[-1])}."
    _plan = {"boss": boss, "who": who, "lead": lead, "text": text}
    return _plan


def strong(team, top: int) -> list:
    """Who is of use against the leader (switch_training.strong_from of the highest level); everybody when there are fewer than two."""
    from knowledge.switch_training import strong_from
    able = [p for p in team if p.level >= strong_from(top)]
    return able if len(able) > 1 else list(team)


# ── in the battle ────────────────────────────────────────────────────────────────
def set_live(number: int = 0, foe: int = 0, left=(), rows=()) -> None:
    global _live
    _live = {"boss": LEADERS[number], "foe": foe, "left": list(left), "rows": list(rows)} if number in LEADERS and left else None


def place_of(foe, team):
    """The place of the Pokémon that is out in the leader's team, or None. By species and level: a trainer's Pokémon may all have the same personality. Of two alike: the one that stands, the one
    that was out before."""
    alike = [i for i, f in enumerate(team) if foe is not None and (f.species_id, f.level) == (foe.species_id, foe.level)]
    return max(alike, key=lambda i: (team[i].current_hp > 0, bool(_live) and i == _live["foe"], -i), default=None)


def refresh(foe, team) -> None:
    """Between two looks of the event stream (a faint, the offer of a free switch): what is left of the leader's team now."""
    place = place_of(foe, team)
    if _live and place is not None and len(team) == len(_live["left"]):
        _live.update(foe=place, left=[(foe if i == place else f).current_hp / max(1, f.max_hp) for i, f in enumerate(team)])


def live() -> bool:
    """Is the leader's battle on, and is there a plan for it?"""
    return bool(_live and _plan and _plan["boss"] == _live["boss"])


def pick(party, at: int | None, place: int | None = None, free: bool = False):
    """(slot, kept to the plan?) of who should fight the leader's Pokémon `place` (the one that is out) now; None = no plan is in force. `at`: who is out, None after a faint; `free`: the change costs nothing."""
    from knowledge.house_rules import is_helper
    if not live():
        return None
    place = _live["foe"] if place is None else place
    enemy, left = foes(_live["boss"]), {i: x for i, x in enumerate(_live["left"])}
    able = [p for p in party if can_battle(p) and p.max_hp and not is_helper(p)]
    if not able or len(enemy) != len(left) or left.get(place, 0) <= 0:
        return None
    now = party[at].personality if at is not None and party[at] in able else None
    from knowledge.switch_training import strong_from
    useful = [p for p in able if p.level >= strong_from(max(q.level for q in able))]                 # a weak one comes in only when nobody else stands
    able = [p for p in able if p in useful or p.personality == now]
    state = (_key, place, free, now, tuple(_live["left"]), len(_live["rows"]), tuple((p.personality, p.current_hp, tuple(p.pp or ())) for p in party))
    if _picked[0] != state:
        _picked[:] = state, _pick(party, able, enemy, left, place, now, free)
    return _picked[1]


def _pick(party, able, enemy, left, place, now, free):
    tries = [*_tries, {"rows": _live["rows"]}, {"rows": [[0, place, "", 0, 0, 0]]}]          # what this battle showed counts too; the one that is out comes first
    hit = None if free else now

    def worth(who):
        return search(able, enemy, tries, left, hit, first=who)[0] or 0.0
    planned = next((w for w in _plan["who"].get(place, ()) if any(p.personality == w for p in able)), None)
    if now is not None and now in _plan["who"].get(place, ()):
        planned = now
    value, way = search(able, enemy, tries, left, hit)
    if value is None:
        return None
    choice = way[place][0]
    if now is not None and not free and worth(now) >= value - KEEP_IN:
        choice = now
    if planned is not None and choice != planned and worth(planned) >= value - KEEP_PLAN:
        choice = planned
    return next(i for i, p in enumerate(party) if p.personality == choice), choice == planned


def elsewhere(party, at: int) -> bool:
    """Does the plan want somebody else in front now?"""
    found = pick(party, at)
    return bool(found) and found[0] != at


def _say(party, slot: int, place: int, kept: bool) -> str:
    p, foe = party[slot], foes(_live["boss"])[place]
    return f"{p.species_name} L{p.level} ({_how(p, place, foe, _tries)})" + ("" if kept else " (the plan has changed with the HP that is left)")


def advice(party, me_i: int) -> str:
    """The line for the Pokémon that is out. '' = no plan is in force."""
    found = pick(party, me_i)
    if found is None:
        return ""
    slot, kept = found
    who = SPECIES_NAMES[foes(_live["boss"])[_live["foe"]][0]].title()
    if slot == me_i:
        return f"PLAN: stay in, {_say(party, slot, _live['foe'], True)} takes {who}."
    return f"PLAN: {who} is for switch_pokemon('{slot + 1}') = {_say(party, slot, _live['foe'], kept)}."


def send_in(party, next_up=None) -> str:
    """Who comes in after a faint, or for the foe that comes next (`next_up`: its species; that change is free). '' = no plan is in force."""
    if not live():
        return ""
    enemy = foes(_live["boss"])
    place = _live["foe"] if next_up is None else next((i for i, (s, *_r) in enumerate(enemy) if s == next_up and _live["left"][i:i + 1] and _live["left"][i] > 0), None)
    found = pick(party, None, place, free=True) if place is not None else None
    return f"PLAN for {SPECIES_NAMES[enemy[place][0]].title()}: switch_pokemon('{found[0] + 1}') = {_say(party, found[0], place, found[1])}" if found else ""
