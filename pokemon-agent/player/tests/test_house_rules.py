"""The player's own rules: the level cap, the training order, the aides' catches and the Exp. Share holder."""
from types import SimpleNamespace as NS

import pytest

from agent.next_step import boosters
from agent.skills.cap_watch import CapWatchMixin
from agent.tools import tools_for
from game.state import GameContext

from knowledge import cap_plan, catch_policy, hm_policy, house_rules as hr, locked_team_prompt
from knowledge.held_items import exp_share_plan
from knowledge.matchup import Foe, better_matchup
from knowledge.movelearn import choose_move_to_forget
from knowledge.party import next_evolution_level
from knowledge.training_order import best_now, can_win, foes, form_at, order, trainee, win_level

SIX = ((309, "Wingull"), (118, "Goldeen"), (27, "Sandshrew"), (322, "Sableye"), (1, "Bulbasaur"), (104, "Cubone"))


def party(level=5):
    return [NS(species_id=i, species_name=n, nickname=n.upper(), level=level, move_names=[], held_item=0, max_hp=20, current_hp=20, personality=i) for i, n in SIX]


def journal(*beaten, milestones=()):
    return NS(data={"gyms_beaten": list(beaten), "milestones": list(milestones)})


@pytest.fixture(autouse=True)
def rules_on(monkeypatch):
    for k, v in {"LOCK_TEAM": "true", "DEX_CATCH": "true", "LEVEL_CAP": "true", "BATTLE_ITEMS": "false"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(hr, "_caught", 0)
    monkeypatch.setattr(hr, "_cleared", False)
    monkeypatch.setattr(hr, "_main", set())                   # block() sets these: put back after each test
    monkeypatch.setattr(hr, "_wanted", "")


def test_the_cap_follows_the_next_boss():
    assert hr.cap(journal()) == (14, "Brock") and hr.cap(journal("Brock")) == (21, "Misty")
    every = ("Brock", "Misty", "Lt. Surge", "Erika", "Koga", "Sabrina", "Blaine", "Giovanni")
    assert hr.cap(journal(*every)) == (63, "Champion Blue") and hr.cap(journal(*every, milestones=["hall_of_fame"]))[0] == 75


def test_the_order_puts_a_counter_first_and_a_victim_last():
    assert order(party(), "Brock", 14)[0].species_name == "Bulbasaur"
    surge = [p.species_name for p in order(party(), "Lt. Surge", 24)]
    assert surge[0] == "Cubone" and set(surge[:3]) == {"Cubone", "Sandshrew", "Bulbasaur"} and surge[-1] == "Wingull"      # Bulbasaur: Leech Seed
    assert len(foes("Champion Blue")) > 20


def test_the_trainee_moves_on_near_the_cap():
    six = order(party(), "Brock", 14)
    assert trainee(six, 14) is six[0] and trainee(six, 14, skip=1) is six[1]
    six[0].level = 13
    assert trainee(six, 14) is six[1]
    for p in six:
        p.level = 14
    assert trainee(six, 14) is None


def test_hoenn_evolves_too():
    assert form_at(309, 24) == 309 and form_at(309, 25) == 310 and next_evolution_level(309) == 25


def test_a_locked_team_catches_new_species_only_and_only_up_to_fifty(monkeypatch):
    six = party()
    assert catch_policy.evaluate(six, 16, 3, dex_owned=False).catch
    assert not catch_policy.evaluate(six, 16, 6, dex_owned=False).catch                 # stronger than the team
    assert not catch_policy.evaluate(six, 16, 3, dex_owned=True).catch and not catch_policy.evaluate(six, 16, 3).catch
    assert not catch_policy.evaluate(six[:5], 16, 3, dex_owned=False).catch            # it would join the team
    hr.block(journal(), six, caught=50)
    assert not catch_policy.evaluate(six, 16, 3, dex_owned=False).catch
    monkeypatch.setenv("DEX_CATCH", "false")
    hr.block(journal(), six, caught=0)
    assert not catch_policy.evaluate(six, 16, 3, dex_owned=False).catch


def test_the_exp_share_follows_the_order_and_does_not_thrash():
    six = party()
    assert exp_share_plan(six, True, six[2]) == (None, six[2])
    six[2].held_item = 182
    assert exp_share_plan(six, False, six[2]) is None and exp_share_plan(six, False, six[0]) == (six[2], six[0])


def test_the_prompt_block_names_the_cap_the_order_and_the_step():
    text = hr.block(journal(), party(), "brock", 12, "- FETCH NOW: x")
    assert all(s in text for s in ("L14 (Brock's ace)", "TRAINING ORDER for Brock", "grind(pokemon='Bulbasaur', level=9)", "12 of 50 species", "quest('brock')", "FETCH NOW"))


def test_a_locked_team_gets_no_advice_to_catch_box_or_level_evenly():
    from knowledge import system_prompt as sp

    class Journal:
        def get_loss_lessons(self, _enemy):
            return ""
    import collections
    data = collections.defaultdict(int, gyms_beaten=[], milestones=[], towns_visited=[], starter="", badges_earned=0)
    text = sp.build_system_prompt(NS(data=data), Journal())
    for gone in ("The PC (box storage)", "Party composition", "eam gap", "strong core", "YOURS to invent", "To CATCH a wild", "Secondary goal", "Judge your specimens",
                 "level up first if", "nobody under L33", "more than 7 levels", "Pokédex entries"):
        assert gone not in text, gone
    for kept in ("Completing the Pokédex is NOT a goal", "Tag-switch XP", "## Decision Priority", "6. **Then**", "## Gen III Rule", "challenge_leader()", "Reading `Your moves`", "## Battle gotchas", "Restock"):
        assert kept in text, kept


def test_readiness_never_asks_a_locked_team_to_fill_the_pokedex():
    from knowledge.readiness import assess
    needs = assess(party(10), balls=9, potions=9, money=900, gyms_beaten=(), dex=(6, 12), boxes=[object()])
    assert not {"dex", "catch", "hunt", "hm", "upgrade", "train"} & {n.code for n in needs}


def test_a_rare_candy_does_not_break_the_cap():
    assert "cap" in hr.capped_candy(journal(), party(14)[0]) and hr.capped_candy(journal(), party(13)[0]) == ""


def test_a_locked_team_buys_few_balls_a_rope_without_dig_and_a_repel(monkeypatch):
    from knowledge.shopping import compute_stock_plan
    hr.block(journal(), party(), caught=30)
    fuchsia, saffron = {2, 3, 22, 24, 23, 84}, {3, 21, 24, 23, 85, 84}

    def plan(sold, bag, **kw):
        return {ln["item_id"]: ln["qty"] for ln in compute_stock_plan(bag, 6, 30000, sold, reserve=500, **kw)["lines"]}
    assert plan(fuchsia, {})[2] <= 6 and 3 not in plan(fuchsia, {})
    got = plan(saffron, {}, knows_dig=False)
    assert got[85] == 2 and got[84] == 2 and got[24] >= 2 and got[21] >= 6 and got[23] >= 5
    assert 85 not in plan(saffron, {}, knows_dig=True)
    hr.block(journal(), party(), caught=50)
    assert not {2, 3, 4} & set(plan(fuchsia, {}))                                     # nothing left to catch


def test_the_weaker_balls_are_sold_once_there_are_enough_ultra_balls():
    from knowledge.thrift import old_balls
    assert old_balls({4: 7, 3: 3, 2: 4}) == [] and old_balls({4: 7, 3: 3, 2: 5}) == [(3, 3), (4, 7)]


def test_the_main_team_learns_only_hm_moves_that_fit():
    six = {p.species_name: p for p in party()}
    assert not hm_policy.refusal("Surf", six["Wingull"], True)                            # Pelipper: special
    assert "stats" in hm_policy.refusal("Fly", six["Wingull"], True)                      # Flying is physical in Gen III
    assert "Surf" in hm_policy.refusal("Waterfall", six["Goldeen"], True)
    for move in hm_policy.HELPER_ONLY:
        assert "never" in hm_policy.refusal(move, six["Bulbasaur"], False)
    assert hm_policy.refusal("Strength", six["Cubone"], True) and not hm_policy.refusal("Strength", six["Cubone"], False)


def test_the_helper_covers_most_and_a_member_without_exp_stays():
    boxed = [{"species_id": 16, "level": 3}, {"species_id": 1, "level": 7}]
    assert hm_policy.best_helper(boxed, "Cut")["species_id"] == 1 and hm_policy.best_helper(boxed, "Fly")["species_id"] == 16
    assert hm_policy.best_helper(boxed, "Surf") is None
    six = party()
    assert hm_policy.leaver(six, six) is six[-1]
    assert hm_policy.leaver(six, six, {six[-1].personality}) is six[-2]                   # 0 EXP would come back from the PC as level 0
    assert hm_policy.leaver(six, six, {p.personality for p in six}) is None
    six[-1].move_names = ["Surf"]
    assert hm_policy.leaver(six, six) is six[-2]


def test_the_helper_is_no_part_of_the_order(monkeypatch):
    six = party()
    helper = NS(species_id=16, species_name="Pidgey", nickname="PIDGEY", level=3, move_names=["Fly"], held_item=0, max_hp=15, current_hp=15, personality=999)
    monkeypatch.setattr(hr, "_main", {p.personality for p in six})
    assert hr.is_helper(helper) and not hr.is_helper(six[0])
    assert helper not in hr.training(journal(), six[:5] + [helper])


def test_near_the_cap_the_run_goes_straight_to_the_gym():
    assert not cap_plan.gym_run([13, 5, 5], 14) and cap_plan.gym_run([13, 13, 5], 14) and cap_plan.gym_run([14, 5, 5], 14)
    six = party()
    six[0].level = 14
    assert "round trainers" in hr.block(journal(), six) and "round trainers" not in hr.block(journal(), party())


def test_a_trainer_watches_its_way_up_to_a_wall():
    free = lambda x, y: (x, y) != (3, 5)                                                 # noqa: E731
    assert cap_plan.sight_tiles([(5, 5, 9, 4)], free) == {(4, 5)}                         # looks left, a wall at x = 3
    assert cap_plan.sight_tiles([(5, 5, 8, 2)], free) == {(5, 6), (5, 7)}
    assert len(cap_plan.sight_tiles([(9, 9, 13, 2)], free)) == 8                          # one that turns looks every way


class Watch(CapWatchMixin):
    """The game as far as the cap watch needs it: levels are the state that is saved and loaded."""
    def __init__(self, tmp_path):
        self.six, self.files, self.opponent, self.flags = party(12), {}, 0, set()
        self.ltm = NS(data={"gyms_beaten": [], "milestones": [], "won": 0}, save=lambda: None)
        self.run_log, self.tilemap = NS(dir=tmp_path), NS(refresh=lambda: None)
        self.reader = NS(detect_context=lambda: GameContext.OVERWORLD, trainer_approaching=lambda: False, read_party=lambda: self.six, reset_caches=lambda: None,
                         read_flag=lambda f: f in self.flags)
        self.mgba = NS(read16=lambda _a: self.opponent, save_state_file=self.save, load_state_file=self.load)
        self._cap_safe, self._cap_told, self._cap_reloads = {}, set(), 0

    def save(self, path):
        self.files[path] = [p.level for p in self.six]
        return True

    def load(self, path):
        for p, lv in zip(self.six, self.files[path]):
            p.level = lv
        return True


def test_a_battle_that_breaks_the_cap_is_taken_back(tmp_path):
    w = Watch(tmp_path)
    assert w._cap_watch() == ""
    w.six[0].level, w.ltm.data["won"] = 15, 1                                             # Brock's ace is L14
    assert w._cap_watch().startswith("LEVEL CAP") and w.six[0].level == 12 and w.ltm.data["won"] == 0
    assert "UNDONE" in hr.block(w.ltm, w.six)


def test_beating_the_leader_himself_is_never_taken_back(tmp_path):
    w = Watch(tmp_path)
    w._cap_watch()
    w.six[0].level, w.opponent = 15, 414
    w.flags.add(0x500 + 414)
    assert w._cap_watch() == "" and w.six[0].level == 15


def test_the_older_point_with_more_room_is_used_in_the_end(tmp_path):
    w = Watch(tmp_path)
    w._cap_watch()
    w.six[0].level = 14
    w._cap_watch()                                                                        # safe now, but without room
    for expected in (14, 14, 12):
        w.six[0].level = 15
        w._cap_watch()
        assert w.six[0].level == expected


def test_no_pacing_shuts_grind_even_after_losses(monkeypatch):
    monkeypatch.setenv("NO_PACING", "true")
    book = journal()
    book.data["boss_losses"] = {"Brock": 3}
    assert "grind(" not in hr.block(book, party()) and "grind" not in {t["function"]["name"] for t in tools_for(GameContext.OVERWORLD)}


def six_of_the_first_loss():
    """The team that lost to Brock on 2026-12-29."""
    six = party()
    for p, lv, moves in zip(six, (1, 8, 4, 8, 2, 1), (["Growl", "Water Gun"], ["Peck", "Tail Whip", "Water Sport"], ["Scratch"], ["Leer", "Scratch", "Foresight"], ["Tackle"], ["Growl"])):
        p.level, p.move_names = lv, moves
    return six


def test_who_can_beat_the_boss_alone_at_the_lowest_level_is_trained_first():
    six = six_of_the_first_loss()
    ranked = order(six, "Brock", 14)
    assert ranked[0].species_name == "Bulbasaur" and win_level(ranked[0], "Brock", 14) == 10           # Vine Whip
    alone = [win_level(p, "Brock", 14) for p in ranked]
    assert alone == sorted(alone, key=lambda lv: lv or 99) and alone[-1] is None and not can_win(six, "Brock")
    assert best_now(six, "Brock")[0].species_name == "Sableye"                                         # today the L1 Wingull must not lead


def test_after_a_loss_the_gym_waits_until_the_team_can_win():
    six, book = six_of_the_first_loss(), journal()
    assert hr.train_first(book, six) == "" and "quest('brock')" in hr.block(book, six, "brock")          # no loss yet: try it
    book.data.update(boss_losses={"Brock": 1}, gym_losses={"6/2": 24})
    text = hr.block(book, six, "brock")
    assert "TRAIN FIRST" in text and "Bulbasaur L2 leads and trains to L10" in text and "Viridian City" in text and "call quest('brock')" not in text
    six[4].level, six[4].move_names = 10, ["Tackle", "Leech Seed", "Vine Whip"]
    assert can_win(six, "Brock") and hr.train_first(book, six) == ""
    six[4].level, six[4].move_names = 2, ["Tackle"]
    six[2].level, six[5].level = 12, 5                                                                                    # the estimate still says no, but a lot was trained
    assert not can_win(six, "Brock") and hr.train_first(book, six) == "" and hr.train_first(journal("Brock"), six) == ""


def test_skipped_trainers_are_fought_after_the_badge():
    reader = NS(read_flag=lambda f: False, read_party=party, read_dex_national_ids=lambda: [])
    book = journal("Brock")
    book.data["skipped_trainers"] = [1382, 1383]
    assert "sweep Viridian Forest" in boosters(reader, book)
    assert "sweep" not in boosters(reader, NS(data={**book.data, "gyms_beaten": []}))


def test_shiny_and_legendary_are_always_caught():
    assert hr.always_catch(NS(is_shiny=True, species_id=16)) and hr.always_catch(NS(is_shiny=False, species_id=144)) and not hr.always_catch(NS(is_shiny=False, species_id=16))
    assert catch_policy.evaluate(party(), 144, 50, dex_owned=True).catch


def test_leech_seed_stays_and_explosion_is_never_learned():
    moves = ["Tackle", "Leech Seed", "Vine Whip", "Razor Leaf"]
    assert choose_move_to_forget(moves, "Body Slam", ("GRS",)) != 1
    assert choose_move_to_forget(["Tackle", "Growl", "Rock Throw", "Harden"], "Explosion", ("RCK",)) is None
    assert choose_move_to_forget(["Leech Seed", "Growl", "Vine Whip", "Razor Leaf"], "Toxic", ("GRS",)) == 1


def test_a_bad_type_alone_asks_for_no_switch(monkeypatch):
    six = [NS(species_id=1, species_name="Bulbasaur", nickname="", level=20, move_names=["Tackle"], pp=[35], current_hp=50, max_hp=50, status="", personality=1),
           NS(species_id=7, species_name="Squirtle", nickname="", level=20, move_names=["Water Gun"], pp=[25], current_hp=50, max_hp=50, status="", personality=2)]
    foe = Foe("Charmander", ("FIR",), 20)
    assert better_matchup(six, 1, foe=foe) == ""
    monkeypatch.setenv("LOCK_TEAM", "false")
    assert "Squirtle" in better_matchup(six, 1, foe=foe)


def test_the_prompt_allows_status_moves_and_wild_fights():
    from knowledge import system_prompt
    from inspect import getsource
    text = locked_team_prompt.lock(getsource(system_prompt.build_system_prompt), levels=True)
    assert "use ONE at most" not in text and "chip damage" not in text and "Leech Seed + Toxic" in text
    assert "2× type advantage" not in text and "fight them" in text and "The \"Party vs" in text
