"""A Pokémon at the level cap waits in the PC while the others train (the player's idea, 2026-12-31), and is back in the team before the boss."""
from types import SimpleNamespace as NS

import pytest

from agent.skills.cap_bench import CapBenchMixin
from agent.skills.cap_watch import CapWatchMixin
from agent.skills.gymquest import GymQuestMixin
from agent.skills.hm_helper import WAITS_VISITS, HMHelperMixin
from agent.skills.story_team import StoryTeamMixin
from agent.skills.team_out import TeamOutMixin
from game.state import GameContext
from knowledge import cap_plan
from knowledge import house_rules as hr
from knowledge.sweeps import GYM_TRAINER_FLAGS

CENTER, TOWN, GYM, FAR_CENTER = (9, 1), (3, 5), (9, 6), (7, 3)          # Vermilion's Center, Vermilion, Lt. Surge's gym, Cerulean's Center


def mon(pid, name, species, level, moves=("Scratch",)):
    return NS(personality=pid, species_name=name, nickname="", species_id=species, level=level, move_names=list(moves), current_hp=20, max_hp=20, status="", held_item=0)


class Player(CapBenchMixin, CapWatchMixin, StoryTeamMixin, TeamOutMixin, HMHelperMixin):
    """The PC as two lists; the menus themselves are tested on the real game."""
    nuzlocke, _pc_bench_failed, _visit_counted, cut, _gym_order_told, _leader_ready = None, False, False, True, None, False

    def __init__(self, where=CENTER, ivysaur=24):
        self.six = [mon(1, "Ivysaur", 2, ivysaur, ("Razor Leaf",)), mon(2, "Sableye", 302, 15), mon(3, "Wingull", 278, 20, ("Water Gun",)), mon(4, "Cubone", 104, 8, ("Bone Club",)),
                    mon(5, "Goldeen", 118, 7, ("Peck",)), mon(6, "Sandshrew", 27, 3)]
        self.party, self.box, self.where = list(self.six), [], where
        self.beaten = set(GYM_TRAINER_FLAGS[2])                          # Lt. Surge's trainers
        self.ltm = NS(data={"gyms_beaten": ["Brock", "Misty"], "main_team": [1, 2, 3, 4, 5, 6], "milestones": []}, save=lambda: None)
        self.reader = NS(read_party=lambda: list(self.party), read_flag=lambda f: f in self.beaten, read_current_map=lambda: self.where, detect_context=lambda: GameContext.OVERWORLD, read_party_exp=lambda: [100] * len(self.party),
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
    hr.set_pupils(0)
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
    p.party.append(mon(98, "Bellsprout", 69, 10, ("Cut",)))              # an HM helper stays only while there is work for it
    p.ltm.data["helper_for"] = {"move": "Cut", "visits": 0}
    assert p._team_at_pc() == "" and len(p.party) == 6
    p._hm_used("Cut")
    assert "Bellsprout has done its work" in p._team_at_pc() and len(p.party) == 5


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


def test_a_quest_that_has_to_wait_takes_it_to_the_pc_at_once():
    p = Player(TOWN)
    p.ltm.data.update(road_boss="Rival on the S.S. Anne (Charmander)", road_from=77)

    def heal():
        p.where = CENTER
        return "Healed the party. " + p._team_at_pc()
    p._heal = heal
    out = p._park_first("TRAIN FIRST")
    assert "Ivysaur L24 waits in the PC" in out and out.endswith("TRAIN FIRST") and p._park_first("TRAIN FIRST") == "TRAIN FIRST"


# ── the gym: its trainers, then the PC and the nurse, then the Leader (the player, 2026-12-31) ──────────────────────────────────────────────────────────────────────

class GymDay(GymQuestMixin, Player):
    """The gym quest as the model calls it: one call per battle. `log` = what happened, in order."""
    def __init__(self, **kw):
        super().__init__(TOWN, **kw)
        self.beaten, self.log, self.hurt = set(), [], False

    def _go_to(self, dest, **_kw):
        self.where = GYM if dest == "map:9,6" else TOWN
        return "Arrived."

    def _party_needs_heal(self):
        return self.hurt

    def _heal(self):
        self.where, self.hurt = CENTER, False
        self.log.append("heal")
        return "Healed the party. " + self._team_at_pc()

    def _pc_withdraw(self, who):
        self.where = CENTER
        self.log.append("withdraw")
        return super()._pc_withdraw(who)

    def _challenge_leader(self):
        assert self._leader_ready and self.where == GYM
        left = self._gym_pupils()
        self.log.append(("trainer" if left else "leader", "Ivysaur" in self.names()))
        self.beaten |= set(left[:1])
        self.hurt = bool(left)
        return "A battle started."


def test_the_gym_goes_trainers_then_pc_and_nurse_then_leader():
    g = GymDay()
    for _ in range(4):
        g._get_gym("surge")
    assert g.log == ["heal", ("trainer", False), ("trainer", False), ("trainer", False), "withdraw", "heal", ("leader", True)]


def test_with_nobody_left_to_train_the_leader_comes_at_once():
    g = GymDay()
    for p in g.party:
        p.level = max(p.level, 23)
    assert g._gym_pupils() == []
    g._get_gym("surge")
    assert g.log == [("leader", True)]


def test_gym_trainers_that_can_not_be_reached_do_not_hold_the_leader_up():
    g = GymDay()
    assert len(g._gym_pupils()) == 3
    g._gym_order_told = GYM
    assert g._gym_pupils() == []


def test_the_prompt_says_the_order_and_not_to_run_past_the_trainers():
    g = GymDay()
    hr.set_pupils(3)
    text = hr.block(g.ltm, g.party, "surge")
    assert "beat its trainers first (3 left)" in text and "go straight to Lt. Surge" not in text and not hr.gym_run(g.ltm, g.party)
    hr.set_pupils(0)
    assert "beat its trainers first (" not in hr.block(g.ltm, g.party, "surge") and hr.gym_run(g.ltm, g.party)


# ── the main six together as much as possible: the HM helper only while it is needed (the player, 2026-12-31) ──────────────────────────────────────────────────────

def helped(where, boss_beaten=("Brock", "Misty")):
    """Wingull waits in the PC, Bellsprout with Cut has its place."""
    p = Player(where, ivysaur=20)
    p.ltm.data["gyms_beaten"] = list(boss_beaten)
    p.box.append(p.party.pop(2))
    p.party.append(mon(98, "Bellsprout", 69, 10, ("Cut",)))
    p.cut = True
    return p


def test_after_the_badge_the_helper_goes_home_and_the_main_one_returns():
    p = helped(CENTER, ("Brock", "Misty", "Lt. Surge"))                  # Wingull sat in the PC for 65 minutes of the way to Erika
    note = p._team_at_pc()
    assert "Bellsprout has done its work" in note and "Wingull L20 is back in the team" in note and p.names() == {q.species_name for q in p.six}


def test_in_the_town_of_a_gym_behind_a_tree_the_helper_stays():
    p = helped(CENTER)
    assert p._hm_needed() == {"Cut"} and "Bellsprout" not in p._team_at_pc() and "Bellsprout" in p.names()
    p.ltm.data.update(boss_losses={"Lt. Surge": 1}, gym_losses={"9/6": sum(q.level for q in hr.whole(p.party) if q.personality != 98)})
    assert "has done its work" in p._team_at_pc() and "Wingull" in p.names()                # a loss: the six train together first


def test_a_helper_that_is_not_used_goes_home_after_a_few_centers():
    p = helped(FAR_CENTER)
    p.ltm.data["helper_for"] = {"move": "Cut", "visits": 0}
    for _ in range(WAITS_VISITS):
        p.where = FAR_CENTER
        p._team_at_pc()
        assert p._team_at_pc() == "" and "Bellsprout" in p.names()          # a second look on the same visit does not count
        p.where = TOWN
        p._team_at_pc()
    p.where = FAR_CENTER
    p._team_at_pc()
    assert "Bellsprout" not in p.names() and "Wingull" in p.names()


def test_one_of_the_six_in_the_pc_is_no_helper():
    p = Player(FAR_CENTER)
    p._team_at_pc()                                                        # Ivysaur, which could learn Cut, waits there
    assert p._boxed_helper("Cut") is None and not p._helper_ready("Cut")
    p.box += [mon(97, "Bulbasaur", 1, 5), mon(98, "Oddish", 43, 9, ("Cut",))]
    assert p._boxed_helper("Cut")["personality"] == 98 and p._helper_ready("Cut")
    p.cut = False
    assert p._cut_at_hand() and p._way_open(GYM)                            # the quest for Cut stays done while the helper is at home


def test_the_helper_is_fetched_near_the_tree_and_not_before(monkeypatch):
    p = Player(FAR_CENTER)
    went = []
    p._hm_for_trip = lambda dest: ("Cut", CENTER)
    p._go_to = lambda dest, **kw: went.append(dest) or setattr(p, "where", CENTER) or "Arrived."
    p._hm_helper = lambda move: p.party.append(mon(98, "Oddish", 43, 9, (move,))) or "Withdrew it."
    assert p._fetch_for_trip("Gym", "yield", False, "quest('surge')") == "" and went == ["map:9,1"] and "Oddish" in p.names()
    p.party.pop()
    p.where, p._go_to = FAR_CENTER, lambda dest, **kw: "A battle started."
    assert p._fetch_for_trip("Gym", "yield", False, "quest('surge')") == "A battle started." and "Oddish" not in p.names()


# ── who leads ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

class Road(Player):
    _lead_choice = 0
    _road_lead = CapWatchMixin._road_lead

    def _set_lead_by(self, pick):
        i = pick(self.party)
        if i:
            self.party[0], self.party[i] = self.party[i], self.party[0]


@pytest.fixture
def road():
    p = Road(TOWN, ivysaur=26)
    p.ltm.data["gyms_beaten"] = ["Brock", "Misty", "Lt. Surge"]
    p.party[2].species_id, p.party[2].move_names = 309, ["Water Gun", "Wing Attack"]           # the game's own number for Wingull
    for q in p.party:
        q.pp = [10] * len(q.move_names)
    p.party[0], p.party[3] = p.party[3], p.party[0]                          # Cubone leads, as it did for two hours
    return p


def test_the_first_in_the_training_order_leads_without_a_loss(road):
    assert [q.species_name for q in hr.training(road.ltm, road.party)][0] == "Wingull"
    road._road_lead()
    assert road.party[0].species_name == "Wingull"


def test_a_lead_the_model_chose_stays_until_the_next_heal_but_not_after_a_loss(road):
    road._lead_choice = 4
    road._road_lead()
    assert road.party[0].species_name == "Cubone"
    road.ltm.data.update(boss_losses={"Erika": 1}, gym_losses={"10/16": sum(q.level for q in road.party)})
    road._road_lead()
    assert road.party[0].species_name == "Wingull"


def test_a_hurt_trainee_does_not_lead(road):
    next(q for q in road.party if q.species_name == "Wingull").current_hp = 5
    road._road_lead()
    assert road.party[0].species_name != "Wingull"


def test_the_trip_sees_the_tree_before_the_gym_and_no_helper_without_one():
    """Live, 2026-12-31: the region-blind fallback of the router called the shut road to Erika's gym a way round, and the helper stayed in the PC."""
    p = Player((3, 6))
    p.cut, p._avoid_maps = False, set()
    p.box.append(mon(98, "Bellsprout", 69, 10, ("Cut",)))
    p.reader.read_player_pos = lambda: (40, 34)
    p.reader.read_badges = lambda: (3, 0b111)
    p._resolve_destination = lambda dest: ({"gym": (10, 16), "center": (10, 12)}[dest], "")
    p._gate_ok = lambda req: req.value != "Cut"
    assert p._hm_for_trip("gym") == ("Cut", (10, 12)) and p._hm_for_trip("center") == ("", None)
    p._gate_ok = lambda req: True                                          # somebody in the party cuts already
    assert p._hm_for_trip("gym") == ("", None)


def test_the_note_about_an_undone_battle_goes_once_who_it_names_is_in_the_pc():
    p = Player(FAR_CENTER)
    p.ltm.data["cap_note"] = [24, "- UNDONE: the last battle took Ivysaur L25 over the cap of L24, so the game went back to before it."]
    assert "UNDONE" in hr.block(p.ltm, p.party)                      # it is still in the team: the advice counts
    p._team_at_pc()
    assert "Ivysaur" not in p.names() and "UNDONE" not in hr.block(p.ltm, p.party)
    p.party.append(p.box.pop())                                      # fetched for the boss: the old advice does not come back
    assert "UNDONE" not in hr.block(p.ltm, p.party) and p.ltm.data["cap_note"] is None
