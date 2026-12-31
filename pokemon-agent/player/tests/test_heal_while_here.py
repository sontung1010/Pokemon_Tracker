"""Nobody leaves a Pokémon Center hurt, not even by 1 HP (the player's rule, 2027-01-01)."""
from types import SimpleNamespace as NS

import pytest

from agent.lm_studio_client import AgentClient
from game.state import GameContext

CENTER, ROUTE = (21, 0), (3, 28)


def mon(hp=20, status="healthy"):
    return NS(current_hp=hp, max_hp=20, status=status, move_names=["Scratch"], pp=[35], level=10, species_name="Sandshrew", personality=1)


def client(*party, where=CENTER, nurse="Healed the party to full HP at the Pokémon Center.", ctx=GameContext.OVERWORLD):
    c = AgentClient.__new__(AgentClient)
    c.asked, c.party, c.where = [], list(party), where
    c.reader = NS(read_party=lambda: c.party, read_current_map=lambda: c.where, detect_context=lambda: ctx)
    c._readiness = lambda: []

    def heal(force=False, tidy=True):
        c.asked.append(tidy)
        if nurse.startswith("Healed"):
            c.party = [mon() for _ in c.party]
        return nurse
    c._heal = heal
    return c


@pytest.mark.parametrize("hurt", [mon(19), mon(0), mon(20, "poisoned")])
def test_one_hurt_pokemon_is_enough(hurt):
    c = client(mon(), hurt)
    c._heal_while_here()
    c._heal_while_here()
    assert c.asked == [False]                 # once, and without moving the team or its lead


def test_only_in_a_center_and_only_when_somebody_is_hurt():
    for c in (client(mon(), mon()), client(mon(1), where=ROUTE), client(mon(1), ctx=GameContext.DIALOG_OPEN)):
        c._heal_while_here()
        assert c.asked == []


def test_a_nurse_who_can_not_be_reached_does_not_hold_the_trip_up():
    c = client(mon(5), nurse="Couldn't reach Nurse Joy's counter")
    c._heal_while_here()
    c._heal_while_here()
    assert len(c.asked) == 1
    c.where = ROUTE
    c._heal_while_here()
    c.where = CENTER
    c._heal_while_here()
    assert len(c.asked) == 2                  # the next visit asks again


def trip(c):
    """A _go_to whose legs only write down what happened."""
    c.log = []
    heal = c._heal
    c._heal = lambda force=False, tidy=True: c.log.append("heal") or heal(force, tidy)
    c._go_depth, c.MAX_TRIP_DEPTH, c._tool_call, c._repel_trip = 0, 4, "", False
    c._dest_name = lambda d: d
    c._stage_trip = lambda *a: ("", False)
    c._drop_strays = lambda *a: c.log.append("strays") or ""
    c._road_lead = lambda: c.log.append("lead")
    c._fetch_for_trip = lambda *a: ""
    c._cross_water = lambda *a: None
    c._fly_ahead = lambda d: ""
    c._go_to_inner = lambda *a: c.log.append("walk") or "Arrived at Celadon City."
    return c


def test_a_trip_heals_before_the_lead_is_chosen_and_the_door():
    c = trip(client(mon(0), mon(8)))
    assert c._go_to("Celadon City").startswith("Arrived")
    assert c.log == ["strays", "heal", "lead", "walk"]


def test_the_stop_at_the_pc_for_an_hm_helper_heals_too():
    c = trip(client(mon(15), where=ROUTE))

    def fetch(*a):
        c.where = CENTER
        return ""
    c._fetch_for_trip = fetch
    c._go_to("Celadon City")
    assert c.log == ["strays", "lead", "heal", "walk"]


def test_heal_takes_a_status_at_full_hp():
    assert client(mon(20, "paralyzed"))._party_needs_heal() is True
    assert client(mon())._party_needs_heal() is False
