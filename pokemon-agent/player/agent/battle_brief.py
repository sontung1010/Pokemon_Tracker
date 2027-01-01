"""What the Pokémon that is out can do, told again whenever that changes in the middle of a step.

The observation lists the moves once, at the start of a step. A switch, a faint or a battle that begins between two tool calls puts another Pokémon in front, and the
model then made its moves up from what it knows of the species: 13 of the 168 use_move calls in the logs up to 2026-12-29 (Dark Pulse, Flash … for Sableye), most
of them right after switch_pokemon."""
from types import SimpleNamespace

from game.constants import Addr
from game.memory_reader import active_slot
from game.state import GameContext, can_battle, shown_name
from knowledge import boss_plan


def _moves(names, pp) -> str:
    return ", ".join(f"{m} (PP {q})" for m, q in zip(names, pp) if m)


def wanted(reader, foe) -> bool:
    """Is this wild Pokémon a species that is still to be caught for the aides' gifts, with a ball at hand?"""
    from knowledge.house_rules import dex_catch, team_locked
    from agent.observation import BALL_IDS
    try:
        return team_locked() and dex_catch() and reader.read_dex_owned(foe.species_id) is False and any(reader.read_bag().get(b) for b in BALL_IDS)
    except Exception:
        return False


def brief(reader, told, catching=lambda: False) -> tuple:
    """(text to add to a tool result, what the model knows now). `told` = the second value of the last call (None: nothing yet). Never raises."""
    try:
        return _brief(reader, told, catching)
    except Exception:
        return "", told


def _brief(reader, told, catching) -> tuple:
    if reader.detect_context() != GameContext.IN_BATTLE or reader.client.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_SAFARI:
        return "", None if reader.detect_context() == GameContext.OVERWORLD else told
    from agent.events import _battle_settled
    party = reader.read_party()
    if not _battle_settled(reader):                        # the intro: the battle data are still those of the last battle, but the first healthy Pokémon goes out
        first = next((p for p in party if can_battle(p)), None)
        if told is not None or first is None:
            return "", told
        return f"\nYour lead {first.species_name} knows only: {_moves(first.move_names, first.pp)}.", ("lead", first.personality)
    from agent.observation import _stall_line
    from knowledge.battle import battle_summary
    from knowledge.leafgreen_data import POKEMON_TYPES
    at, foe = active_slot(reader, party), reader.read_enemy_lead()
    _ids, names, pp, disabled, turns = reader.read_active_battle_usable_pp()
    if at is None or foe is None or not any(names):
        return "", told
    me = party[at]
    now = (me.personality, foe.personality, foe.species_id, tuple(names))
    if now == told or not me.current_hp or not foe.current_hp:
        return "", told
    trainer, hunt = bool(reader.client.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER), bool(catching())
    if boss_plan.live():
        boss_plan.refresh(foe, reader.read_enemy_party())
    stall = ""
    if not hunt and not (boss_plan.live() and not reader.is_trapped(0) and boss_plan.elsewhere(party, at)):
        try:
            stall = _stall_line(SimpleNamespace(reader=reader, state=SimpleNamespace(party=party)), me, at, names, pp, disabled, foe, reader.is_trapped(0))
        except Exception:
            pass
    text = battle_summary(list(names), shown_name(foe), me.hp_percent, list(pp), attacker_types=POKEMON_TYPES.get(me.species_name.upper(), ()), opponent_status=foe.status,
                          disabled_slot=disabled, disabled_turns=turns, wild=not trainer, user_level=me.level, foe_level=foe.level, foe_hp=foe.current_hp,
                          user_hp_frac=me.hp_percent, foe_ability=reader.read_foe_battler().get("ability", 0), catching=hunt, stall=stall)
    advice = ""
    if not hunt and not stall:
        try:
            advice = _hold_or_switch(reader, party, at, foe)
        except Exception:
            pass
    return f"\nNOW FIGHTING: {me.species_name} L{me.level}, it knows only the moves listed here. {text}" + (f" | {advice}" if advice else ""), now


def _hold_or_switch(reader, party, at: int, foe) -> str:
    """knowledge.matchup.hold_or_switch for the fight at hand: with a locked team, and only when the game allows a switch."""
    from knowledge.house_rules import swaps_locked
    from knowledge.matchup import Foe, hold_or_switch
    if not swaps_locked() or reader.is_trapped(0):
        return ""
    wild = not reader.client.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER
    return hold_or_switch(party, at, Foe(name=foe.species_name, level=foe.level or 0, hp=foe.current_hp, max_hp=foe.max_hp, **reader.read_foe_battler()),
                          wild=wild, new=wild and wanted(reader, foe))
