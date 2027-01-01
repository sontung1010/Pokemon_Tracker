"""What a battle against a gym leader showed, turn by turn, for the plan of the next one (knowledge/boss_plan.py). The event stream calls it: watch() whenever the game waits for a move, close()
when the battle is over. A row is [who of ours, place of the foe in the leader's team, the move, HP share it took, HP share we lost, 1 = ours fainted + 2 = the foe fainted]."""
from game.constants import Addr
from game.memory_reader import active_slot
from knowledge import boss_plan


def _now(reader) -> dict | None:
    party, team, foe = reader.read_party(), reader.read_enemy_party(), reader.read_enemy_lead()
    at = active_slot(reader, party)
    place = boss_plan.place_of(foe, team)
    if at is None or place is None:
        return None
    left = [f.current_hp / f.max_hp if f.max_hp else 0.0 for f in team]
    left[place] = foe.current_hp / foe.max_hp if foe.max_hp else 0.0          # the party block of the one that is out is stale
    return {"who": party[at].personality, "foe": place, "hp": {p.personality: p.current_hp / p.max_hp for p in party if p.max_hp}, "left": left}


def _row(before: dict, now: dict, moves: list):
    who, foe = before["who"], before["foe"]
    fell = before["hp"].get(who, 0) > 0 >= now["hp"].get(who, 0)
    if not moves and not fell:                               # a switch costs the newcomer a hit. (Down before its own turn: no move, but it is the one that was hit.)
        if now["who"] == who or before["hp"].get(who, 0) <= 0:
            return None
        who = now["who"]
    gave = before["left"][foe] - now["left"][foe] if moves else 0.0
    got = before["hp"].get(who, 0.0) - now["hp"].get(who, 0.0)
    end = (now["hp"].get(who, 0.0) <= 0) + 2 * (now["left"][foe] <= 0)
    return [who, foe, moves[-1] if moves else "", round(gave, 2), round(got, 2), end] if moves or got > 0 else None


def _add(cur: dict, now: dict) -> None:
    """Book what happened since the last look."""
    log = cur.setdefault("boss", {"rows": [], "seen": 0, "last": None})
    moves = cur["moves"][log["seen"]:]
    if log["last"] is not None and (row := _row(log["last"], now, moves)):
        log["rows"].append(row)
    log.update(seen=len(cur["moves"]), last=now)


def watch(reader, cur: dict) -> None:
    """The game waits for our move in the battle `cur` (agent.events)."""
    number = reader.client.read16(Addr.TRAINER_OPPONENT) if cur.get("trainer") else 0
    if number not in boss_plan.LEADERS:
        return
    now = _now(reader)
    if now is None:
        return
    _add(cur, now)
    boss_plan.set_live(number, now["foe"], now["left"], cur["boss"]["rows"])
    cur["boss"]["number"] = number


def close(reader, cur: dict, lost: bool) -> dict | None:
    """The battle is over: {"boss", "rows"}, or None when it was not a leader's."""
    boss_plan.set_live()
    log = cur.get("boss")
    if not log or log["last"] is None:
        return None
    last, hp = log["last"], {p.personality: p.current_hp / p.max_hp for p in reader.read_party() if p.max_hp}
    if lost and last["hp"].get(last["who"], 0) > 0:
        if hp.get(last["who"], 1) > 0:                       # already healed at a Pokémon Center
            hp = {**hp, last["who"]: 0.0}
        left = list(last["left"])
        try:
            foe = reader.read_enemy_lead()
            if foe and foe.max_hp:
                left[last["foe"]] = min(left[last["foe"]], foe.current_hp / foe.max_hp)
        except Exception:
            pass
        _add(cur, {"who": last["who"], "foe": last["foe"], "hp": hp, "left": left})
    return {"boss": boss_plan.LEADERS[log["number"]], "rows": log["rows"]}


def keep(ltm, attempt: dict | None, boss: str) -> None:
    """Into the journal: a lost battle against the boss that is next. Those against the ones before are forgotten."""
    if attempt and attempt["boss"] == boss and attempt["rows"]:
        ltm.data["boss_tries"] = [*boss_plan.tries_of(ltm, boss), attempt][-boss_plan.KEEP:]
