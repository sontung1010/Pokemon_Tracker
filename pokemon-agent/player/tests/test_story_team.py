"""The whole team for the rivals and Giovanni, switch training and the way to the Exp. Share (the player, 2026-12-31)."""
from types import SimpleNamespace as NS

import pytest
from test_cap_bench import FAR_CENTER, Player, mon

from agent.next_step import next_step
from knowledge import exp_share, story_bosses, switch_training
from knowledge import house_rules as hr
from knowledge.held_items import EXP_SHARE
from knowledge.matchup import Foe

TOWER, HIDEOUT = story_bosses.BY_KEY["tower"], story_bosses.BY_KEY["hideout"]


@pytest.fixture(autouse=True)
def rules(monkeypatch):
    for k in ("LOCK_TEAM", "LEVEL_CAP", "DEX_CATCH", "NO_PACING"):
        monkeypatch.setenv(k, "true")
    yield
    hr.set_away(())
    hr.set_resting(())
    hr.set_training("", ())
    hr._main = set()


class Story(Player):
    def __init__(self, capped=(), beaten=("Brock", "Misty", "Lt. Surge")):
        super().__init__(where=FAR_CENTER, ivysaur=22)
        self.ltm.data["gyms_beaten"] = list(beaten)
        for p in self.six:
            p.level = 29 if p.species_name in capped else p.level
        self.reader.read_var = lambda _v: 0
        self.healed = 0
        self._read_away()

    def _story(self):
        return {}

    def _heal(self):
        self.healed += 1
        return self._team_at_pc()


def test_which_places_can_wait_for_the_next_gym():
    def keys(leader):
        return [s.key for s in story_bosses.later(leader)]
    assert "tower" in keys("Erika") and "hideout" in keys("Erika") and "tower" not in keys("Koga") and "silph" not in keys("Sabrina")
    assert story_bosses.stage_at((1, 90)) is TOWER


def test_a_rival_waits_until_the_next_gym_is_beaten_while_somebody_is_at_the_cap():
    p = Story(capped=("Ivysaur", "Sableye"))
    p.six[2].level = 25                                              # Wingull can finish the fights of the weak ones: nobody at the cap has to go along
    out = p._story_gate(TOWER)
    assert "NOT YET" in out and "Erika" in out and p.healed and {q.species_name for q in p.box} == {"Ivysaur", "Sableye"}
    assert p.ltm.data.get("stage", "") == ""
    p.reader.read_flag = lambda f: f == 0x500 + 431
    assert p._story_gate(TOWER) == ""                                # beaten: nothing waits there


def test_after_the_badge_all_six_go_there_and_stay_together():
    p = Story(capped=("Ivysaur", "Sableye"))
    p._story_gate(TOWER)
    p.ltm.data["gyms_beaten"].append("Erika")                        # the cap is L43 now
    assert p._story_gate(TOWER) == "" and len(p.party) == 6 and p.ltm.data["stage"] == "tower"


def test_a_boss_on_the_way_to_the_next_gym_gets_the_whole_team_though_somebody_is_at_the_cap():
    p = Story(beaten=("Brock", "Misty", "Lt. Surge", "Erika"))
    for q in p.six[:2]:
        q.level = 43
    p.box.append(p.party.pop(0))
    p._read_away()
    assert p._story_gate(HIDEOUT) == "" and len(p.party) == 6 and p._to_park() == []          # nobody goes back into the PC before the boss


def test_after_a_loss_there_the_team_trains_first():
    p = Story()
    p.ltm.data["stage_need"] = {"tower": sum(q.level for q in p.six) + 6}
    assert "6 more levels" in p._story_gate(TOWER)
    p.six[0].level += 6
    assert p._story_gate(TOWER) == ""


# ── switch training ──────────────────────────────────────────────────────────

def fighter(pid, name, species, level, moves, **more):
    m = mon(pid, name, species, level, moves)
    m.__dict__.update(pp=[20] * len(moves), max_hp=level * 3, current_hp=level * 3, stats=(level * 2,) * 5, **more)
    return m


def test_the_weak_one_is_switched_out_for_one_that_wins():
    six = [fighter(1, "Sandshrew", 27, 7, ("Scratch",)), fighter(2, "Cubone", 104, 25, ("Bone Club",)), fighter(3, "Goldeen", 118, 13, ("Peck",))]
    foe = Foe(name="Raticate", level=14, hp=35, max_hp=35, moves=("Hyper Fang", "Tackle"))
    what, slot, text = switch_training.plan(six, 0, foe, 29, True)
    assert (what, slot) == ("switch", 1) and "switch_pokemon('2')" in text
    assert switch_training.plan(six, 1, foe, 29, True)[0] == ""       # a strong one is no pupil
    assert [p.species_name for p in switch_training.pupils(six, six, 29)] == ["Sandshrew", "Goldeen"]
    six[1].current_hp = 5
    assert switch_training.pupils(six, six, 29) == [] or six[2].level - 5 >= 7


def test_the_cap_and_the_switch_do_not_send_the_player_back_and_forth(monkeypatch):
    """2027-01-01: use_move refused Marowak L29 (cap L29), switch_pokemon refused everybody else ("stay in with Marowak: use_move")."""
    from agent.skills.battle import BattleMixin
    from game.constants import Addr
    from game.state import GameContext
    from knowledge import cap_plan

    class Wild(Player, BattleMixin):
        _fled_from = None

    p, foe = Wild(), Foe(name="Mankey", level=17, hp=43, max_hp=43, moves=("Low Kick", "Karate Chop"))
    p.ltm.data["gyms_beaten"] = ["Brock", "Misty", "Lt. Surge"]
    p.party = [fighter(1, "Sandshrew", 27, 11, ("Scratch",)), fighter(4, "Marowak", 105, 29, ("Bonemerang",))]
    exp = [100, 0]
    p.reader.read_party_exp = lambda: exp
    p.reader.detect_context = lambda: GameContext.IN_BATTLE
    p.reader.read_enemy_lead = lambda: NS(species_id=56, level=17, personality=9, species_name="Mankey")
    p.mgba = NS(read8=lambda _a: 29, read16=lambda _a: 0, read32=lambda a: 0 if a == Addr.BATTLE_TYPE_FLAGS else 1)
    monkeypatch.setattr("agent.skills.battle.active_slot", lambda *_a: 1)
    rate = cap_plan.GROWTH_RATE[105]
    exp[1] = cap_plan.exp_for_level(rate, 29)                        # just reached the cap: room to finish this one
    assert p._cap_refusal() == "" and "Stay in with" in switch_training.bad_entry(p.party, 0, 1, foe)
    exp[1] = cap_plan.exp_for_level(rate, 30) - 1                    # no room: it has to leave, and nobody says it should stay
    assert "flee_battle()" in p._cap_refusal() and "Stay in" not in switch_training.bad_entry(p.party, 0, 1, foe)


def test_somebody_at_the_cap_goes_along_only_when_nobody_else_can_finish():
    top = 29
    weak, strong, full = mon(1, "Sandshrew", 27, 7), mon(2, "Cubone", 104, 25), mon(3, "Ivysaur", 2, 29)
    assert not switch_training.needs_escort([weak, strong, full], top) and switch_training.needs_escort([weak, full], top)
    from knowledge.cap_plan import GROWTH_RATE, exp_for_level
    low = exp_for_level(GROWTH_RATE[2], 29)
    assert switch_training.escort([full], lambda _p: low, top) is full
    assert switch_training.escort([full], lambda _p: exp_for_level(GROWTH_RATE[2], 30) - 1, top) is None


def test_with_the_exp_share_the_text_asks_for_no_switch():
    p = Story()
    text = hr.how_to_train(p.ltm, p.party)
    assert "SWITCH TRAINING" in text
    for q in p.party:
        q.held_item = EXP_SHARE if q.species_name == "Sandshrew" else 0
    assert "SWITCH TRAINING" not in hr.how_to_train(p.ltm, p.party) and "holds the Exp. Share" in hr.how_to_train(p.ltm, p.party)


# ── the way to the Exp. Share ────────────────────────────────────────────────

def test_the_nearest_place_with_the_most_new_species():
    places = exp_share.new_places({16, 19}, 20)
    assert places and all(row[2][4] <= 20 and row[0] >= exp_share.COMMON for rows in places.values() for row in rows)
    assert not any(sid in (16, 19) for rows in places.values() for _share, sid, _spot in rows)
    some = sorted(places)[:2]
    assert exp_share.nearest(places, lambda mp: 1 if mp == some[1] else None)[0] == some[1] and exp_share.nearest(places, lambda _mp: None) is None
    assert some[0] not in exp_share.new_places({16, 19}, 20, shut={some[0]})


def test_a_cut_helper_in_the_pc_leaves_the_story_where_it_was(monkeypatch):
    seen = []
    monkeypatch.setattr("agent.story.story_status", lambda _r, _l, have: seen.append(have) or {})
    from knowledge.tmhm import resolve_tmhm
    boxed = {**vars(mon(77, "Bulbasaur", 1, 7, ("Cut",))), "box": 0, "slot": 0}
    reader = NS(read_party=lambda: [NS(move_ids=[10])], read_flag=lambda _f: False, read_boxes=lambda: [boxed], read_tmhm_pocket=lambda: [(resolve_tmhm("Cut"), 1)])
    next_step(reader, NS(data={"main_team": [1]}))
    assert seen and seen[0]["cut"] is True


# ── a trip that leads away from the next boss ────────────────────────────────
CERULEAN, VIRIDIAN, CELADON, ROUTE_7 = (3, 3), (3, 1), (3, 6), (3, 25)


def walker(monkeypatch, where=CERULEAN, step="erika"):
    p = Story()
    p.where, p._way_told, p._avoid_maps = where, set(), ()
    p.reader.read_player_pos = lambda: (24, 20)
    p._resolve_destination = lambda d: ({"Viridian City": VIRIDIAN, "Celadon City": CELADON, "Route 7": ROUTE_7, "Viridian Center": (5, 4)}[d], d)
    p._dest_name = lambda d: d
    monkeypatch.setattr("agent.next_step.next_step", lambda *_a: step)
    return p


def test_a_trip_away_from_the_boss_is_asked_about_once(monkeypatch):
    p = walker(monkeypatch)
    out = p._off_the_way("Viridian City")
    assert "NOT THE WAY" in out and "quest('erika')" in out
    assert p._off_the_way("Viridian City") == ""                     # asked again: the model's choice
    assert walker(monkeypatch)._off_the_way("Celadon City") == "" and walker(monkeypatch)._off_the_way("Route 7") == ""          # there, or nearer
    assert walker(monkeypatch)._off_the_way("Viridian Center") == ""


def test_no_word_about_the_way_while_the_team_trains_or_something_else_comes_first(monkeypatch):
    p = walker(monkeypatch)
    p.ltm.data.update(boss_losses={"Erika": 1}, gym_losses={"10/16": sum(q.level for q in p.six)})
    assert "TRAIN FIRST" in hr.train_first(p.ltm, p.party) and p._off_the_way("Viridian City") == ""
    p.six[5].level += 1                                              # one more level: he can be tried again
    assert "NOT THE WAY" in p._off_the_way("Viridian City")
    assert walker(monkeypatch, step="cut")._off_the_way("Viridian City") == ""


def test_the_story_line_and_the_next_step_agree_about_cut(monkeypatch):
    """With the Cut helper in the PC the observation said STORY NEXT: Cut from the S.S. Anne (gone), and the rules quest('erika')."""
    from agent.observation import _story_status_for
    seen = []
    monkeypatch.setattr("agent.story.story_status", lambda _r, _l, have: seen.append(have) or {})
    monkeypatch.setattr("agent.skills.hm_helper.helper_ready", lambda _r, _l, move: move == "Cut")
    reader = NS(read_party=lambda: [NS(move_ids=[10])], read_flag=lambda _f: False)
    _story_status_for(NS(reader=reader, ltm=NS(data={}), state=NS(party=reader.read_party())))
    next_step(reader, NS(data={}))
    assert seen[0] == seen[1] and seen[0]["cut"] is True
