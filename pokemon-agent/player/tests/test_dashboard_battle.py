"""The battle scene of the window: what acts on both sides, and what each attack does to the one in front of it."""
import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from game.constants import Addr
from game.memory_reader import LeafGreenReader

SERVER = Path(__file__).resolve().parents[2] / "dashboard" / "server.py"


def _field(memory):
    client = MagicMock()
    client.read8.side_effect = client.read16.side_effect = lambda at: memory.get(at, 0)
    return LeafGreenReader(client, decrypt=True).read_battle_field()


def test_a_fresh_battle_has_nothing_on_the_field():
    assert _field({}) == {"turn": 1, "weather": "", "sides": [[], []]}


def test_screens_spikes_and_weather_belong_to_the_right_side():
    field = _field({Addr.BATTLE_TURN: 6, Addr.BATTLE_WEATHER: 0x01,
                    Addr.SIDE_STATUSES: 0x01, Addr.SIDE_TIMERS: 3,
                    Addr.SIDE_STATUSES + 2: 0x10, Addr.SIDE_TIMERS + 12 + 10: 2})
    assert field == {"turn": 7, "weather": "Rain", "sides": [[("Reflect", 3)], [("Spikes", 2)]]}


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(sys, "argv", [str(SERVER)])
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("dashboard_server", SERVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("move, species, ability, factor", [
    ("Razor Leaf", 3, "Overgrow", 0.25),             # Venusaur
    ("Wing Attack", 3, "Overgrow", 2),
    ("Earthquake", 94, "Levitate", 0),               # Gengar: the ability, not the types
    ("Night Shade", 65, "Synchronize", None),        # Alakazam: always the same damage
    ("Night Shade", 143, "Immunity", 0),             # Snorlax
    ("Leech Seed", 9, "Torrent", None),
])
def test_an_attack_is_rated_against_types_and_ability(server, move, species, ability, factor):
    power, kind, full = server.MOVE_DATA[move]
    assert server.effect([move, full, power, kind, full], {"types": server.SPECIES_DATA[species][1], "ability": ability}) == factor
