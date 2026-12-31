"""The level cap where the player cannot simply run: trainer battles. Go round trainers when the team is nearly at the cap, keep the ones at the cap
out of the front slot and out of the fight, and take a battle back as soon as it lifted somebody over the cap."""
import copy
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

from agent.skills.base import log_once
from agent.skills.team_out import CENTER, READY
from game.constants import Addr
from game.memory_reader import active_slot
from game.state import GameContext, can_battle
from knowledge import cap_plan, house_rules
from knowledge.data.rom_extra import SHIP_RIVAL
from memory.atomic import atomic_write_json

FLAG_GOT_HM01, VAR_STARTER = 0x237, 0x4031
RIVAL_BY_STARTER = {0: 428, 1: 427, 2: 426}             # the player's Bulbasaur / Squirtle / Charmander -> the ship's rival with the one that beats it
SEARCH_RUNS = 6                 # earlier runs looked through for a moment with nobody over the cap
ROOMY_AFTER = 3                 # reloads of the last safe point before the older one, with more room, is used


class CapWatchMixin:
    def _main_party(self, party=None) -> list:
        return [p for p in (party or self.reader.read_party()) if not house_rules.is_helper(p)]

    def _read_away(self) -> list:
        """The main six that are in the PC now, each with the fields of a party member that the training plan needs. Tells house_rules too."""
        main = set(self.ltm.data.get("main_team") or [])
        away = []
        if main and house_rules.swaps_locked() and main - {p.personality for p in self.reader.read_party()}:
            away = [SimpleNamespace(**m) for m in self.reader.read_boxes() if m["personality"] in main]
        house_rules.set_away(away)
        return away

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
        """Who is first in the training order and not near the cap leads on the road, always (the player, 2026-12-31: Wingull was first for Erika and gained one level in 90 minutes, because the
        model never changed the lead). A lead the model chose itself stays until the next heal, but not after a loss (house_rules.train_first) or before the rival."""
        if not house_rules.level_rule() or self.reader.detect_context() != GameContext.OVERWORLD:
            return
        from knowledge.exp_share import held
        from knowledge.party import _can_lead
        from knowledge.switch_training import pupils
        party = self.reader.read_party()
        top, _who = house_rules.cap(self.ltm)
        if (rival := self.ltm.data.get("road_boss")) and not house_rules.road_wait(self.ltm, party):          # he is next, and starts his battle in passing: the strongest against him leads
            from knowledge.training_order import best_now
            able = best_now([p for p in party if _can_lead(p) and not house_rules.is_helper(p) and not house_rules.rests(p)], rival)
            if able:
                return self._set_lead_by(lambda now: next((i for i, p in enumerate(now) if p.personality == able[0].personality), None))
        if len(party) < 2:
            return
        lead = party[0]
        if lead.personality == self._lead_choice and _can_lead(lead) and not cap_plan.near(lead.level, top) and not house_rules.train_first(self.ltm, party) and not house_rules.road_wait(self.ltm, party):
            return
        ranked = house_rules.training(self.ltm, party)
        weak = [] if held(party) or not self._pc_bench_on() else [p for p in pupils(party, ranked, top) if _can_lead(p)]          # switch training, until the Exp. Share does it without a fight
        nxt = weak[0] if weak else next((p for p in ranked if not cap_plan.near(p.level, top) and _can_lead(p)), None)
        if nxt is not None:
            self._set_lead_by(lambda now: next((i for i, p in enumerate(now) if p.personality == nxt.personality), None))

    def _trainer_lead(self, flag: int) -> None:
        """Before a trainer of a gym (his defeat flag): whoever does best against his own team starts (training_order.lead_against)."""
        if not house_rules.level_rule() or not house_rules.swaps_locked() or self.reader.detect_context() != GameContext.OVERWORLD:
            return
        try:
            from knowledge.party import _can_lead
            from knowledge.training_order import lead_against
            self._cap_rest()
            party = self.reader.read_party()
            able = [p for p in party if _can_lead(p) and not house_rules.is_helper(p) and not house_rules.rests(p)]
            best = lead_against(able, self.reader.read_trainer_team(flag - cap_plan.TRAINER_FLAG_START), house_rules.training(self.ltm, party))
        except Exception:
            log_once("cap_watch.trainer_lead", "cap_watch: could not tell who should start against this trainer (the lead stays)")
            return
        if best is not None:
            self._set_lead_by(lambda now: next((i for i, p in enumerate(now) if p.personality == best.personality), None))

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

    def _capped(self) -> bool:
        """Is this a battle in which experience has to stop at the cap? Not the boss's own."""
        return not (self.mgba.read16(Addr.TRAINER_OPPONENT) in (cap_plan.LEADER_IDS.get(house_rules.cap(self.ltm)[1]), *cap_plan.CHAMPION_IDS)
                    and self.reader.detect_context() != GameContext.OVERWORLD and self.mgba.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER)

    def _cap_rest(self) -> None:
        """Work out who has to stay out of the fight (house_rules.rests): in a battle by the foes still standing, else by an ordinary one."""
        if not house_rules.level_rule():
            return house_rules.set_resting(())
        try:
            self._read_away()
            top, _who = house_rules.cap(self.ltm)
            party, exps = self._main_party(), {}
            for p, e in zip(self.reader.read_party(), self.reader.read_party_exp()):
                exps[p.personality] = e
            foes = [(0, top)]
            if self.reader.detect_context() != GameContext.OVERWORLD:
                if self.mgba.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER:
                    foes = [(f.species_id, f.level) for f in self.reader.read_enemy_party() if f.current_hp > 0] or foes
                elif foe := self.reader.read_enemy_lead():
                    foes = [(foe.species_id, foe.level)]
            house_rules.set_resting(p.personality for p in party if self._capped() and cap_plan.rests(p.species_id, exps.get(p.personality, 0), foes, top))
        except Exception:
            log_once("cap_watch.rest", "cap_watch: could not tell who has to stay out of the fight (nobody is held back)")
            house_rules.set_resting(())

    def _cap_bench(self, party, slot: int) -> str:
        """Why party[slot] must not be sent in ('' = it may, also when nobody else is left)."""
        self._cap_rest()
        mon = party[slot]
        rest = [p for p in party if can_battle(p) and p is not mon and not house_rules.is_helper(p) and not house_rules.rests(p)]
        if not house_rules.rests(mon) or not rest:
            return ""
        top, who = house_rules.cap(self.ltm)
        return (f"LEVEL CAP: {mon.species_name} L{mon.level} stays out of this fight. One more beaten foe takes it over L{top}, even if it only shares the experience, and the battle would be "
                f"undone. It fights again against {who}. Send in one of: " + ", ".join(f"{p.species_name} L{p.level} (HP {p.current_hp}/{p.max_hp})" for p in rest) + ".")

    def _cap_lead(self) -> bool:
        """The one in front meets every trainer first: change it when it has to stay out. True = the order changed."""
        self._cap_rest()
        if self._main_first():
            return True
        party = self.reader.read_party()
        if not party or not house_rules.rests(party[0]) or self.reader.detect_context() != GameContext.OVERWORLD:
            return False
        self._road_lead()
        now = self.reader.read_party()
        return bool(now) and now[0].personality != party[0].personality

    def _road_boss(self) -> None:
        """Keep in the journal whether the rival stands between the team and the next gym: on the S.S. Anne he guards Cut, and Lt. Surge's gym is behind a Cut tree."""
        ahead = ""
        if house_rules.cap(self.ltm)[1] == "Lt. Surge" and not self.reader.read_flag(FLAG_GOT_HM01) and not any(self.reader.read_flag(cap_plan.TRAINER_FLAG_START + i) for i in SHIP_RIVAL):
            ahead = SHIP_RIVAL[RIVAL_BY_STARTER.get(self.reader.read_var(VAR_STARTER), 428)][0]
        if ahead and ahead != self.ltm.data.get("road_boss"):
            self.ltm.data.update(road_from=sum(p.level for p in house_rules.whole(self._main_party())), road_need=0)
        self.ltm.data["road_boss"] = ahead

    def _road_wait(self) -> str:
        if not house_rules.level_rule():
            return ""
        self._road_boss()
        return house_rules.road_wait(self.ltm, self.reader.read_party())

    def _over_cap(self) -> list:
        """Who is over the cap, in a battle that will be taken back. [] in the boss's own battle, and until his badge is booked."""
        if not house_rules.level_rule():
            return []
        top, who = house_rules.cap(self.ltm)
        over = [p for p in house_rules.whole(self._main_party()) if p.level > top]          # one in the PC counts too
        return over if over and self._capped() and not self._boss_just_fell(who) else []

    def _boss_just_fell(self, who: str) -> bool:
        """The boss is beaten but the badge (and with it the new cap) is not booked yet."""
        last = self.mgba.read16(Addr.TRAINER_OPPONENT)
        return last in (cap_plan.LEADER_IDS.get(who), *cap_plan.CHAMPION_IDS) and self.reader.read_flag(cap_plan.TRAINER_FLAG_START + last)

    def _cap_keep(self, state: Path, journal: dict) -> None:
        """Remember the journal of a kept moment, also on disk: a run that is resumed in the middle of a battle needs the moment before it (2026-12-31: without it Ivysaur stayed L25)."""
        self._cap_safe[state] = copy.deepcopy(journal)
        try:
            atomic_write_json(state.with_suffix(".ltm.json"), journal)
        except Exception:
            log_once("cap_watch.keep", "cap_watch: could not write the journal of the kept moment (a resumed run will look for another one)")

    def _cap_adopt(self, resumed: Path, run_dir: Path) -> str:
        """The run goes on from `resumed`: take over that run's kept moments, unless they are later than where it goes on. A run that kept none and has somebody over the cap went on after it
        should have gone back: go back now, also out of the boss's battle. The note, or ''."""
        if not house_rules.level_rule():
            return ""
        try:
            for name in ("cap_safe.ss1", "cap_roomy.ss1", READY, CENTER):
                old = resumed.parent.parent / name
                if old.is_file() and old.stat().st_mtime <= resumed.stat().st_mtime and (journal := self._journal_of(old)):
                    shutil.copy2(old, run_dir / name)
                    self._cap_keep(run_dir / name, journal)
        except Exception:
            log_once("cap_watch.adopt", "cap_watch: could not take over the kept moments of the resumed run")
        safe = run_dir / "cap_safe.ss1"
        if safe in self._cap_safe or self._boss_just_fell(house_rules.cap(self.ltm)[1]):
            return ""
        self._read_away()
        over = [p for p in house_rules.whole(self._main_party()) if p.level > house_rules.cap(self.ltm)[0]]
        return self._cap_back(over, safe) if over and self._cap_search(safe) else ""

    @staticmethod
    def _journal_of(state: Path) -> dict | None:
        """The journal kept with a state; for a cap_*.ss1 of an older version that of the run's nearest checkpoint."""
        own = [state.with_suffix(".ltm.json"), Path(f"{state}.ltm.json")]
        near = sorted((state.parent / "checkpoints").glob("*.ltm.json"), key=lambda p: abs(p.stat().st_mtime - state.stat().st_mtime))
        path = next((p for p in [*own, *near] if p.is_file()), None)
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path else None
        except ValueError:
            return None

    def _cap_search(self, safe: Path) -> bool:
        """Nothing kept in this run, and somebody is over the cap: look through this run and the ones before it for the newest moment of the same game, with the same badges, on the field and with
        nobody over the cap. Found: it becomes this run's kept moment. Looked for once."""
        if self._cap_searched:
            return False
        self._cap_searched = True
        here = safe.with_name("cap_search.ss1")
        top, team = house_rules.cap(self.ltm)[0], set(self.ltm.data.get("main_team") or [])
        if not team or not self.mgba.save_state_file(str(here)):
            return False
        found = None
        try:
            runs = sorted((d for d in safe.parent.parent.iterdir() if d.is_dir() and d.name <= safe.parent.name), reverse=True)[:SEARCH_RUNS]
            for run in runs:
                for state in sorted((f for f in [*run.glob("cap_*.ss1"), *run.glob("checkpoints/*.ss1")] if f != here), key=lambda f: f.stat().st_mtime, reverse=True):
                    journal = self._journal_of(state)
                    if not journal or set(journal.get("main_team") or []) != team or journal.get("gyms_beaten") != self.ltm.data.get("gyms_beaten") or not self.mgba.load_state_file(str(state)):
                        continue
                    self.reader.reset_caches()
                    six = {p.personality: p.level for p in self.reader.read_party()} | {m["personality"]: m["level"] for m in self.reader.read_boxes()}
                    if self.reader.detect_context() == GameContext.OVERWORLD and team <= set(six) and all(six[i] <= top for i in team):
                        found = state, journal
                        break
                if found:
                    break
        finally:
            self.mgba.load_state_file(str(here))
            self.reader.reset_caches()
            here.unlink(missing_ok=True)
        if not found:
            return False
        if found[0] != safe:
            shutil.copy2(found[0], safe)
        self._cap_keep(safe, found[1])
        return True

    def _cap_watch(self) -> str:
        """Called before every decision. On the field, with nobody over the cap: remember this moment. With somebody over it, wherever that is: go back to the last such moment and
        return the note."""
        run_dir = getattr(self.run_log, "dir", None)
        if not house_rules.level_rule() or not run_dir:
            return ""
        field = self.reader.detect_context() == GameContext.OVERWORLD and not self.reader.trainer_approaching()
        safe, roomy = Path(run_dir) / "cap_safe.ss1", Path(run_dir) / "cap_roomy.ss1"
        top, _who = house_rules.cap(self.ltm)
        over = self._over_cap()
        if not over and self._team_out():
            return self._team_back(safe)
        if not over:
            if not field:
                return ""
            self._road_boss()
            self._forget_out()
            team = self._main_party()
            if all(p.level <= top for p in house_rules.whole(team)) and any(can_battle(p) for p in team) and self.mgba.save_state_file(str(safe)):
                self._cap_keep(safe, self.ltm.data)
                self._keep_ready(safe)
                if not any(cap_plan.near(p.level, top) for p in team) and self.mgba.save_state_file(str(roomy)):
                    self._cap_keep(roomy, self.ltm.data)
            return ""
        if safe not in self._cap_safe and not self._cap_search(safe) and not field:
            return ""
        return self._cap_back(over, safe)

    def _restore(self, back: Path) -> bool:
        """Load the kept moment `back` with its journal."""
        if back not in self._cap_safe or not self.mgba.load_state_file(str(back)):
            return False
        self.reader.reset_caches()
        self.tilemap.refresh()
        self._cap_told.clear()
        self._shift_offered, self._fled_from = False, None
        self.ltm.data.clear()
        self.ltm.data.update(copy.deepcopy(self._cap_safe[back]))
        return True

    def _cap_back(self, over: list, safe: Path) -> str:
        """Load the kept moment, with its journal. What happened, for the log."""
        top, roomy = house_rules.cap(self.ltm)[0], safe.with_name("cap_roomy.ss1")
        self._cap_reloads += 1
        back = roomy if self._cap_reloads % ROOMY_AFTER == 0 and roomy in self._cap_safe else safe
        names = ", ".join(f"{p.species_name} L{p.level}" for p in over)
        rival = self.mgba.read16(Addr.TRAINER_OPPONENT) in SHIP_RIVAL
        if not self._restore(back):
            return f"{names}: over the cap of L{top}, and there is no earlier moment to go back to"
        if rival:
            house_rules.road_again(self.ltm, self.reader.read_party())
        self.ltm.data["cap_note"] = [top, f"- UNDONE: the last battle took {names} over the cap of L{top}, so the game went back to before it. Do it differently: "
                                          f"never send {', '.join(p.species_name for p in over)} into a trainer battle, a share of the experience is enough; lead with somebody lower."]
        self.ltm.save()
        return f"LEVEL CAP: {names} went over L{top}: the game is back at the moment before that battle"
