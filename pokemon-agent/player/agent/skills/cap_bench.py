"""A Pokémon at the level cap waits in the PC while the others train, and comes back just before the boss: in the PC it gets no experience at all.

At a Pokémon Center the code puts the team right by itself (_team_at_pc): who is at the cap goes in, who is wanted again comes out. The way to a gym leader or the League first leads past the
PC when somebody still waits there (_complete_team). Where the PC can not take it (nobody else can fight, or nobody else knows its HM move) it stays, and cap_watch keeps it out of the fights."""
from agent.skills.base import log_once
from game.state import GameContext
from knowledge import cap_plan, hm_policy, house_rules
from knowledge.party import sick
from knowledge.story_bosses import Stage
from knowledge.tmhm import HM_MOVE_NAMES

PLATEAU_CENTER = (13, 0)


class CapBenchMixin:
    def _pc_bench_on(self) -> bool:
        return house_rules.level_rule() and house_rules.swaps_locked() and not self.nuzlocke and len(self.ltm.data.get("main_team") or []) == 6

    def _boss_place(self) -> tuple:
        """(town map, gym map) of the next boss; the Plateau's Center for the League."""
        from agent.skills.gymquest import GYMS
        who = house_rules.cap(self.ltm)[1]
        return next(((town, gym) for town, gym, leader, _b in GYMS.values() if leader == who), (PLATEAU_CENTER, None))

    def _at_boss(self) -> bool:
        """Is the boss next, with nothing to train first and his gym's trainers beaten, and is this his town?"""
        party = self.reader.read_party()
        if house_rules.road_wait(self.ltm, party) or house_rules.train_first(self.ltm, party):
            return False
        town, gym = self._boss_place()
        here = tuple(self.reader.read_current_map())
        if here != gym and not self._way_open(gym) or self._gym_pupils():
            return False
        return self._in_boss_town()

    def _in_boss_town(self) -> bool:
        """In the next boss's town, his gym, or the town's Pokémon Center?"""
        from knowledge.map_graph import nearest_of_kind, node_for
        town, gym = self._boss_place()
        here = tuple(self.reader.read_current_map())
        if here in (town, gym):
            return True
        near = nearest_of_kind(node_for(*town, 0, 0), ("pokecenter",))
        return bool(near) and tuple(near[0]) == here

    def _gym_pupils(self) -> list:
        """The trainers of the next boss's gym who come before him: unbeaten, and somebody in the team can still use the experience. [] once they could not be reached."""
        from knowledge.objectives import GYM_MAPS
        from knowledge.sweeps import GYM_TRAINER_FLAGS
        if not self._pc_bench_on():
            return []
        gym = self._boss_place()[1]
        if gym not in GYM_MAPS or self._gym_order_told == gym:
            return []
        top = house_rules.cap(self.ltm)[0]
        if not any(p.level < top and not cap_plan.near(p.level, top) and not house_rules.is_helper(p) for p in self.reader.read_party()):
            return []
        return [f for f in GYM_TRAINER_FLAGS[GYM_MAPS.index(gym)] if not self.reader.read_flag(f)]

    def _count_pupils(self) -> None:
        """Tell the rules how many of them are left, while we are in the town."""
        try:
            house_rules.set_pupils(len(self._gym_pupils()) if self._pc_bench_on() and self._in_boss_town() else 0)
        except Exception:
            log_once("cap_bench.count_pupils", "cap_bench: could not count the gym's trainers (the prompt does not name them)")
            house_rules.set_pupils(0)

    def _hurt_before_leader(self) -> bool:
        """Back to the nurse before the next fight in the gym? For anything before the leader, for a status condition also between his trainers."""
        return self._pc_bench_on() and (bool(sick(self.reader.read_party())) or not self._gym_pupils() and self._party_needs_heal())

    def _way_open(self, gym) -> bool:
        """Vermilion's and Celadon's gyms stand behind a Cut tree: without Cut in the party or in the PC the boss is not next yet."""
        return gym not in hm_policy.CUT_GYMS or self._cut_at_hand()

    def _to_park(self) -> list:
        """Who should go into the PC now: at the cap, not needed for the boss yet, and somebody else has room to grow."""
        if not self._pc_bench_on():
            return []
        try:
            party, top = self.reader.read_party(), house_rules.cap(self.ltm)[0]
            full = [p for p in party if p.level >= top and not house_rules.is_helper(p)]
            if not full or not any(p.level < top and not house_rules.is_helper(p) for p in party) or self._at_boss() or self._stage_on():
                return []
            mate = self._escort(party, self._read_away(), top)
            return [p for p in full if (mate is None or p.personality != mate.personality) and not self._deposit_problem(party, party.index(p))]
        except Exception:
            log_once("cap_bench.to_park", "cap_bench: could not tell who should wait in the PC (nobody is moved)")
            return []

    def _park_first(self, wait: str) -> str:
        """Training comes first (`wait` says how): take who is at the cap to the PC right now, then say it."""
        if not self._to_park():
            return wait
        out = self._heal()
        return f"{out} {wait}" if self.reader.detect_context() != GameContext.IN_BATTLE else out

    def _wanted_back(self, gym=None) -> list:
        """Who should come out of the PC, the most wanted first. `gym`: the boss is next (his gym's map, or the League's)."""
        away, party = self._read_away(), self.reader.read_party()
        top = house_rules.cap(self.ltm)[0]
        full = [p for p in away if p.level >= top]
        if gym is None:
            mate = self._escort(party, away, top)
            return [p for p in away if p.level < top or mate is not None and p.personality == mate.personality] if len(party) < 6 else []
        if len(party) < 6 or self._strays(party, gym):
            return full + [p for p in away if p.level < top]
        return full if any(house_rules.is_helper(p) for p in party) else []

    def _strays(self, party, gym=None) -> list:
        """Who is not of the six and has no work here: caught while there was room in the party, or an HM helper whose work is done (before a gym leader: whose gym needs no Cut)."""
        others = [p for p in party if house_rules.is_helper(p)]
        if gym is None or isinstance(gym, Stage):
            need = self._hm_needed() if others else set()
            return [p for p in others if not need & set(p.move_names or [])]
        return [p for p in others if gym not in hm_policy.CUT_GYMS or "Cut" not in (p.move_names or [])]

    def _slot_of(self, mon) -> str:
        return str(next(i for i, p in enumerate(self.reader.read_party()) if p.personality == mon.personality) + 1)

    def _box_of(self, mon) -> str:
        at = next(m for m in self.reader.read_boxes() if m["personality"] == mon.personality)
        return f"{at['box'] + 1}:{at['slot']}"

    def _team_at_pc(self) -> str:
        """In a Pokémon Center: put the team right. A note for the model ('' = nothing to do)."""
        from knowledge.map_graph import MAP_KIND
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD or MAP_KIND.get(self.reader.read_current_map()) != "pokecenter":
            inside = MAP_KIND.get(self.reader.read_current_map()) == "pokecenter"
            self._pc_bench_failed, self._visit_counted = self._pc_bench_failed and inside, self._visit_counted and inside
            return ""
        if not self._visit_counted:
            self._visit_counted = True
            self._count_visit()
        if self._pc_bench_failed:
            return ""
        if self._at_boss():
            out = self._complete_team()
            self._pc_bench_failed = self._team_gap()
            return out
        notes, who = [], house_rules.cap(self.ltm)[1]
        for _ in range(8):
            party = self.reader.read_party()
            if stray := next(iter(self._strays(party)), None):
                out = self._pc_deposit(self._slot_of(stray), force=True)
                note = (f"The HM helper {stray.species_name} has done its work and went to the PC." if HM_MOVE_NAMES & set(stray.move_names or [])
                        else f"{stray.species_name} is not one of the six: it went to the PC.")
            elif park := next(iter(self._to_park()), None):
                out = self._pc_deposit(self._slot_of(park))
                note = f"LEVEL CAP: {park.species_name} L{park.level} waits in the PC, where it gets no experience. It comes back by itself before {who}."
            elif back := next(iter(self._wanted_back()), None):
                out = self._pc_withdraw(self._box_of(back))
                note = (f"{back.species_name} L{back.level} is back in the team." if back.level < house_rules.cap(self.ltm)[0] else
                        f"{back.species_name} L{back.level} comes along although it is at the cap: nobody else can finish the fights for the weak ones. It has room for a few shared wins.")
            else:
                break
            if not out.startswith(("Deposited", "Withdrew")):
                self._pc_bench_failed = True
                notes.append(out)
                break
            notes.append(note)
        self._read_away()
        self._road_lead()
        return " ".join(notes)

    def _complete_team(self, stage=None) -> str:
        """Before the boss (or `stage`, a boss of the story): fetch who waits in the PC, walking to the nearest one. '' = nobody was missing; else what happened (self._team_gap() says whether it worked)."""
        if not self._pc_bench_on():
            return ""
        notes, gym, foe = [], stage or self._boss_place()[1] or PLATEAU_CENTER, stage.who if stage else house_rules.cap(self.ltm)[1]
        for _ in range(8):
            back = next(iter(self._wanted_back(gym)), None)
            if back is None:
                break
            party = self.reader.read_party()
            if stray := next(iter(self._strays(party, gym)), None):
                out = self._pc_deposit(self._slot_of(stray), force=True)
            elif len(party) < 6:
                out = self._pc_withdraw(self._box_of(back))
                notes.append(f"{back.species_name} L{back.level} is back from the PC for {foe}.")
            else:                                                 # the Cut helper has to come along: the last in the training order makes room
                top = house_rules.cap(self.ltm)[0]
                rooted = {p.personality for p, xp in zip(party, self.reader.read_party_exp()) if xp == 0}
                rest = [p for p in party if p.level < top]
                leaver = hm_policy.leaver(rest, house_rules.training(self.ltm, rest), rooted)
                if leaver is None or house_rules.is_helper(leaver):
                    break
                out = self._pc_swap(self._slot_of(leaver), self._box_of(back), force=True)
                notes.append(f"{back.species_name} L{back.level} is back from the PC, {leaver.species_name} waits there while the HM helper is in the team.")
            if "Withdrew" not in out and not out.startswith("Deposited"):
                return out
        self._read_away()
        return " ".join(notes)

    def _team_gap(self, stage=None) -> bool:
        """Is somebody still in the PC who should be in the team for the boss (or `stage`, a boss of the story)?"""
        if stage:
            return self._pc_bench_on() and bool(self._wanted_back(stage))
        return self._pc_bench_on() and not self._gym_pupils() and bool(self._wanted_back(self._boss_place()[1] or PLATEAU_CENTER))

    # ── the rival on the S.S. Anne ───────────────────────────────────────────────
    def _road_tiles(self, here) -> set:
        """The tiles where the rival steps in, while he has to wait: walk_to goes round them."""
        return set(cap_plan.SHIP_RIVAL_TILES) if tuple(here) == cap_plan.SHIP_RIVAL_MAP and self._road_wait() else set()

    def _road_step(self, button: str) -> str:
        """Why this one step by hand is refused ('' = go)."""
        d = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}.get(button)
        if not d or self.reader.detect_context() != GameContext.OVERWORLD:
            return ""
        here = tuple(self.reader.read_current_map())
        if here != cap_plan.SHIP_RIVAL_MAP:
            return ""
        x, y = self.reader.read_player_pos()
        row = cap_plan.SHIP_RIVAL_TILES[0][1]
        near = y == row if d[0] else d[1] < 0 and y > row and any(x == tx for tx, _ty in cap_plan.SHIP_RIVAL_TILES)
        return self._road_wait() if near and self._road_tiles(here) else ""

