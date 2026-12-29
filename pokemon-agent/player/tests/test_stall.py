"""Winning by waiting: Leech Seed and poison (knowledge/stall.py)."""
import pytest

from knowledge import stall
from knowledge.battle import battle_summary
from knowledge.stall import FoeState, advice, best, openings, play, value
from knowledge.training_order import beaten

ROCK, GRASS, POISON = ("ROC", "GRD"), ("GRS",), ("POI",)
SEEDER = ["Leech Seed", "Poison Powder", "Leer"]


def test_an_untouched_pokemon_wins_without_one_attack():
    """Seen in the game on 2026-12-29: Sableye seeded and poisoned Brock's Geodude, then used Leer; it was down on turn 6 and Sableye had lost nothing."""
    hp, foe, turns = play(1.0, FoeState(), 0.0, 0.0, True, 1.0, ("Leech Seed", "Poison Powder"))
    assert foe.left <= 0 and hp == 1.0 and turns in (5, 6)
    assert value(play(1.0, FoeState(), 0.0, 0.0, True, 1.0)) == -1.0                      # waiting without a drain does nothing


def test_toxic_grows_and_the_seed_heals():
    toxic = play(1.0, FoeState(), 0.0, 0.0, True, 1.0, ("Toxic",))[2]
    assert toxic < play(1.0, FoeState(), 0.0, 0.0, True, 1.0, ("Poison Powder",))[2]
    assert play(0.5, FoeState(seeded=True), 0.0, 0.1, True, 1.0)[0] > 0.5 > play(0.5, FoeState(), 0.0, 0.1, True, 1.0, turns=4)[0]


def test_immune_types_and_statuses_are_not_planned():
    assert openings(SEEDER, GRASS, FoeState()) == [(), ("Poison Powder",)] and openings(SEEDER, POISON, FoeState()) == [(), ("Leech Seed",)]
    assert openings(SEEDER, ROCK, FoeState(seeded=True, status="poison")) == [()] and openings(SEEDER, ROCK, FoeState(status="other")) == [(), ("Leech Seed",)]
    assert [stall.status_of(s) for s in ("healthy", "poisoned", "badly_poisoned", "burned", "asleep (2 turns)")] == ["", "poison", "toxic", "poison", "other"]


def test_a_foe_that_hits_hard_is_attacked():
    assert best(1.0, FoeState(), 0.5, 0.4, True, 1.0, SEEDER, ROCK)[0] == ()
    assert advice("ONIX", 1.0, FoeState(), 0.5, 0.4, True, 1.0, SEEDER, ROCK) == ""


def test_the_battle_line_plans_then_holds_and_nothing_argues_with_it():
    plan = advice("GEODUDE", 1.0, FoeState(), 0.0, 0.05, True, 1.0, SEEDER, ROCK, "CUBONE", 0.01)
    assert plan.startswith("STALL PLAN: Leech Seed, then Poison Powder") and "use_move('Leech Seed')" in plan and "switch_pokemon('CUBONE')" in plan
    assert "Now: use_move('Poison Powder')" in advice("GEODUDE", 1.0, FoeState(0.9, True), 0.0, 0.0, True, 1.0, SEEDER, ROCK)      # seeded: go on
    hold = advice("GEODUDE", 1.0, FoeState(0.6, True, "poison"), 0.0, 0.05, True, 1.0, SEEDER, ROCK)
    assert hold.startswith("HOLD ON") and "waiting alone beats it" in hold
    text = battle_summary(["Leech Seed", "Leer"], "GEODUDE", 1.0, [10, 10], opponent_status="poisoned", stall=hold)
    assert hold in text and "NO ATTACKING MOVE" not in text and "do NOT use a" not in text
    assert "NO ATTACKING MOVE" in battle_summary(["Leech Seed", "Leer"], "GEODUDE", 1.0, [10, 10])
    assert "Best move" not in battle_summary(["Leech Seed", "Tackle"], "GEODUDE", 1.0, [10, 10], stall=plan)


@pytest.mark.parametrize("moves, wins", [(("Leer",), False), (("Leech Seed", "Poison Powder", "Leer"), True)])
def test_the_training_estimate_counts_it(moves, wins):
    assert (beaten(((322, moves, 14, 14),), "Brock") >= 1) is wins                        # Sableye, no attack: Geodude's Tackle cannot touch it


def test_a_foe_whose_moves_are_unknown_gets_no_plan():
    """Brock's second Pokémon read as one without moves, and waiting in front of Onix looked safe."""
    from types import SimpleNamespace as NS
    from agent.observation import _stall_line
    me = NS(species_id=322, species_name="Sableye", level=8, hp_percent=1.0, current_hp=28, max_hp=28)
    onix = NS(species_id=95, species_name="Onix", level=14, current_hp=33, max_hp=33, status="healthy", move_names=[""] * 4)

    def line(moves, hp=1.0):
        me.hp_percent = hp
        reader = NS(is_seeded=lambda b: False, read_foe_battler=lambda: {"moves": moves} if moves else {})
        return _stall_line(NS(reader=reader, state=NS(party=[me])), me, 0, SEEDER, [10, 35, 30], None, onix, False)
    assert line(()) == ""
    assert "the foe is down" not in line(("Tackle", "Bind", "Rock Tomb"))                 # Rock Tomb took 11 of its 28 HP: it lost that fight
    assert "the foe is down" in line(("Tackle", "Bind"))                                  # Normal moves cannot touch a Ghost
