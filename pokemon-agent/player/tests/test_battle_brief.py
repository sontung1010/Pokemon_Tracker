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
