"""Battle roster + switch-in matchups (#246): the whole party against the current foe, fainted ones marked (no emulator)."""
from game.state import PokemonStatus
from knowledge.matchup import better_matchup, best_attack, foe_hit, foe_pressure, label, my_speed, roster, switch_options


def mon(species, sid, hp, mx, moves=(), nick="", level=10):
    names = list(moves) + [""] * (4 - len(moves))
    return PokemonStatus(slot=0, level=level, current_hp=hp, max_hp=mx, status="healthy", species_id=sid, species_name=species,
                         nickname=nick, move_names=names, pp=[20 if n else 0 for n in names])


# the party from a watched run: a fainted Ivysaur in slot 1 while Kakuna fights an Ekans
IVY = mon("IVYSAUR", 2, 0, 50, ["Vine Whip", "Tackle"], level=16)
PIKA = mon("PIKACHU", 25, 0, 21, ["Thunder Shock"], nick="Zappy Boy", level=6)
KAK = mon("KAKUNA", 14, 16, 25, ["Poison Sting", "Harden"], nick="Sir Wiggle", level=8)
PID = mon("PIDGEY", 16, 7, 22, ["Gust", "Tackle"], nick="Sky High", level=6)


def test_roster_marks_fainted_and_active_and_scores_the_rest():
    line = roster([IVY, PIKA, KAK, PID], active_species=14, foe_name="EKANS", foe_level=11)
    assert "1 Ivysaur L16 FAINTED" in line and "Zappy Boy(Pikachu) L6 FAINTED" in line
    assert "3 Sir Wiggle(Kakuna) L8 ACTIVE HP 16/25" in line
    assert "4 Sky High(Pidgey) L6 HP 7/22" in line and "FAINTED ones cannot be switched in" in line
    assert roster([KAK], 14, "EKANS") == ""                            # nobody to compare with


def test_pressure_and_best_attack_use_real_types():
    assert foe_pressure(("POI",), mon("PIDGEY", 16, 5, 5)) == 1          # Normal/Flying takes Poison neutrally
    assert foe_pressure(("POI",), mon("PIKACHU", 25, 5, 5)) == 1
    assert foe_pressure(("FLY",), mon("BULBASAUR", 1, 5, 5)) == 2        # Grass/Poison hit by Flying: ×2 (Grass), Poison ×1
    move, mult = best_attack(PID, ("BUG", "POI"), 9)
    assert move == "Gust" and mult == 2                                  # Flying vs Bug ×2


def test_better_matchup_names_the_switch_only_when_it_is_clearly_better():
    # Poison Sting is resisted by Poison Ekans (×0.5) and Pidgey hits it neutrally without being hurt: switch
    fit_pid = mon("PIDGEY", 16, 20, 22, ["Gust", "Tackle"], nick="Sky High", level=6)
    assert better_matchup([IVY, PIKA, KAK, PID], 14, "EKANS", 11) == ""            # 7/22 is too hurt to be offered
    tip = better_matchup([IVY, PIKA, KAK, fit_pid], 14, "EKANS", 11)
    assert "switch_pokemon('Sky High')" in tip and "Poison Sting) is ×0.5" in tip
    # an Electric attacker against Rock/Ground Onix: immune AND the foe's Ground hits it ×2 — Bulbasaur's Vine Whip is ×4
    pika = mon("PIKACHU", 25, 20, 20, ["Thunder Shock"], nick="Zappy Boy")
    bulb = mon("BULBASAUR", 1, 30, 30, ["Vine Whip"])
    tip = better_matchup([pika, bulb], 25, "ONIX", 12)
    assert "switch_pokemon('BULBASAUR')" in tip and "Vine Whip ×4" in tip and "×0" in tip
    assert better_matchup([pika, bulb], 1, "ONIX", 12) == ""                       # the best mon is already out
    hurt = mon("BULBASAUR", 1, 2, 30, ["Vine Whip"])
    assert better_matchup([pika, hurt], 25, "ONIX", 12) == ""                      # too hurt to be offered
    assert better_matchup([IVY, PIKA, KAK, PID], 14, "CATERPIE", 9) == ""          # a fair fight: no needless free hit


def test_switch_options_lists_only_the_living_and_not_the_active():
    out = switch_options([IVY, PIKA, KAK, PID], active_species=14)
    assert out == "Can switch to: 4:Sky High(Pidgey) (L6, HP 7/22)"
    assert switch_options([IVY, PIKA], 14) == "Nobody else is able to fight."
    assert label(mon("RATTATA", 19, 1, 1)) == "Rattata"


def test_roster_labels_are_valid_switch_targets():
    """The model copies 'Sir Wiggle(Kakuna)' from the roster line straight into switch_pokemon."""
    from knowledge.targets import resolve_mon
    party = [IVY, PIKA, KAK, PID]
    for p in party:
        assert resolve_mon(label(p), party).index == party.index(p)


# ── speed, real foe moves, abilities, KO risk, low-HP advice ────────────────────────────────────────────────────
from knowledge.matchup import Foe, low_hp_advice                      # noqa: E402


def stat_mon(species, sid, hp, mx, moves, stats, nick="", level=10, status="healthy"):
    m = mon(species, sid, hp, mx, moves, nick=nick, level=level)
    m.stats, m.status = stats, status
    return m


def test_known_foe_moves_replace_the_stab_guess():
    pid = mon("PIDGEY", 16, 20, 22, ["Gust"])
    assert foe_pressure(("ELE",), pid) == 2                                    # no moves known: STAB guess, Electric vs Flying
    assert foe_pressure(("ELE",), pid, ("Thunder Shock",)) == 2
    assert foe_pressure(("ELE",), pid, ("Quick Attack", "Growl")) == 1         # an Electric mon that only knows Quick Attack: ×1


def test_levitate_makes_ground_moves_count_as_immune():
    dig = mon("SANDSHREW", 27, 20, 20, ["Earthquake", "Tackle"], level=30)
    assert best_attack(dig, ("POI",), 20) == ("Earthquake", 2.0)               # Ground is super effective on Poison…
    assert best_attack(dig, ("POI",), 20, foe_ability=26) == ("Tackle", 1.0)   # …until Levitate makes it do nothing
    line = roster([dig, KAK], 27, foe=Foe(name="KOFFING", level=20, ability=26))
    assert "Levitate: Ground moves do nothing" in line


def test_speed_shows_in_the_roster_and_paralysis_halves_it():
    fast = stat_mon("PIDGEY", 16, 20, 22, ["Gust"], (22, 10, 10, 30, 8, 8))
    slow = stat_mon("KAKUNA", 14, 20, 25, ["Poison Sting"], (25, 8, 12, 5, 6, 6))
    foe = Foe(name="EKANS", level=10, speed=20)
    line = roster([slow, fast], 14, foe=foe)
    assert "Pidgey L10 HP 20/22 — Gust ×1, takes ×1, outspeeds" in line and "ACTIVE HP 20/25" in line and "outsped" in line
    assert my_speed(stat_mon("PIDGEY", 16, 5, 5, [], (5, 1, 1, 30, 1, 1), status="paralyzed")) == 15


def test_foe_hit_uses_the_gen3_formula_and_physical_special_split():
    # L20 Raticate-like Normal attacker, Atk 40, Tackle (35): (2*20//5+2)=10 → 10*35*40//30//50+2 = 11, no STAB for a Pidgey-typed mon vs ...
    foe = Foe(name="RATICATE", level=20, attack=40, sp_attack=30, moves=("Tackle", "Growl"))
    target = stat_mon("PIDGEY", 16, 20, 22, ["Gust"], (22, 10, 30, 20, 8, 25))
    assert foe_hit(foe, target) == 10 * 35 * 40 // 30 // 50 + 2 + (10 * 35 * 40 // 30 // 50 + 2) // 2     # STAB ×1.5, Normal ×1 vs Pidgey
    assert foe_hit(Foe(name="RATICATE"), target) is None                       # nothing known → no guess
    assert foe_hit(foe, mon("PIDGEY", 16, 5, 5)) is None                        # our stats unknown


def test_low_hp_advice_ko_risk_switch_and_heal():
    foe = Foe(name="RATICATE", level=20, hp=40, max_hp=40, attack=40, sp_attack=30, speed=40, moves=("Tackle",))
    weak = stat_mon("KAKUNA", 14, 6, 25, ["Poison Sting"], (25, 8, 12, 5, 6, 6), nick="Sir Wiggle")
    ok = stat_mon("PIDGEY", 16, 22, 22, ["Gust"], (22, 10, 30, 20, 8, 25), nick="Sky High")
    tip = low_hp_advice([weak, ok], 14, foe, heals=[("Potion", 20), ("Super Potion", 50)], wild=True)
    assert "Low HP: Sir Wiggle(Kakuna) 6/25" in tip and "enough to KO it" in tip
    assert "switch_pokemon('Sky High')" in tip and "only way to keep this one alive" in tip
    assert "use_item('Super Potion')" in tip and "survives the hit" in tip and "flee_battle()" in tip
    assert "use_item('Potion')" not in tip                                      # a plain Potion (+20) would not outlast a 37 hit
    weaker = stat_mon("KAKUNA", 14, 6, 25, ["Poison Sting"], (25, 8, 12, 5, 6, 6))
    assert "would not survive" in low_hp_advice([weaker, ok], 14, Foe(**{**foe.__dict__, "attack": 400}), heals=[("Potion", 20)])
    healthy = stat_mon("KAKUNA", 14, 25, 25, ["Poison Sting"], (25, 8, 12, 5, 6, 6))
    assert low_hp_advice([healthy, ok], 14, foe) == ""                         # healthy and not in danger: silence


def test_low_hp_advice_prefers_finishing_a_nearly_dead_foe_when_faster():
    foe = Foe(name="RATTATA", level=5, hp=2, max_hp=20, attack=10, sp_attack=8, speed=10, moves=("Tackle",))
    me = stat_mon("PIDGEY", 16, 3, 22, ["Gust"], (22, 10, 10, 30, 8, 8))
    tip = low_hp_advice([me, KAK], 16, foe)
    assert "use_move('Gust') may finish it first" in tip


def test_low_hp_advice_while_trapped_offers_no_switch_and_no_flee():
    """A trapping move (Wrap/Mean Look…) makes the game refuse a switch and a run; a watched run was told to switch six times while trapped and failed each one."""
    foe = Foe(name="RATICATE", level=20, hp=40, max_hp=40, attack=40, sp_attack=30, speed=40, moves=("Tackle",))
    weak = stat_mon("KAKUNA", 14, 6, 25, ["Poison Sting"], (25, 8, 12, 5, 6, 6), nick="Sir Wiggle")
    ok = stat_mon("PIDGEY", 16, 22, 22, ["Gust"], (22, 10, 30, 20, 8, 25), nick="Sky High")
    tip = low_hp_advice([weak, ok], 14, foe, heals=[("Super Potion", 50)], wild=True, trapped=True)
    assert "switch_pokemon" not in tip and "flee_battle" not in tip and "use_item('Super Potion')" in tip
    assert "switch_pokemon('Sky High')" in low_hp_advice([weak, ok], 14, foe, heals=[("Super Potion", 50)], wild=True)


# ── a locked team: hold on or switch, by the damage both ways and not by the types alone (the player, 2026-12-31) ─────────────────────────────────────────────

def _fighter(name, sid, level, *moves, hp=1.0):
    from types import SimpleNamespace as NS
    from knowledge.training_order import _stats
    full = _stats(sid, level)[0]
    return NS(species_name=name, species_id=sid, nickname="", level=level, current_hp=int(full * hp), max_hp=full, move_names=list(moves), pp=[10] * len(moves), status="", stats=(), personality=sid,
              is_egg=False)


def _grass_foe(level=22):
    from knowledge.matchup import Foe
    return Foe(name="Ivysaur", level=level, hp=60, max_hp=60, moves=("Razor Leaf", "Tackle"))


def test_who_takes_double_but_wins_first_stays():
    from knowledge.matchup import hold_or_switch
    party = [_fighter("Goldeen", 118, 60, "Peck"), _fighter("Wingull", 309, 40, "Wing Attack")]
    said = hold_or_switch(party, 0, _grass_foe())
    assert said.startswith("STAY IN (computed): Goldeen takes ×2, but Peck ×2")


def test_who_would_lose_makes_way_for_the_one_that_wins():
    from knowledge.matchup import hold_or_switch
    party = [_fighter("Cubone", 104, 20, "Bone Club"), _fighter("Sandshrew", 27, 7, "Scratch"), _fighter("Wingull", 309, 40, "Wing Attack")]
    said = hold_or_switch(party, 0, _grass_foe())
    assert "switch_pokemon('3') = Wingull L40: Wing Attack ×2" in said and "Cubone L20 would lose" in said
    party[2].current_hp = 5                                          # it would not even survive the free hit
    assert hold_or_switch(party, 0, _grass_foe()) == ""


def test_a_neutral_fight_that_is_won_needs_no_word():
    from knowledge.matchup import hold_or_switch
    assert hold_or_switch([_fighter("Sableye", 322, 45, "Night Shade"), _fighter("Wingull", 309, 40, "Wing Attack")], 0, _grass_foe(12)) == ""


def test_the_helper_is_never_named_while_one_of_the_six_can_fight(monkeypatch):
    from types import SimpleNamespace as NS
    from game.menu import _healthy_roster
    from knowledge import house_rules as hr
    from knowledge.matchup import hold_or_switch, switch_options
    party = [_fighter("Cubone", 104, 20, "Bone Club", hp=0), _fighter("Goldeen", 118, 30, "Peck"), _fighter("Sandshrew", 27, 7, "Scratch"), _fighter("Bulbasaur", 1, 50, "Cut")]
    monkeypatch.setattr(hr, "_main", {104, 118, 27})
    reader = NS(read_party=lambda: party, read_enemy_lead=lambda: NS(species_name="Ivysaur", species_id=2, level=22, current_hp=36, max_hp=61),
                read_foe_battler=lambda: {"moves": ("Razor Leaf", "Tackle"), "speed": 0, "attack": 0, "sp_attack": 0, "ability": 0})
    text = _healthy_roster(reader)
    assert "Bulbasaur" not in text and "Goldeen" in text and "BEST AGAINST" in text
    assert "Bulbasaur" not in switch_options(party, 104, 0) and "Bulbasaur" not in hold_or_switch(party, 2, _grass_foe())
    for p in party[:3]:
        p.current_hp = 0
    assert "Bulbasaur" not in _healthy_roster(reader) and "Bulbasaur" not in switch_options(party, 104, 0)          # also as the last one standing


# ── who starts against a trainer of a gym ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_best_against_the_trainers_own_team_starts():
    from knowledge.training_order import lead_against
    team = ((43, 22, ("Absorb", "Acid")), (2, 22, ("Razor Leaf", "Tackle")))
    party = [_fighter("Cubone", 104, 24, "Bone Club"), _fighter("Sandshrew", 27, 7, "Scratch"), _fighter("Wingull", 309, 26, "Wing Attack")]
    assert lead_against(party, team).species_name == "Wingull"
    party[2].current_hp = 1
    assert lead_against(party, team).species_name == "Cubone"
    assert lead_against([], team) is None and lead_against(party, ()) is None


def test_of_two_about_as_good_the_one_to_be_trained_starts():
    from knowledge.training_order import lead_against
    a, b = _fighter("Wingull", 309, 40, "Wing Attack"), _fighter("Sableye", 322, 45, "Night Shade")
    team = ((43, 12, ("Absorb",)),)
    assert lead_against([b, a], team, ranked=[a, b]) is a and lead_against([b, a], team, ranked=[b, a]) is b


def test_a_fixed_damage_is_its_own_number():
    from knowledge.training_order import _stats, hits
    assert hits(322, {"Night Shade"}, 28, 44, 22, ("Acid",))[0] == 28 / _stats(44, 22)[0]
    assert hits(322, {"Night Shade"}, 28, 19, 22, ("Tackle",))[0] == 0                # Rattata, a Normal type
