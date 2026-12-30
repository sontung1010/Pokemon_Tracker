"""A Pokémon at the level cap waits in the PC while the others train (the player's idea, 2026-12-31), and is back in the team before the boss."""
from types import SimpleNamespace as NS

import pytest

from agent.skills.cap_bench import CapBenchMixin
from agent.skills.cap_watch import CapWatchMixin
from game.state import GameContext
from knowledge import cap_plan
from knowledge import house_rules as hr

CENTER, TOWN, GYM, FAR_CENTER = (9, 1), (3, 5), (9, 6), (7, 3)          # Vermilion's Center, Vermilion, Lt. Surge's gym, Cerulean's Center


def mon(pid, name, species, level, moves=("Scratch",)):
    return NS(personality=pid, species_name=name, nickname="", species_id=species, level=level, move_names=list(moves), current_hp=20, max_hp=20, status="", held_item=0)


class Player(CapBenchMixin, CapWatchMixin):
    """The PC as two lists; the menus themselves are tested on the real game."""
    nuzlocke, _pc_bench_failed, cut = None, False, True

    def __init__(self, where=CENTER, ivysaur=24):
        self.six = [mon(1, "Ivysaur", 2, ivysaur, ("Razor Leaf",)), mon(2, "Sableye", 302, 15), mon(3, "Wingull", 278, 20, ("Water Gun",)), mon(4, "Cubone", 104, 8, ("Bone Club",)),
                    mon(5, "Goldeen", 118, 7, ("Peck",)), mon(6, "Sandshrew", 27, 3)]
        self.party, self.box, self.where = list(self.six), [], where
        self.ltm = NS(data={"gyms_beaten": ["Brock", "Misty"], "main_team": [1, 2, 3, 4, 5, 6], "milestones": []}, save=lambda: None)
        self.reader = NS(read_party=lambda: list(self.party), read_current_map=lambda: self.where, detect_context=lambda: GameContext.OVERWORLD, read_party_exp=lambda: [100] * len(self.party),
                         read_boxes=lambda: [{**vars(p), "box": 0, "slot": i} for i, p in enumerate(self.box)])
        hr.block(self.ltm, self.party)
        self._read_away()

    def _knows_cut(self):
        return self.cut

    def _road_lead(self):
        pass

    def _deposit_problem(self, party, i, force=False):
        return "only one with Surf" if "Surf" in party[i].move_names else None

    def _pc_deposit(self, who, force=False):
        self.box.append(self.party.pop(int(who) - 1))
        return "Deposited it."

    def _pc_withdraw(self, who):
        assert len(self.party) < 6
        self.party.append(self.box.pop(int(who.split(":")[1])))
        return "Withdrew it."

    def _pc_swap(self, who, box, force=False):
        out = self.box.pop(int(box.split(":")[1]))
        self._pc_deposit(who)
        self.party.append(out)
        return "Deposited it. Withdrew it."

    def names(self):
        return {p.species_name for p in self.party}


@pytest.fixture(autouse=True)
def rules(monkeypatch):
    for k in ("LOCK_TEAM", "LEVEL_CAP", "DEX_CATCH"):
        monkeypatch.setenv(k, "true")
    yield
    hr.set_away(())
    hr.set_resting(())
    hr._main = set()


def test_at_a_center_who_is_at_the_cap_goes_into_the_pc():
    p = Player(FAR_CENTER)
    assert "Ivysaur L24 waits in the PC" in p._team_at_pc() and p.names() == {"Sableye", "Wingull", "Cubone", "Goldeen", "Sandshrew"}
    assert p._team_at_pc() == "" and [a.species_name for a in hr._away] == ["Ivysaur"]
    text = hr.block(p.ltm, p.party)
    assert "IN THE PC at the level cap: Ivysaur L24" in text


def test_under_the_cap_or_without_anybody_to_train_nobody_is_moved():
    assert Player(FAR_CENTER, ivysaur=23)._team_at_pc() == ""
    p = Player(FAR_CENTER)
    for q in p.party:
        q.level = 24
    assert p._team_at_pc() == ""
    p = Player(FAR_CENTER)
    p.party[0].move_names = ["Surf"]
    assert p._team_at_pc() == "" and len(p.party) == 6


def test_outside_a_center_nothing_happens_and_an_open_team_is_left_alone(monkeypatch):
    assert Player(TOWN)._team_at_pc() == ""
    monkeypatch.setenv("LOCK_TEAM", "false")
    assert Player(FAR_CENTER)._team_at_pc() == ""


def test_in_the_boss_town_the_team_is_made_whole():
    p = Player(FAR_CENTER)
    p._team_at_pc()
    p.where = CENTER
    assert "Ivysaur L24 is back" in p._team_at_pc() and len(p.party) == 6 and not p._team_gap() and hr._away == []


def test_it_waits_while_the_rival_stands_in_between_or_the_gym_is_shut():
    p = Player(CENTER)
    p.ltm.data["road_boss"] = "Rival on the S.S. Anne (Charmander)"
    p.ltm.data["road_from"] = 77
    assert "waits in the PC" in p._team_at_pc()
    p.ltm.data["road_boss"], p.cut = "", False                          # beaten, but no Cut yet: the gym is behind a tree
    assert p._team_at_pc() == "" and len(p.party) == 5
    p.cut = True
    assert "is back" in p._team_at_pc()


def test_after_the_badge_it_is_back_under_the_new_cap():
    p = Player(FAR_CENTER)
    p._team_at_pc()
    p.ltm.data["gyms_beaten"].append("Lt. Surge")
    assert "Ivysaur L24 is back in the team" in p._team_at_pc() and len(p.party) == 6


def test_a_catch_that_took_the_free_place_goes_to_the_pc():
    p = Player(FAR_CENTER)
    p._team_at_pc()
    p.party.append(mon(99, "Zubat", 41, 10))
    assert "Zubat is not one of the six" in p._team_at_pc() and len(p.party) == 5
    p.party.append(mon(98, "Bellsprout", 69, 10, ("Cut",)))              # the HM helper stays
    assert p._team_at_pc() == "" and len(p.party) == 6


def test_with_the_cut_helper_along_another_one_makes_room():
    p = Player(FAR_CENTER)
    p._team_at_pc()
    p.party.append(mon(98, "Bellsprout", 69, 10, ("Cut",)))
    p.where = TOWN
    assert p._team_gap()
    p._complete_team()
    assert {"Ivysaur", "Bellsprout"} <= p.names() and len(p.party) == 6 and not p._team_gap() and p._complete_team() == ""


def test_a_level_total_counts_who_is_in_the_pc():
    p = Player(FAR_CENTER)
    total = sum(q.level for q in p.party)
    p._team_at_pc()
    assert sum(q.level for q in hr.whole(p.party)) == total and sum(q.level for q in hr.whole(p.six)) == total


def test_after_a_loss_the_others_train_though_one_is_at_the_cap():
    p = Player(FAR_CENTER)
    p.ltm.data.update(boss_losses={"Lt. Surge": 1}, gym_losses={"9/6": sum(q.level for q in p.party)})
    assert "TRAIN FIRST" in hr.train_first(p.ltm, p.party) and not hr.gym_run(p.ltm, p.party)
    p.where = CENTER
    assert "waits in the PC" in p._team_at_pc() and "TRAIN FIRST" in hr.train_first(p.ltm, p.party)


def test_a_pc_that_fails_is_not_tried_again_on_the_same_visit():
    p, tries = Player(FAR_CENTER), []
    p._pc_deposit = lambda who, force=False: tries.append(who) or "The PC didn't open the storage screen."
    assert "didn't open" in p._team_at_pc() and p._team_at_pc() == "" and len(tries) == 1
    p.where = TOWN
    p._team_at_pc()
    p.where = FAR_CENTER
    p._team_at_pc()
    assert len(tries) == 2


def test_the_steps_to_the_rival_are_shut_while_he_has_to_wait():
    p = Player(cap_plan.SHIP_RIVAL_MAP)
    p.at, wait = (31, 9), ["TRAIN FIRST"]
    p.reader.read_player_pos = lambda: p.at
    p._road_wait = lambda: wait[0]
    assert p._road_tiles(cap_plan.SHIP_RIVAL_MAP) == {(30, 6), (31, 6), (32, 6)} and p._road_tiles(TOWN) == set()
    assert p._road_step("Up") and not p._road_step("Down") and not p._road_step("Left") and not p._road_step("A")
    p.at = (28, 9)
    assert not p._road_step("Up")
    wait[0] = ""
    p.at = (31, 9)
    assert not p._road_step("Up") and p._road_tiles(cap_plan.SHIP_RIVAL_MAP) == set()
