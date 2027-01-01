"""Only the player's six ever fight, and when all of them in the party are down the battle is over (the player, 2026-12-31), also while an HM helper or a fresh catch still stands: the game goes
back to the last kept moment. What the loss taught stays in the journal (CARRIED), so the team trains, heals or leads differently instead of walking into the same fight again.

The kept moments, in the order they are used:
  team_center.ss1  the last one inside a Pokémon Center with a healthy team, as after a whiteout (the player, 2027-01-01; agent/skills/center_stop.py stops at every Center on the way)
Without one since the last badge, and one step further each time the same foe beats the team again:
  cap_safe.ss1     the last one on the field (agent/skills/cap_watch.py), if the team was fit there
  team_ready.ss1   the last one with the whole main team healthy"""
import copy
import shutil
from pathlib import Path

from agent import events
from agent.skills.base import log_once
from game.constants import Addr
from game.memory_reader import active_slot
from game.state import GameContext, can_battle
from knowledge import cap_plan, house_rules, story_bosses

READY, CENTER = "team_ready.ss1", "team_center.ss1"
HEALTHY = 0.9              # share of the main team's HP together, nobody fainted
FIT = 0.5                  # under this the last moment on the field is no place to go back to
LAB_RIVAL = (326, 327, 328)                # the first battle, in Oak's lab: losing it is part of the story
NEAR_CENTER = 2            # maps to the Pokémon Center (its door counts as one): so near, a catch is taken there at once
NOTE_LEVELS = 6            # levels the team gains together until the line about a lost battle has done its work
CARRIED = ("gym_losses", "boss_losses", "boss_tries", "beat_losses", "league_losses", "road_need", "road_from", "total_battles", "battles_lost", "outs")


class TeamOutMixin:
    def _six_down(self) -> bool:
        """Have all of the six that are in the party fainted?"""
        six = [p for p in self.reader.read_party() if not house_rules.is_helper(p)]
        return bool(six) and all(p.max_hp and not p.current_hp for p in six)

    def _team_out(self) -> bool:
        """Is this game to be taken back: the six are down, or were (a loss inside one tool call ends healed at a Pokémon Center)?"""
        lost = events.run_stats()["blackouts"]
        if not self._pc_bench_on() or self.mgba.read16(Addr.TRAINER_OPPONENT) in LAB_RIVAL:
            self._outs_seen = lost
            return False
        return bool(self._cap_safe) and (lost > self._outs_seen or self._six_down())

    def _undo(self) -> bool:
        """Does the game go back before the next decision, for the level cap or because the team is out?"""
        return bool(self._over_cap()) or self._team_out()

    def _share_left(self) -> float:
        six = [p for p in self.reader.read_party() if not house_rules.is_helper(p)]
        return sum(p.current_hp for p in six) / max(1, sum(p.max_hp for p in six))

    def _keep_ready(self, safe: Path) -> None:
        """`safe` was just kept: with a healthy team it is also the moment to go back to when the team is beaten."""
        six = [p for p in self.reader.read_party() if not house_rules.is_helper(p)]
        if not self._pc_bench_on() or not six or not all(can_battle(p) for p in six) or self._share_left() < HEALTHY:
            return
        from knowledge.map_graph import MAP_KIND
        for name in (READY, CENTER) if MAP_KIND.get(tuple(self.reader.read_current_map())) == "pokecenter" else (READY,):
            shutil.copy2(safe, safe.with_name(name))
            self._cap_keep(safe.with_name(name), self.ltm.data)

    def _beaten_by(self) -> tuple:
        """(key, trainer number or 0, name) of what beat the team; books the battle first when it is still on."""
        s = events.lose_battle(self.reader)
        here = tuple(self.reader.read_current_map())
        if s is None:
            return f"field:{here}", 0, "poison"
        name = (s.get("foe_name") or "the foe").title() + (f" L{s['foe_level']}" if s.get("foe_level") else "")
        if s.get("trainer"):
            number = self.mgba.read16(Addr.TRAINER_OPPONENT)
            return f"trainer:{number}", number, f"the trainer with {name}"
        return f"wild:{tuple(s.get('map') or here)}", 0, f"a wild {name}"

    def _moments(self, safe: Path, times: int) -> list:
        """The kept moments to try: the last Pokémon Center first. Without one the nearest first, and after `times` losses in a row to the same foe the first ones are left out. Never one from
        before the last badge."""
        badges = self.ltm.data.get("gyms_beaten")
        kept = [p for p in (safe, safe.with_name(READY), safe.with_name(CENTER)) if p in self._cap_safe and (p == safe or self._cap_safe[p].get("gyms_beaten") == badges)]
        if kept and kept[-1].name == CENTER:
            return kept[::-1]
        first = min(times - 1, len(kept) - 1)
        return kept[max(first, 0):] + [p for p in kept[:max(first, 0)][::-1]]

    def _team_back(self, safe: Path) -> str:
        """Load the nearest moment that will do and note what happened. '' when there is none."""
        key, number, name = self._beaten_by()
        data, outs = self.ltm.data, self.ltm.data.get("outs") or {}
        times = outs.get("times", 0) + 1 if outs.get("key") == key else 1
        data["outs"] = {"key": key, "times": times, "trainer": number}
        if self._league_room is not None:
            self._league_room = None
            data["league_losses"] = int(data.get("league_losses", 0)) + 1
        kept = {k: copy.deepcopy(data[k]) for k in CARRIED if k in data}
        need = dict(data.get("stage_need") or {})
        stage = next((s for s in story_bosses.STAGES if number and number in (*s.foes, *s.also)), None)
        moments = self._moments(safe, times)
        back = None
        for moment in moments:
            if self._restore(moment):
                back = moment
                if moment != safe or self._share_left() >= FIT:
                    break
        self._outs_seen = events.run_stats()["blackouts"]
        if back is None:
            return f"TEAM OUT against {name}, and no earlier moment could be loaded"
        self.ltm.data.update(kept)
        self._read_away()
        levels = sum(p.level for p in house_rules.whole(self._main_party()))
        self.ltm.data["outs"]["levels"] = levels
        for at, total in (self.ltm.data.get("gym_losses") or {}).items():
            self.ltm.data["gym_losses"][at] = min(total, levels)                       # the levels of the lost battle are gone with it
        if stage:
            need[stage.key] = levels + house_rules.RETRY_LEVELS
            self.ltm.data["stage"] = ""
        self.ltm.data["stage_need"] = need
        where = "before that battle" if back == safe else "the last time the team was healthy" if back.name == READY else "the last time in a Pokémon Center"
        again = f" It beat the team {times} times in a row: stay away from it until the team has grown." if times > 1 else ""
        boss = house_rules.cap(self.ltm)[1]
        self.ltm.data["out_note"] = (f"- UNDONE: the battle against {boss} was lost, so the game went back to {where}. Next time: a new plan, see PLAN." if number and number == cap_plan.LEADER_IDS.get(boss)
                                     else f"- UNDONE: all of the main team fainted against {name}, so the game went back to {where}. Do it differently: heal() first, start with another Pokémon, "
                                     f"switch earlier, or train before it.{again}")
        self.ltm.save()
        return f"TEAM OUT: all of the main team fainted against {name}: the game is back at the moment {where}" + (f" ({times} times now)" if times > 1 else "")

    def _forget_out(self) -> None:
        """The note about a lost battle has done its work once that trainer is beaten, or the team has grown."""
        outs = self.ltm.data.get("outs") or {}
        if outs and (outs.get("trainer") and self.reader.read_flag(cap_plan.TRAINER_FLAG_START + outs["trainer"])
                     or sum(p.level for p in house_rules.whole(self._main_party())) >= outs.get("levels", 0) + NOTE_LEVELS):
            self.ltm.data.update(outs={}, out_note="")

    # ── the others never fight ───────────────────────────────────────────────────
    def _main_first(self) -> bool:
        """The game sends out the first of the party that stands (the first two in a double battle): none of the six may stand behind one that is not of them. True = the order changed."""
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD:
            return False
        changed = False
        for _ in range(3):
            party = self.reader.read_party()
            i = next((i for i, p in enumerate(party) if house_rules.is_helper(p)), None)
            j = next((j for j in range(len(party) - 1, -1, -1) if not house_rules.is_helper(party[j])), None)
            if i is None or j is None or j < i or not self._reorder_party(str(i + 1), str(j + 1)).startswith("Swapped"):
                break
            changed = True
        return changed

    def _drop_strays(self, destination: str = "", mode: str = "yield", auto_trainers: bool = False, resume_call: str = "") -> str:
        """Who is not of the six and has no work here goes into the PC at the first chance (the player, 2027-01-01: a foe's Whirlwind would drag it into the battle): on every trip that passes a
        town with a Pokémon Center, and at once when one is NEAR_CENTER maps away. '' = go on; else why the trip stops here."""
        from knowledge.map_graph import nearest_of_kind, node_for, route_to
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD:
            return ""
        try:
            strays = {p.personality for p in self._strays(self.reader.read_party())}
            if not strays or strays <= self._strays_kept:
                return ""
            here = tuple(self.reader.read_current_map())
            start = node_for(*here, *self.reader.read_player_pos())
            near = nearest_of_kind(start, ("pokecenter",))
            center = tuple(near[0][:2]) if near and len(near[1]) <= NEAR_CENTER else None
            target = tuple(self._resolve_destination(destination)[0] or ())[:2] if destination else ()
            for step in (route_to(start, target, avoid_maps=self._avoid_maps) or []) if target and not center else []:
                town = nearest_of_kind(step[2], ("pokecenter",))
                if town and len(town[1]) <= 1:
                    center = tuple(town[0][:2])
                    break
            if center is None or center == target:
                return ""
        except Exception:
            log_once("team_out.strays", "team_out: could not tell whether a Pokémon Center is on the way")
            return ""
        if here != center:
            out = self._go_to(f"map:{center[0]},{center[1]}", mode=mode, auto_trainers=auto_trainers, resume_call=resume_call or None)
            if tuple(self.reader.read_current_map()) != center:
                self._strays_kept |= strays if self.reader.detect_context() == GameContext.OVERWORLD else set()          # no way there: not again
                return out if self.reader.detect_context() == GameContext.IN_BATTLE else ""
        self._team_at_pc()
        self._strays_kept |= strays & {p.personality for p in self.reader.read_party()}
        return ""

    def _stranger_out(self):
        """The party slot of the one of the six to send in, when somebody else is in the battle; None = all is well."""
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.IN_BATTLE:
            return None
        try:
            party = self.reader.read_party()
            at = active_slot(self.reader, party)
            if at is None or not house_rules.is_helper(party[at]) or self.reader.is_trapped(0):
                return None
            able = [i for i, p in enumerate(party) if can_battle(p) and not house_rules.is_helper(p)]
            able = [i for i in able if not house_rules.rests(party[i])] or able
            return max(able, key=lambda i: party[i].level, default=None)
        except Exception:
            log_once("team_out.stranger", "team_out: could not tell who is in the battle")
            return None

    def _stranger_refusal(self) -> str:
        """Why no move is used now: the one in the battle is not one of the six."""
        slot = self._stranger_out()
        if slot is None:
            return ""
        mon = self.reader.read_party()[slot]
        return f"The Pokémon in this battle is not one of the player's six, and only those fight. Call switch_pokemon('{slot + 1}') = {mon.species_name} L{mon.level} now, or catch() / flee_battle()."
