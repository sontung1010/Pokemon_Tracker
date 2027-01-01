"""A status condition is a reason for a Pokémon Center like missing HP, and on the road the Bag does it (the player's rule, 2027-01-01)."""
from types import SimpleNamespace as NS

import pytest

from agent.lm_studio_client import AgentClient
from agent.skills.items import FieldItemMixin
from game.state import GameContext
from knowledge.party import in_the_red, sick
from knowledge.readiness import assess, blocking
from knowledge.shopping import ITEM_NAMES

FUCHSIA_GYM, ROUTE_13, TOWER_5F, LORELEI = (11, 3), (3, 31), (1, 92), (1, 75)
CURES = {"Antidote": "poisoned", "Awakening": "asleep", "Full Heal": ""}
HP = {"Potion": 20, "Super Potion": 50}


def mon(hp=90, status="healthy", pid=1, name="Sableye"):
    return NS(current_hp=hp, max_hp=90, status=status, move_names=["Scratch"], pp=[35], level=30, species_name=name, nickname="", personality=pid, species_id=302)


def client(*party, where=ROUTE_13, bag=None, ctx=GameContext.OVERWORLD):
    c = AgentClient.__new__(AgentClient)
    c.party, c.bag, c.used = list(party), dict(bag or {}), []
    c.reader = NS(read_party=lambda: c.party, read_items_pocket=lambda: [(i, n) for i, n in c.bag.items() if n], read_current_map=lambda: where, read_player_pos=lambda: (10, 10),
                  detect_context=lambda: ctx)

    def use(item, target=""):
        iid = next(i for i, n in ITEM_NAMES.items() if n == item)
        p = c.party[int(target) - 1]
        c.bag[iid] -= 1
        c.used.append(item)
        if item in HP:
            p.current_hp = min(p.max_hp, p.current_hp + HP[item])
        else:
            p.status = "healthy"
        return f"Used {item}"
    c._field_use_item = use
    return c


@pytest.mark.parametrize("status", ["poisoned", "badly_poisoned", "burned", "paralyzed", "asleep (3 turns)", "frozen"])
def test_every_status_at_full_hp_is_a_must(status):
    need = blocking(assess([mon(), mon(status=status, name="Pelipper")], balls=9, potions=9))
    assert [n.code for n in need] == ["heal"] and "Pelipper is " + status.split(" (")[0].replace("_", " ") in need[0].text
    assert not blocking(assess([mon(), mon()], balls=9, potions=9))


def test_a_fainted_one_has_no_status_and_red_is_a_fifth():
    assert sick([mon(0, "poisoned"), mon()]) == ""
    assert [in_the_red(mon(hp)) for hp in (0, 1, 18, 19)] == [False, True, True, False]


def test_on_the_road_the_bag_cures_with_the_cheapest_item():
    c = client(mon(status="poisoned"), mon(status="asleep (2 turns)", pid=2), bag={14: 2, 23: 1})
    assert len(c._patch_up()) == 2 and c.used == ["Antidote", "Full Heal"] and not sick(c.party)
    assert c._patch_up() == []


def test_the_one_in_the_red_gets_potions_until_it_may_travel_again_and_nobody_else():
    c = client(mon(10), mon(30, pid=2), bag={22: 3, 24: 1})
    c._patch_up()
    assert c.used == ["Super Potion"] and [p.current_hp for p in c.party] == [60, 30]


@pytest.mark.parametrize("where, ctx", [(FUCHSIA_GYM, GameContext.OVERWORLD), (LORELEI, GameContext.OVERWORLD), (ROUTE_13, GameContext.IN_BATTLE)])
def test_the_bag_stays_shut_near_a_center_in_the_league_and_in_a_battle(where, ctx):
    c = client(mon(5, "poisoned"), where=where, bag={14: 1, 13: 5}, ctx=ctx)
    assert c._patch_up() == [] and c.used == []


def test_a_high_floor_of_a_tower_is_far():
    assert client(mon(status="poisoned"), where=TOWER_5F, bag={14: 1})._patch_up() == ["Antidote on Sableye"]


def test_an_empty_bag_is_looked_into_once():
    c = client(mon(status="burned"))
    looks = []
    c._field_cure = lambda: looks.append(1) or []
    c._patch_up(), c._patch_up()
    assert looks == [1]
    c.bag = {15: 1}
    c._patch_up()
    assert looks == [1, 1]


def test_a_gym_waits_for_the_nurse_between_its_trainers_only_for_a_status(monkeypatch):
    for party, back in (([mon(status="poisoned")], True), ([mon(60)], False)):
        c = client(*party, where=FUCHSIA_GYM)
        c._pc_bench_on, c._gym_pupils, c._readiness = lambda: True, lambda: [1], lambda: []
        assert c._hurt_before_leader() is back


def test_the_biggest_potion_when_none_fills_the_gap():
    assert FieldItemMixin._potion_for(mon(1), {13: 1, 22: 1}) == 22
    assert FieldItemMixin._potion_for(mon(75), {13: 1, 22: 1}) == 13
    assert FieldItemMixin._potion_for(mon(1), {}) is None
