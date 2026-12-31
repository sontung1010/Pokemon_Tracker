"""Only the player's six fight. All of them down = the battle is lost, whoever else still stands, and the game goes back to a kept moment (the player, 2026-12-31)."""
import copy
from types import SimpleNamespace as NS

import pytest
from test_cap_bench import FAR_CENTER, Player, mon

from agent import events
from agent.skills.battle import BattleMixin
from game.constants import Addr
from game.state import GameContext
from knowledge import catch_policy
from knowledge import house_rules as hr

ROAD = (3, 25)


@pytest.fixture(autouse=True)
def rules(monkeypatch):
    for k in ("LOCK_TEAM", "LEVEL_CAP", "DEX_CATCH"):
        monkeypatch.setenv(k, "true")
    events.reset()
    yield
    events.reset()
    hr.set_away(())
    hr.set_resting(())
    hr.set_training("", ())
    hr._main = set()


class Game(Player, BattleMixin):
    """A state is the party (levels, HP), the PC and the map; files are kept in a dict."""
    _league_room, _outs_seen, _cap_reloads, _cap_searched, _shift_offered, _fled_from, played_save = None, 0, 0, False, False, None, None

    def __init__(self, tmp_path):
        super().__init__(where=ROAD, ivysaur=20)
        self.files, self.context, self.opponent = {}, GameContext.OVERWORLD, 0
        self._cap_safe, self._cap_told = {}, set()
        self.run_log, self.tilemap = NS(dir=tmp_path), NS(refresh=lambda: None)
        vars(self.reader).update(detect_context=lambda: self.context, trainer_approaching=lambda: False, reset_caches=lambda: None, read_var=lambda _v: 0, is_trapped=lambda _b: False,
                                 read_enemy_lead=lambda: None, read_enemy_party=lambda: [])
        self.mgba = NS(read16=lambda a: self.opponent if a == Addr.TRAINER_OPPONENT else 0, read32=lambda _a: 8, save_state_file=self.save, load_state_file=self.load)

    def save(self, path):
        self.files[path] = copy.deepcopy((self.party, self.box, self.where, self.context))
        open(path, "w").close()
        return True

    def load(self, path):
        self.party, self.box, self.where, self.context = copy.deepcopy(self.files[path])
        return True

    def _reorder_party(self, a, b):
        i, j = int(a) - 1, int(b) - 1
        self.party[i], self.party[j] = self.party[j], self.party[i]
        return "Swapped."

    def _cap_keep(self, state, journal):
        super()._cap_keep(state, journal)
        self.files.setdefault(str(state), self.files[str(state.with_name("cap_safe.ss1"))])
        if state.name != "cap_safe.ss1":
            self.files[str(state)] = self.files[str(state.with_name("cap_safe.ss1"))]

    def fight(self, number=0, name="Raticate"):
        self.context, self.opponent = GameContext.IN_BATTLE, number
        events._S["battle"] = {"foe": f"{name} L25", "foe_name": name, "foe_level": 25, "trainer": bool(number), "where": "", "map": self.where, "turns": 3, "moves": [], "lead": "x", "active": 0,
                               "announced": True, "foe_hp": 5, "foe_species": 20}

    def down(self, *spare):
        for p in self.party:
            p.current_hp = p.current_hp if p.species_name in spare else 0


def with_a_catch(g):
    g.box.append(g.party.pop())                                      # Sandshrew waits in the PC, a fresh catch took its place
    g.party.append(mon(77, "Pidgey", 16, 12))


def test_all_six_down_is_a_loss_though_a_catch_still_stands(tmp_path, monkeypatch):
    g = Game(tmp_path)
    with_a_catch(g)
    assert g._cap_watch() == "" and not g._team_out()
    g.fight(400)
    g.down("Pidgey", "Cubone")
    assert not g._team_out()                                         # one of the six is left
    g.down("Pidgey")
    monkeypatch.setattr("game.menu.forced_party_screen", lambda *_a: True)
    assert g._team_out() and g._undo() and g._send_next_mon() is None and "never fights" in g._switch_pokemon("Pidgey")
    out = g._cap_watch()
    assert out.startswith("TEAM OUT") and g.context == GameContext.OVERWORLD and all(p.current_hp for p in g.party) and not g._team_out()
    assert "UNDONE: all of the main team fainted" in hr.block(g.ltm, g.party) and events._S["battle"] is None


def test_a_whole_party_that_woke_up_at_a_center_goes_back_too(tmp_path):
    g = Game(tmp_path)
    g._cap_watch()
    g.fight(400)
    events._S["last_battle"], events._S["battle"] = {"outcome": "lost", "wiped": True, "trainer": True, "foe_name": "RATICATE", "foe_level": 25, "map": ROAD}, None
    events.COUNTS["blackout"] += 1                                   # lost inside one tool call: healed again when it returns
    g.where, g.context = FAR_CENTER, GameContext.OVERWORLD
    assert g._cap_watch().startswith("TEAM OUT") and g.where == ROAD
    assert g._cap_watch() == ""                                      # once


def test_what_the_loss_taught_survives_the_way_back(tmp_path):
    g = Game(tmp_path)
    g._cap_watch()
    g.fight(429)                                                     # the rival in Pokémon Tower
    g.ltm.data.update(boss_losses={"Lt. Surge": 1}, stage="tower", battles_lost=3)
    levels = sum(p.level for p in g.six)
    g.down()
    g._cap_watch()
    d = g.ltm.data
    assert d["boss_losses"] == {"Lt. Surge": 1} and d["battles_lost"] == 3 and d["stage"] == "" and d["stage_need"] == {"tower": levels + 1}


def test_a_lost_battle_goes_back_to_the_last_pokemon_center(tmp_path):
    g = Game(tmp_path)
    g.where = FAR_CENTER
    g._cap_watch()                                                   # healthy in a Center
    g.where = ROAD
    g._cap_watch()                                                   # healthy on the road, later
    for _ in range(2):
        g.fight(400)
        g.down()
        assert "in a Pokémon Center" in g._cap_watch() and g.where == FAR_CENTER
    g.where = ROAD
    g.ltm.data["gyms_beaten"] = [*g.ltm.data["gyms_beaten"], "Lt. Surge"]
    g._cap_watch()
    g.fight(400)
    g.down()
    assert g._cap_watch() and g.where == ROAD                         # a badge is never taken back


def test_the_same_foe_again_goes_back_further_without_a_center(tmp_path):
    g = Game(tmp_path)
    g.where = (3, 24)
    g._cap_watch()                                                   # healthy on the road
    for p in g.party:
        p.current_hp = 12                                            # 60 %: fit, not healthy
    g.where = ROAD
    g._cap_watch()
    seen = []
    for _ in range(4):
        g.fight(400)
        g.down()
        assert g._cap_watch().startswith("TEAM OUT")
        seen.append(g.where)
    assert seen == [ROAD, (3, 24), (3, 24), (3, 24)] and "4 times in a row" in g.ltm.data["out_note"]


def test_a_worn_out_team_is_not_put_back_in_front_of_the_foe(tmp_path):
    g = Game(tmp_path)
    g.where = (3, 24)
    g._cap_watch()
    g.where = ROAD
    for p in g.party:
        p.current_hp = 4
    g._cap_watch()
    g.fight(400)
    g.down()
    g._cap_watch()
    assert g.where == (3, 24)


def test_the_first_battle_of_the_story_may_be_lost(tmp_path):
    g = Game(tmp_path)
    g._cap_watch()
    g.fight(327, "Charmander")
    g.down()
    assert not g._team_out()


def test_the_six_stand_in_front_of_everybody_else(tmp_path):
    g = Game(tmp_path)
    g.party.insert(1, g.party.pop(5))
    g.party[5] = mon(77, "Pidgey", 16, 12)
    g.party.insert(0, g.party.pop(5))
    assert hr.is_helper(g.party[0]) and g._main_first() and g.party[-1].species_name == "Pidgey" and not g._main_first()


def test_a_new_species_is_caught_also_while_a_place_in_the_party_is_free():
    g = Player()
    hr._caught = 9
    assert catch_policy.evaluate(g.party[:4], 16, 10, dex_owned=False).catch
    assert not catch_policy.evaluate(g.party[:4], 16, 10, dex_owned=True).catch


def test_a_catch_is_taken_to_a_center_that_is_near_and_a_far_one_waits(tmp_path, monkeypatch):
    g = Game(tmp_path)
    with_a_catch(g)
    trips = []

    def go(dest, **_kw):
        trips.append(dest)
        g.where = tuple(map(int, dest.removeprefix("map:").split(",")))
        return "Arrived."
    g._go_to, g._strays_kept, g._avoid_maps = go, set(), ()
    vars(g.reader).update(read_player_pos=lambda: (22, 20))
    g.where = (3, 3)                                                 # Cerulean: its Center is next door
    assert g._drop_strays() == "" and trips == ["map:7,3"] and "Pidgey" not in g.names() and "Sandshrew" in g.names()
    assert g._drop_strays() == "" and len(trips) == 1                # nobody left to take there


def test_a_stranger_dragged_into_the_battle_is_switched_out(tmp_path, monkeypatch):
    g = Game(tmp_path)
    with_a_catch(g)
    g.fight(400)
    monkeypatch.setattr("agent.skills.team_out.active_slot", lambda _r, party: len(party) - 1)
    assert "not one of the player's six" in g._stranger_refusal() and "switch_pokemon(" in g._stranger_refusal()
    monkeypatch.setattr("agent.skills.team_out.active_slot", lambda _r, _party: 0)
    assert g._stranger_refusal() == ""
