"""Nobody leaves a Pokémon Center hurt, not even by 1 HP (the player's rule, 2027-01-01), and every trip stops at the Centers on its way."""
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


# ── a stop at every Center on the way ──────────────────────────────────────────
LAVENDER, LAVENDER_CENTER, ROUTE_8, CELADON = (3, 4), (8, 0), (3, 26), (3, 6)


def walker(monkeypatch, *party, where=LAVENDER, reach=True):
    for k in ("LOCK_TEAM", "LEVEL_CAP"):
        monkeypatch.setenv(k, "true")
    c = client(*party, where=where)
    c.exp, c.kept, c.went = [100], [], []
    vars(c.reader).update(read_player_pos=lambda: (6, 7), read_party_exp=lambda: c.exp, read_badges=lambda: (3, 7), read_key_items=lambda: [1, 2])
    c.ltm = NS(data={}, save=lambda: None)
    c._undo = lambda: False
    c._cap_watch = lambda: c.kept.append(c.where) or ""

    def go(dest, mode="yield", **_kw):
        c.went.append(dest)
        c._trip = None
        if reach:
            c.where = LAVENDER_CENTER
        return "Arrived"
    c._go_to = go
    return c


def test_a_healthy_team_stops_too_and_leaves_a_checkpoint(monkeypatch):
    c = walker(monkeypatch, mon())
    c._trip = {"dest": "Celadon City"}
    c._stop_by_center(CELADON)
    assert c.went == ["map:8,0"] and c.kept == [LAVENDER_CENTER] and c.asked == [] and c._trip == {"dest": "Celadon City"} and c.ltm.data["pc_visited"] == ["3,4"]
    c.where = LAVENDER
    c._stop_by_center(CELADON)
    assert len(c.went) == 1                   # nothing gained since: walk on
    c.exp = [130]
    c._stop_by_center(CELADON)
    assert len(c.went) == 2 and len(c.kept) == 2


def test_a_hurt_team_stops_again(monkeypatch):
    c = walker(monkeypatch, mon())
    c._stop_by_center(CELADON)
    c.where, c.party = LAVENDER, [mon(19)]
    c._stop_by_center(CELADON)
    assert len(c.went) == 2 and c.asked == [False]


def test_no_stop_where_there_is_no_center_or_the_trip_goes_to_one(monkeypatch):
    c = walker(monkeypatch, mon(1), where=ROUTE_8)
    c._stop_by_center(CELADON)
    c.where = LAVENDER
    c._stop_by_center((10, 12))               # Celadon's Center
    c._stop_by_center(CELADON, stop_at_maps=((1, 1),))
    c._in_town_visit = True
    c._stop_by_center(CELADON)
    assert c.went == []


def test_a_center_out_of_reach_is_tried_once(monkeypatch):
    c = walker(monkeypatch, mon(5), reach=False)
    c._stop_by_center(CELADON)
    c._stop_by_center(CELADON)
    assert len(c.went) == 1 and c.kept == []


def test_no_checkpoint_of_a_game_that_is_about_to_be_taken_back(monkeypatch):
    c = walker(monkeypatch, mon())
    c._undo = lambda: True
    c._stop_by_center(CELADON)
    assert c.kept == [] and "center_stop" not in c.ltm.data


def test_heal_takes_a_status_at_full_hp():
    assert client(mon(20, "paralyzed"))._party_needs_heal() is True
    assert client(mon())._party_needs_heal() is False
