"""A new plan for every try against a gym leader: made from the turns of the lost battles, never the same twice; and no forced training once everybody strong enough is at the cap (2027-01-01)."""
from types import SimpleNamespace as NS

import pytest

from agent import boss_try
from game.constants import SPECIES_NAMES
from knowledge import boss_plan, house_rules
from knowledge.training_order import foes

IDS = {n.title(): i for i, n in SPECIES_NAMES.items()}
VICTREEBEL, TANGELA, VILEPLUME = 0, 1, 2


def mon(name, level, *moves, pid=0, hp=80):
    return NS(species_name=name, species_id=IDS[name], level=level, move_names=list(moves), pp=[15] * len(moves), current_hp=hp, max_hp=80, personality=pid or IDS[name], nickname="", status="", stats=(),
              is_egg=False)


def team():
    return [mon("Marowak", 29, "Brick Break", "Bonemerang", "Headbutt"), mon("Ivysaur", 29, "Razor Leaf", "Poison Powder", "Leech Seed"), mon("Sableye", 29, "Night Shade", "Astonish"),
            mon("Pelipper", 29, "Shock Wave", "Wing Attack"), mon("Goldeen", 16, "Peck"), mon("Sandshrew", 15, "Scratch")]


def ltm(tries=(), lost=1, **more):
    return NS(data={"gyms_beaten": ["Brock", "Misty", "Lt. Surge"], "boss_losses": {"Erika": lost}, "boss_tries": list(tries), "gym_losses": {"10/16": 147}, **more})


@pytest.fixture(autouse=True)
def rules(monkeypatch):
    for name in ("LEVEL_CAP", "LOCK_TEAM", "NO_PACING"):
        monkeypatch.setenv(name, "true")
    for name, value in (("_main", {p.personality for p in team()}), ("_away", []), ("_resting", set()), ("_pupils", 0), ("_top", 29), ("_cleared", False)):
        monkeypatch.setattr(house_rules, name, value)
    for name in ("_plan", "_key", "_live"):
        monkeypatch.setattr(boss_plan, name, None)
    monkeypatch.setattr(boss_plan, "_tries", [])
    monkeypatch.setattr(boss_plan, "_picked", [None, None])


def attempt(*rows):
    return {"boss": "Erika", "rows": [list(r) for r in rows]}


def turns(name, place, move, gave, got, end=0, n=1):
    return [(IDS[name], place, move, gave, got, 0)] * (n - 1) + [(IDS[name], place, move, gave, got, end)]


def test_nothing_lost_no_plan():
    assert boss_plan.make(ltm(lost=0), team(), "Erika") is None
    assert boss_plan.make(ltm(), team(), "Champion Blue") is None


def test_the_plan_leaves_the_weak_ones_out_and_names_moves_they_have():
    plan = boss_plan.make(ltm(), team(), "Erika")
    used = {w for who in plan["who"].values() for w in who}
    assert used and not used & {IDS["Goldeen"], IDS["Sandshrew"]}
    assert plan["lead"] == next(iter(plan["who"].values()))[0] and "try 2" in plan["text"] and "LAST TRY" not in plan["text"]


def test_a_plan_that_lost_is_never_made_again():
    seen, tries = set(), []
    for n in range(6):
        plan = boss_plan.make(ltm(tries, lost=n + 1), team(), "Erika")
        opened = tuple((place, who[0]) for place, who in plan["who"].items())
        assert frozenset(opened) not in seen
        seen.add(frozenset(opened))
        tries.append(attempt(*((who, place, "Tackle", 0.3, 0.5, 0) for place, who in opened)))


def test_every_way_tried_the_oldest_may_come_again():
    two = team()[:1]
    tries = [attempt(*turns("Marowak", VICTREEBEL, "Bonemerang", 0.5, 1.0, 1))]
    assert boss_plan.make(ltm(tries), two, "Erika")["who"][VICTREEBEL] == [IDS["Marowak"]]


def test_what_the_battle_showed_changes_the_plan():
    """The watched battle: Ivysaur took 5% of Vileplume a turn, Pelipper most of it; on Tangela it was the other way round."""
    tries = [attempt(*turns("Marowak", VICTREEBEL, "Bonemerang", 0.6, 0.1, 2, n=2), *turns("Ivysaur", VILEPLUME, "Razor Leaf", 0.06, 0.2, 1, n=6),
                     *turns("Pelipper", VILEPLUME, "Wing Attack", 0.45, 0.35, 1, n=2), *turns("Pelipper", TANGELA, "Wing Attack", 0.2, 0.5, 1, n=2), *turns("Ivysaur", TANGELA, "Razor Leaf", 0.27, 0.03, n=3))]
    plan = boss_plan.make(ltm(tries), team(), "Erika")
    assert plan["who"][VILEPLUME][0] == IDS["Pelipper"] and plan["who"][TANGELA][0] != IDS["Pelipper"]
    assert "THE LAST TRY: Victreebel: Marowak (Bonemerang) beat it." in plan["text"] and "Ivysaur (Razor Leaf) took 36% and fainted" in plan["text"]


def test_the_estimate_follows_the_turns_that_were_seen():
    ivy, foe = team()[1], foes("Erika")[VILEPLUME]
    deal, take, *_ = boss_plan.pair(ivy, VILEPLUME, foe, [])
    less, _take, *_ = boss_plan.pair(ivy, VILEPLUME, foe, [attempt(*turns("Ivysaur", VILEPLUME, "Razor Leaf", 0.0, take, n=5))])
    assert less < deal
    _deal, last, *_ = boss_plan.pair(ivy, VILEPLUME, foe, [attempt(*turns("Ivysaur", VILEPLUME, "Poison Powder", 0.0, take / 4, 1))])
    assert last == pytest.approx(take)                                         # the last hit took only what was left: no reason to think that it hits softly
    same, *_ = boss_plan.pair(ivy, VILEPLUME, foe, [attempt(*turns("Ivysaur", VILEPLUME, "Poison Powder", 0.0, take, n=4))])
    assert same == pytest.approx(deal)                                         # a status move says nothing about the attack


def test_a_heal_is_counted_on_top():
    tries = [attempt(*turns("Marowak", VICTREEBEL, "Bonemerang", 0.4, 0.1), *turns("Marowak", VICTREEBEL, "Bonemerang", -0.2, 0.1))]
    assert boss_plan.heals(tries, VICTREEBEL) == pytest.approx(0.6) and boss_plan.heals(tries, TANGELA) == 0
    assert "healed by the leader 1x" in boss_plan.lesson(team(), foes("Erika"), tries[0])


def battle(left=(1.0, 1.0, 1.0), foe=VICTREEBEL, rows=()):
    boss_plan.set_live(417, foe, left, rows)


def force(who):
    boss_plan._plan = {"boss": "Erika", "who": {k: [IDS[n] for n in v] for k, v in who.items()}, "lead": 0, "text": ""}


def test_in_the_battle_the_plan_speaks_and_the_rest_is_silent():
    from knowledge.matchup import Foe, hold_or_switch
    force({VICTREEBEL: ["Marowak"], VILEPLUME: ["Pelipper"], TANGELA: ["Ivysaur"]})
    assert boss_plan.advice(team(), 0) == "" and not boss_plan.live()
    battle((0.0, 1.0, 1.0), VILEPLUME)
    said = hold_or_switch(team(), 0, Foe("Vileplume", 29, 80, 80))
    assert said.startswith("PLAN: Vileplume is for switch_pokemon('4') = Pelipper L29 (Wing Attack)") and "changed" not in said
    assert boss_plan.elsewhere(team(), 0) and not boss_plan.elsewhere(team(), 3)
    assert boss_plan.advice(team(), 3).startswith("PLAN: stay in, Pelipper")
    battle((0.0, 1.0, 1.0), TANGELA)
    assert "switch_pokemon('4')" in boss_plan.send_in(team(), IDS["Vileplume"])
    boss_plan.set_live()
    assert not boss_plan.live() and boss_plan.send_in(team()) == ""


def test_a_plan_that_no_longer_fits_is_left():
    force({VILEPLUME: ["Pelipper"]})
    battle((0.0, 0.0, 1.0), VILEPLUME)
    party = team()
    party[3].current_hp = 0
    said = boss_plan.send_in(party)
    assert said and "Pelipper" not in said and "the plan has changed" in said


def test_with_the_set_style_a_change_for_the_next_foe_costs_a_hit(monkeypatch):
    four, enemy = team()[:4], foes("Erika")
    tries = [attempt(*turns("Marowak", VICTREEBEL, "Bonemerang", 0.9, 0.05, 2, n=3))]
    value = {}
    for style in ("shift", "set"):
        monkeypatch.setenv("BATTLE_STYLE", style)
        value[style] = boss_plan.search(four, enemy, tries)[0]
    assert value["set"] < value["shift"]


def test_the_weak_ones_and_helpers_are_no_choice_while_others_stand():
    force({VILEPLUME: ["Pelipper"]})
    battle((0.0, 0.0, 1.0), VILEPLUME)
    party = [*team()[:5], mon("Bulbasaur", 60, "Cut", "Tackle")]
    for p in party[:5]:
        p.current_hp = 0
    assert boss_plan.pick(party, None) is None                                 # only the HM helper stands: the battle is over (team_out)


def test_a_weak_one_comes_in_only_when_nobody_else_stands():
    force({VILEPLUME: ["Pelipper"]})
    battle((0.0, 0.0, 1.0), VILEPLUME)
    party = team()
    for i in (0, 1, 3):
        party[i].current_hp = 0
    party[2].current_hp = 5
    assert boss_plan.pick(party, 2)[0] == 2 and boss_plan.pick(party, None)[0] == 2
    party[2].current_hp = 0
    assert boss_plan.pick(party, None)[0] in (4, 5)


# ── the turns written down ───────────────────────────────────────────────────────
def look(who, foe, hp, left):
    return {"who": who, "foe": foe, "hp": hp, "left": left}


def test_a_turn_a_switch_and_a_faint_before_the_own_move():
    a = look(1, 0, {1: 1.0, 2: 1.0}, [1.0, 1.0])
    assert boss_try._row(a, look(1, 0, {1: 0.7, 2: 1.0}, [0.4, 1.0]), ["Tackle"]) == [1, 0, "Tackle", 0.6, 0.3, 0]
    assert boss_try._row(a, look(1, 1, {1: 0.7, 2: 1.0}, [0.0, 1.0]), ["Tackle"]) == [1, 0, "Tackle", 1.0, 0.3, 2]
    assert boss_try._row(a, look(2, 0, {1: 1.0, 2: 0.6}, [1.0, 1.0]), []) == [2, 0, "", 0.0, 0.4, 0]                    # switched in, and hit
    assert boss_try._row(a, look(2, 0, {1: 0.0, 2: 1.0}, [1.0, 1.0]), []) == [1, 0, "", 0.0, 1.0, 1]
    assert boss_try._row(a, a, []) is None


def test_two_of_the_leaders_pokemon_may_have_the_same_personality():
    out = [NS(species_id=IDS[n], level=lv, personality=7, current_hp=hp, max_hp=80) for n, lv, hp in (("Victreebel", 29, 0), ("Tangela", 24, 60), ("Vileplume", 29, 80))]
    assert boss_plan.place_of(out[2], out) == VILEPLUME
    twins = [NS(species_id=IDS["Koffing"], level=37, personality=7, current_hp=hp, max_hp=80) for hp in (0, 50)]
    assert boss_plan.place_of(twins[1], twins) == 1


def test_only_the_next_leaders_battles_are_kept():
    journal = ltm([{"boss": "Brock", "rows": [[1, 0, "Tackle", 1, 1, 1]]}])
    for _ in range(boss_plan.KEEP + 3):
        boss_try.keep(journal, attempt(*turns("Marowak", 0, "Bonemerang", 0.5, 1.0, 1)), "Erika")
    boss_try.keep(journal, {"boss": "Koga", "rows": [[1, 0, "", 0, 0, 0]]}, "Erika")
    assert len(journal.data["boss_tries"]) == boss_plan.KEEP and {t["boss"] for t in journal.data["boss_tries"]} == {"Erika"}


# ── training or fighting: the model's choice ─────────────────────────────────────
def test_everybody_strong_at_the_cap_no_training_is_forced():
    party = team()
    assert [p.species_name for p in house_rules.settled(ltm(), party)] and house_rules.train_first(ltm(), party) == "" and not house_rules.gym_run(ltm(), party)
    text = house_rules.block(ltm(), party, "erika")
    assert "YOUR CHOICE after the loss to Erika" in text and "quest('erika')" in text and "Goldeen L16" in text and "- PLAN for try 2" in text and "TRAIN FIRST" not in text


def test_a_strong_one_with_room_still_trains_first():
    party = team()
    party[3].level = 26
    assert not house_rules.settled(ltm(), party) and house_rules.train_first(ltm(), party).startswith("TRAIN FIRST")
    few = [team()[0], team()[1], *[mon("Goldeen", 15, "Peck", pid=900 + i) for i in range(4)]]                         # two at the cap are no team
    house_rules._main.update(p.personality for p in few)
    assert not house_rules.settled(ltm(), few)


def test_without_a_loss_nothing_changes():
    fresh = ltm(lost=0)
    assert not house_rules.settled(fresh, team()) and house_rules.choice(fresh, team(), "erika") == "" and "PLAN for" not in house_rules.block(fresh, team(), "erika")
