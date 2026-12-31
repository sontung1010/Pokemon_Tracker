"""After a switch or when a battle begins in the middle of a step, the model is told the real moves of the Pokémon that is out (agent/battle_brief.py)."""
from types import SimpleNamespace as NS

import pytest

from agent import battle_brief, events
from agent.battle_brief import brief
from game.constants import Addr
from game.state import GameContext, PokemonStatus


def mon(species, name, moves, hp=28, pid=0):
    return PokemonStatus(slot=0, level=8, current_hp=hp, max_hp=28, status="healthy", species_id=species, species_name=name, personality=pid or species,
                         move_names=[*moves, "", "", "", ""][:4], pp=[30 if m else 0 for m in [*moves, "", "", "", ""][:4]])


class Reader:
    def __init__(self):
        self.party = [mon(1, "Bulbasaur", ["Tackle"]), mon(322, "Sableye", ["Leer", "Scratch", "Foresight"])]
        self.out, self.foe, self.context = 0, mon(74, "Geodude", ["Tackle"]), GameContext.IN_BATTLE
        self.client = NS(read32=lambda a: Addr.BATTLE_TYPE_TRAINER if a == Addr.BATTLE_TYPE_FLAGS else 0)

    def detect_context(self): return self.context
    def read_party(self): return self.party
    def read_enemy_lead(self): return self.foe
    def read_foe_battler(self): return {"moves": ("Tackle",), "ability": 0}
    def is_seeded(self, battler): return False
    def is_trapped(self, battler): return False
    def read_active_battle_usable_pp(self): return [], self.party[self.out].move_names, self.party[self.out].pp, None, 0


@pytest.fixture
def reader(monkeypatch):
    r = Reader()
    r.settled = True
    monkeypatch.setattr(events, "_battle_settled", lambda _r: r.settled)
    monkeypatch.setattr(battle_brief, "active_slot", lambda _r, _p: r.out)
    return r


def test_a_switch_brings_the_new_moves_once(reader):
    _, told = brief(reader, None)                              # the observation at the start of the step
    assert brief(reader, told) == ("", told)
    reader.out = 1
    text, told = brief(reader, told)
    assert "NOW FIGHTING: Sableye L8" in text and all(m in text for m in ("Leer", "Scratch", "Foresight")) and "Tackle" not in text
    reader.party[1].current_hp = 5
    assert brief(reader, told) == ("", told)                   # HP alone is no news


def test_a_new_foe_or_a_newly_learned_move_is_news(reader):
    _, told = brief(reader, None)
    reader.foe = mon(95, "Onix", ["Bind"])
    text, told = brief(reader, told)
    assert "Onix" in text
    reader.party[0].move_names[1] = "Growl"
    assert "Growl" in brief(reader, told)[0]


def test_while_the_battle_begins_only_the_lead_is_named(reader):
    reader.settled = False                                     # the battle data still belong to the last battle
    reader.party[0].current_hp = 0
    text, told = brief(reader, None)
    assert "Sableye knows only: Leer (PP 30), Scratch (PP 30), Foresight (PP 30)" in text
    assert brief(reader, told) == ("", told)
    reader.settled, reader.out = True, 1
    assert "NOW FIGHTING: Sableye" in brief(reader, told)[0]


def test_outside_a_battle_and_on_a_bad_read_it_is_silent(reader):
    _, told = brief(reader, None)
    reader.read_party = None
    assert brief(reader, told) == ("", told)
    reader.context = GameContext.OVERWORLD
    assert brief(reader, told) == ("", None) and brief(None, None) == ("", None)


def test_the_replacements_are_listed_with_their_moves(reader):
    from game.menu import _healthy_roster
    assert "2:Sableye (L8, HP 28/28; knows Leer, Scratch, Foresight)" in _healthy_roster(reader)


# ── the choice after a faint (2026-12-31: "Peck is super effective against Pidgeotto", and a L7 was sent in) ──────────────────────────────────────────────────────

def _bench():
    from types import SimpleNamespace as NS

    def mon(name, sid, level, hp, full, *moves):
        return NS(species_name=name, species_id=sid, nickname="", level=level, current_hp=hp, max_hp=full, move_names=list(moves), pp=[10] * len(moves), status="", stats=(), personality=sid, is_egg=False)
    return [mon("Cubone", 104, 9, 0, 30, "Bone Club"), mon("Wingull", 278, 21, 54, 54, "Water Gun", "Wing Attack"), mon("Goldeen", 118, 7, 24, 24, "Peck", "Water Pulse"),
            mon("Sableye", 302, 20, 49, 56, "Scratch", "Night Shade")]


def _against_foe(name, species, level, moves):
    from types import SimpleNamespace as NS
    from game.menu import _healthy_roster
    return _healthy_roster(NS(read_party=_bench, read_enemy_lead=lambda: NS(species_name=name, species_id=species, level=level, current_hp=50, max_hp=54),
                              read_foe_battler=lambda: {"moves": moves, "speed": 0, "attack": 0, "sp_attack": 0, "ability": 0}))


def test_the_choice_after_a_faint_shows_the_types_and_names_the_best():
    text = _against_foe("Pidgeotto", 17, 19, ("Gust", "Quick Attack"))
    assert "3:Goldeen (L7" in text and "Water Pulse ×1, takes ×1" in text and "Cubone" not in text
    assert "BEST AGAINST Pidgeotto L19 [Normal/Flying]" in text and "switch_pokemon('3')" not in text
    fire = _against_foe("Charmeleon", 5, 20, ("Ember", "Scratch"))
    assert "Water Gun ×2, takes ×1" in fire and "BEST AGAINST Charmeleon L20 [Fire]" in fire and "switch_pokemon('3')" not in fire          # a L7 with a ×2 move is not the answer


def test_without_a_foe_to_read_the_list_is_the_plain_one():
    from types import SimpleNamespace as NS
    from game.menu import _healthy_roster
    assert "BEST" not in _healthy_roster(NS(read_party=_bench)) and "vs the foe" not in _healthy_roster(NS(read_party=_bench, read_enemy_lead=lambda: None))


def test_whoever_asks_for_the_next_pokemon_after_a_faint_shows_the_list():
    """The commonest message, "Your lead fainted before X could resolve", once asked without it: the model sent in three wrong ones before the right one."""
    import re
    from pathlib import Path

    from agent.skills import battle
    asks = re.findall(r"fainted before \{move_label\} could resolve.{0,400}", Path(battle.__file__).read_text(), re.S)
    assert len(asks) == 1 and "_healthy_roster(self.reader)" in asks[0]
