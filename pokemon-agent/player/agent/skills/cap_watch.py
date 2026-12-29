"""The level cap where the player cannot simply run: trainer battles. Go round trainers when the team is nearly at the cap, keep the ones at the cap
out of the front slot, and take a battle back when it lifted somebody over the cap."""
import copy
from pathlib import Path

from game.constants import Addr
from game.memory_reader import active_slot
from game.state import GameContext, can_battle
from knowledge import cap_plan, house_rules

ROOMY_AFTER = 3                 # reloads of the last safe point before the older one, with more room, is used


class CapWatchMixin:
    def _main_party(self, party=None) -> list:
        return [p for p in (party or self.reader.read_party()) if not house_rules.is_helper(p)]

    def _trainer_sight(self, passable) -> list:
        """What walk_to stays out of, if it can, on the run to the gym, best first: every trainer's view, then every view but one (a corridor somebody watches from wall to wall)."""
        if not house_rules.level_rule() or not house_rules.gym_run(self.ltm, self.reader.read_party()):
            return []
        waiting = [(t, f) for *t, f in self.reader.read_trainer_templates() if not self.reader.read_flag(f)]
        seen = self.ltm.data["skipped_trainers"]
        seen += [f for _t, f in waiting if f not in seen]
        views = [cap_plan.sight_tiles([t], passable) for t, _f in waiting]
        return [set().union(*views)] * bool(views) + [set().union(*views[:i], *views[i + 1:]) for i in range(len(views)) if len(views) > 1]

    def _road_lead(self) -> None:
        """Nobody near the cap leads on the road: the next in the training order takes the front. After a loss the trainee itself leads (house_rules.train_first)."""
        if not house_rules.level_rule() or self.reader.detect_context() != GameContext.OVERWORLD:
            return
        from knowledge.party import _can_lead
        party = self.reader.read_party()
        top, _who = house_rules.cap(self.ltm)
        if len(party) < 2 or not (cap_plan.near(party[0].level, top) or house_rules.is_helper(party[0]) or house_rules.train_first(self.ltm, party)):
            return
        nxt = next((p for p in house_rules.training(self.ltm, party) if not cap_plan.near(p.level, top) and _can_lead(p)), None)
        if nxt is not None:
            self._set_lead_by(lambda now: next((i for i, p in enumerate(now) if p.personality == nxt.personality), None))

    def _cap_switch(self) -> str:
        """Why the active Pokémon should not finish this TRAINER's Pokémon ('' = go on). Said once per foe."""
        top, who = house_rules.cap(self.ltm)
        if self.mgba.read16(Addr.TRAINER_OPPONENT) in (cap_plan.LEADER_IDS.get(who), *cap_plan.CHAMPION_IDS):
            return ""
        party, foe, exps = self.reader.read_party(), self.reader.read_enemy_lead(), self.reader.read_party_exp()
        at = active_slot(self.reader, party)
        if foe is None or at is None or len(exps) != len(party):
            return ""
        me, gain = party[at], cap_plan.exp_gain(foe.species_id, foe.level, 2)
        key = (foe.personality, me.personality)
        if key in self._cap_told or not cap_plan.over_after(me.species_id, exps[at], cap_plan.exp_gain(foe.species_id, foe.level), top) \
                or cap_plan.over_after(me.species_id, exps[at], gain, top):
            return ""
        rest = [p for i, p in enumerate(party) if i != at and can_battle(p) and not house_rules.is_helper(p) and not cap_plan.over_after(p.species_id, exps[i], gain, top)]
        if not rest:
            return ""
        self._cap_told.add(key)
        mate = max(rest, key=lambda p: p.level)
        return (f"LEVEL CAP: if {me.species_name} beats this foe alone it goes over L{top} and the battle will be undone. Call switch_pokemon('{mate.species_name}') and finish with it: "
                "the experience is then split.")

    def _boss_just_fell(self, who: str) -> bool:
        """The boss is beaten but the badge (and with it the new cap) is not booked yet."""
        last = self.mgba.read16(Addr.TRAINER_OPPONENT)
        return last in (cap_plan.LEADER_IDS.get(who), *cap_plan.CHAMPION_IDS) and self.reader.read_flag(cap_plan.TRAINER_FLAG_START + last)

    def _cap_watch(self) -> str:
        """Called before every decision. On the field, with nobody over the cap: remember this moment. With somebody over it: go back to the last such moment and return the note."""
        run_dir = getattr(self.run_log, "dir", None)
        if not house_rules.level_rule() or not run_dir or self.reader.detect_context() != GameContext.OVERWORLD or self.reader.trainer_approaching():
            return ""
        team = self._main_party()
        top, who = house_rules.cap(self.ltm)
        over = [p for p in team if p.level > top]
        safe, roomy = Path(run_dir) / "cap_safe.ss1", Path(run_dir) / "cap_roomy.ss1"
        if not over:
            if any(can_battle(p) for p in team) and self.mgba.save_state_file(str(safe)):
                self._cap_safe[safe] = copy.deepcopy(self.ltm.data)
                if not any(cap_plan.near(p.level, top) for p in team) and self.mgba.save_state_file(str(roomy)):
                    self._cap_safe[roomy] = copy.deepcopy(self.ltm.data)
            return ""
        if self._boss_just_fell(who):
            return ""
        self._cap_reloads += 1
        back = roomy if self._cap_reloads % ROOMY_AFTER == 0 and roomy in self._cap_safe else safe
        names = ", ".join(f"{p.species_name} L{p.level}" for p in over)
        if back not in self._cap_safe or not self.mgba.load_state_file(str(back)):
            return f"{names}: over the cap of L{top}, and there is no earlier moment to go back to"
        self.reader.reset_caches()
        self.tilemap.refresh()
        self._cap_told.clear()
        self.ltm.data.clear()
        self.ltm.data.update(copy.deepcopy(self._cap_safe[back]))
        self.ltm.data["cap_note"] = [top, f"- UNDONE: the last battle took {names} over the cap of L{top}, so the game went back to before it. Do it differently: "
                                          f"keep {', '.join(p.species_name for p in over)} out of trainer battles, lead with somebody lower, go round trainers."]
        self.ltm.save()
        return f"LEVEL CAP: {names} went over L{top}: the game is back at the moment before that battle"
