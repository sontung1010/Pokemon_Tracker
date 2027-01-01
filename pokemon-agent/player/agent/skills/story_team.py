"""The whole team for the bosses of the story, and switch training on the way (the player, 2026-12-31).

A rival or Giovanni waits in six places (knowledge.story_bosses.STAGES). Every trip that leads into one asks _story_gate first:
  - somebody is at the level cap and the next gym does not need this place: not yet. The others train, the gym leader falls, the cap rises, and all six go there together;
  - else the team is made whole at the PC, as before a gym leader. Who is at the cap fights there only while the experience still fits (house_rules.rests);
  - after a loss there the team trains first (journal: stage_need).
journal: stage = the place the team is whole for now (nobody is put into the PC until its boss is beaten), escort = who is at the cap but goes along to finish the pupils' fights."""
from agent.next_step import FLAG_SNORLAX_12
from agent.skills.base import log_once
from game.constants import Addr
from game.memory_reader import active_slot
from game.state import GameContext
from knowledge import boss_plan, cap_plan, house_rules, story_bosses, switch_training
from knowledge.training_order import NEAR

VAR_STARTER = 0x4031
STARTER_PLACE = {0: 2, 1: 0, 2: 1}               # the player's Bulbasaur / Squirtle / Charmander -> which of a Stage's three rivals (with Squirtle, Bulbasaur, Charmander) it is


class StoryTeamMixin:
    def _won_against(self, trainer: int) -> bool:
        return bool(self.reader.read_flag(cap_plan.TRAINER_FLAG_START + trainer))

    def _stage_on(self):
        """The place the whole team is together for now, or None. Its boss beaten: forget it."""
        stage = story_bosses.BY_KEY.get(self.ltm.data.get("stage") or "")
        if stage and story_bosses.beaten(stage, self._won_against):
            self.ltm.data["stage"], stage = "", None
        return stage

    def _stages_ahead(self, destination: str) -> list:
        """The places with an unbeaten boss that a trip to `destination` leads into. The way OUT of one is always free."""
        from knowledge.map_graph import node_for, route_to
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD:
            return []
        try:
            target = self._resolve_destination(destination)[0]
            if target is None:
                return []
            here = tuple(self.reader.read_current_map())
            route = route_to(node_for(*here, *self.reader.read_player_pos()), tuple(target), avoid_maps=self._avoid_maps) or []
            maps = [tuple(step[2][:2]) for step in route] + [tuple(target)[:2]]
            return [s for s in story_bosses.STAGES if not story_bosses.beaten(s, self._won_against) and (tuple(target)[:2] in s.maps or here not in s.maps and any(m in s.maps for m in maps))]
        except Exception:
            log_once("story_team.ahead", "story_team: could not tell whether a story boss waits on the way (the trip goes on)")
            return []

    def _story_gate(self, stage, resume_call: str = "") -> str:
        """Why the team does not go there now ('' = go: it is whole)."""
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD or story_bosses.beaten(stage, self._won_against):
            return ""
        self._read_away()
        party = self.reader.read_party()
        top, who = house_rules.cap(self.ltm)
        six = [p for p in house_rules.whole(party) if not house_rules.is_helper(p)]
        full, grow = [p for p in six if p.level >= top], [p for p in six if p.level < top - NEAR]
        if full and not story_bosses.needed_for(stage, who):
            names = ", ".join(f"{p.species_name} L{p.level}" for p in full)
            return self._park_first(f"NOT YET: {stage.who} waits in {stage.place}, and that fight is for the whole team. {names}: at the level cap until {who} is beaten. Beat {who} first: the cap "
                                    f"rises, and all six go there together. NOW: {house_rules.train_first(self.ltm, party) or self._toward_boss()}")
        short = (self.ltm.data.get("stage_need") or {}).get(stage.key, 0) - sum(p.level for p in six)
        if short > 0 and grow:
            return self._park_first(f"NOT YET: you lost to {stage.who} in {stage.place}. Train first, {short} more level{'s' * (short > 1)} for the team together. {house_rules.how_to_train(self.ltm, party)}")
        self.ltm.data["stage"] = stage.key
        if self._team_gap(stage):
            out = self._complete_team(stage)
            if self.reader.detect_context() == GameContext.IN_BATTLE or self._team_gap(stage):
                return f"{stage.who} in {stage.place} is fought with the whole team, and fetching it from the PC did not work yet: {out} Then call {resume_call or 'the same tool'} again."
        return ""

    def _stages_shut(self) -> list:
        """The places nobody goes to yet: their boss waits for the whole team, and somebody is at the cap."""
        top, who = house_rules.cap(self.ltm)
        if not self._pc_bench_on() or not any(p.level >= top for p in house_rules.whole(self._main_party())):
            return []
        return [s for s in story_bosses.later(who) if not story_bosses.beaten(s, self._won_against)]

    def _toward_boss(self) -> str:
        """The quest() that comes next on the way to the next boss."""
        from knowledge.story_beats import first_open
        beat = story_bosses.gym_beat(house_rules.cap(self.ltm)[1])
        try:
            status = self._story()
            nxt = next((k for k in story_bosses.way_to(beat) if status.get(k) == "next"), None) or getattr(first_open(beat, status), "key", None)
        except Exception:
            nxt = None
        return f"call quest('{nxt or beat}')."

    def _stage_trip(self, destination: str, mode: str, auto_trainers: bool, resume_call: str):
        """Before a trip: (why it stops here or '', is the lead already chosen?)."""
        for stage in self._stages_ahead(destination):
            if wait := self._story_gate(stage, resume_call):
                return wait, False
            if not stage.door:                                    # Giovanni is talked to: his quest chooses the lead right before it
                continue
            here = tuple(self.reader.read_current_map())
            if here not in stage.maps and here != stage.door:
                out = self._go_to(f"map:{stage.door[0]},{stage.door[1]}", mode=mode, auto_trainers=auto_trainers, resume_call=resume_call)
                if tuple(self.reader.read_current_map()) != stage.door:
                    return out, False
            self._stage_lead(stage.foes)
            return "", True
        return "", False

    def _stage_lead(self, foes: tuple) -> None:
        """Whoever does best against this boss's own team starts."""
        at = STARTER_PLACE.get(self.reader.read_var(VAR_STARTER), 0) if len(foes) > 1 else 0
        self._trainer_lead(cap_plan.TRAINER_FLAG_START + foes[at])

    def _story_step(self, tile=None, direction: str = "") -> str:
        """The same question for a step by hand: a door on this map (`tile`), or its edge."""
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD:
            return ""
        try:
            here, to = tuple(self.reader.read_current_map()), None
            if tile is not None:
                from agent.exits import find_exits
                to = next((e.dest for e in find_exits(here, self.tilemap) if tuple(tile) in (e.tile, *getattr(e, "tiles", ()))), None)
            elif direction:
                to = next(((c["map_bank"], c["map_id"]) for c in self.tilemap.read_connections() if c["direction"] == direction), None)
            stage = story_bosses.stage_at(to) if to else None
            return self._story_gate(stage) if stage and here not in stage.maps else ""
        except Exception:
            log_once("story_team.step", "story_team: could not tell where this step leads (it is taken)")
            return ""

    def _off_the_way(self, destination: str) -> str:
        """The team is ready for the next gym leader, and this trip leads away from him: say so once per destination ('' = go). Asked again, the trip is made: it is the model's choice.
        (2027-01-01: ready for Erika in Celadon, the model wandered from Cerulean to Viridian Forest on an old plan.)"""
        from agent.next_step import next_step
        from agent.skills.gymquest import GYMS
        from knowledge.map_graph import MAP_KIND, node_for, route_to
        if not self._pc_bench_on() or self.reader.detect_context() != GameContext.OVERWORLD:
            return ""
        try:
            step, party = next_step(self.reader, self.ltm), self.reader.read_party()
            town, gym, leader, _badge = GYMS.get(step, (None, None, "", ""))
            if leader != house_rules.cap(self.ltm)[1] or house_rules.train_first(self.ltm, party) or house_rules.road_wait(self.ltm, party):
                return ""
            target = self._resolve_destination(destination)[0]
            if target is None or (step, tuple(target)) in self._way_told or MAP_KIND.get(tuple(target)[:2]) in ("pokecenter", "mart") or tuple(target)[:2] in (town, gym):
                return ""
            now = route_to(node_for(*self.reader.read_current_map(), *self.reader.read_player_pos()), town, avoid_maps=self._avoid_maps)
            then = route_to(tuple(target), town, avoid_maps=self._avoid_maps)
            if now is None or then is None or len(then) < len(now):
                return ""
        except Exception:
            log_once("story_team.way", "story_team: could not tell whether this trip leads away from the next boss (the trip is made)")
            return ""
        self._way_told.add((step, tuple(target)))
        return (f"NOT THE WAY: the team is ready for {leader} now, and {self._dest_name(destination)} leads away from there. The next step is quest('{step}'): it walks there by itself, and fetches and "
                f"heals the team on the way. (Not travelling yet. Only with a good reason{', like a level for a weak one,' if house_rules.settled(self.ltm, party) else ''} ask for the same trip again.)")

    # ── training ─────────────────────────────────────────────────────────────────
    def _exp_of(self):
        exps = {p.personality: e for p, e in zip(self.reader.read_party(), self.reader.read_party_exp())}
        return lambda p: exps.get(p.personality, getattr(p, "exp", 0))

    def _escort(self, party, away, top: int):
        """Who is at the cap but stays with the others, because nobody else could finish a fight for them (None = nobody has to, or nobody can)."""
        full = [p for p in [*party, *away] if p.level >= top and not house_rules.is_helper(p)]
        if not full or not switch_training.needs_escort([*party, *away], top):
            return None
        now = next((p for p in full if p.personality == self.ltm.data.get("escort")), None)
        mate = switch_training.escort(full, self._exp_of(), top, now)
        self.ltm.data["escort"] = mate.personality if mate else 0
        return mate

    def _tell_training(self) -> None:
        """What the rules' text needs to know from the game: where the trainers are that still pay, and which places wait."""
        if not self._pc_bench_on():
            return house_rules.set_training("", ())
        try:
            from knowledge.trainer_xp import best_roads
            party = house_rules.whole(self.reader.read_party())
            top, _who = house_rules.cap(self.ltm)
            best = max((p.level for p in party if not house_rules.is_helper(p)), default=0)
            shut = "Routes 11-15" if not self.reader.read_flag(FLAG_SNORLAX_12) else "-"             # behind the Snorlax but for Route 11
            roads = sorted((r for r in best_roads(best, self.reader.read_badges()[0], self.reader.read_flag, limit=6) if "Cycling" not in r[0]), key=lambda r: r[0].startswith(shut))
            where = f"Best experience: quest('sweep {roads[0][0]}'), {'the trainers of Route 11, the rest is behind the Snorlax' if roads[0][0].startswith(shut) else f'{roads[0][1]} trainers left there'}; fight every wild Pokémon on the way too." if roads else ""
            house_rules.set_training(where, [s.place for s in self._stages_shut()], top)
        except Exception:
            log_once("story_team.tell", "story_team: could not tell where to train (the general advice is given)")
            house_rules.set_training("", (), house_rules.cap(self.ltm)[0])

    def _pupil_plan(self) -> tuple:
        """(what to do, the party slot to switch to, the text) while a pupil is out: knowledge.switch_training.plan. ('', None, '') = nothing."""
        none = ("", None, "")
        if boss_plan.live() or not self._pc_bench_on() or self.reader.detect_context() != GameContext.IN_BATTLE:
            return none
        try:
            from agent.battle_brief import wanted
            from knowledge.matchup import Foe
            self._cap_rest()
            party, foe = self.reader.read_party(), self.reader.read_enemy_lead()
            at = active_slot(self.reader, party)
            if foe is None or at is None or not foe.current_hp or not party[at].current_hp or self.reader.is_trapped(0):
                return none
            wild = not self.mgba.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER
            seen = Foe(name=foe.species_name, level=foe.level or 0, hp=foe.current_hp, max_hp=foe.max_hp, **self.reader.read_foe_battler())
            return switch_training.plan(party, at, seen, house_rules.cap(self.ltm)[0], wild, wild and wanted(self.reader, foe))
        except Exception:
            log_once("story_team.pupil", "story_team: could not work out the switch for training (none is proposed)")
            return none

    def _first_word(self, *key) -> bool:
        """Is this the first time `key` comes up for the foe that is out?"""
        foe = self.reader.read_enemy_lead()
        key = (*key, getattr(foe, "personality", 0))
        if key in self._cap_told:
            return False
        self._cap_told.add(key)
        return True

    def _pupil_refusal(self) -> str:
        """Why the pupil that is out should not use a move now; said once per foe."""
        what, _slot, text = self._pupil_plan()
        if what not in ("switch", "flee") or self._catch_kind():
            return ""
        return f"{text} (No move was used. Asked again, the move is made.)" if self._first_word("pupil") else ""

    def _cover_first(self) -> str:
        """Why no ball is thrown yet: the weak one that is out would be beaten meanwhile. Said once per foe."""
        what, _slot, text = self._pupil_plan()
        return f"{text} (No ball was thrown. Asked again, it is.)" if what == "switch" and self._first_word("cover") else ""

    def _entry_refusal(self, target: str) -> str:
        """Why this one should not be sent in: it would faint without doing much. Said once per foe."""
        if not self._pc_bench_on() or self.reader.detect_context() == GameContext.OVERWORLD:
            return ""
        try:
            from game.menu import forced_party_screen
            from knowledge.matchup import Foe
            party, foe = self.reader.read_party(), self.reader.read_enemy_lead()
            slot = self._pick_party(str(target), party)[0]
            if foe is None or slot is None or not party[slot].current_hp or not foe.current_hp:
                return ""
            at = None if forced_party_screen(self.mgba, self.reader) else active_slot(self.reader, party)
            if at == slot or (plan := boss_plan.pick(party, at)) and plan[0] == slot:
                return ""
            why = switch_training.bad_entry(party, slot, at, Foe(name=foe.species_name, level=foe.level or 0, hp=foe.current_hp, max_hp=foe.max_hp, **self.reader.read_foe_battler()))
            return why if why and self._first_word("entry", party[slot].personality) else ""
        except Exception:
            log_once("story_team.entry", "story_team: could not judge who is sent in (the switch is made)")
            return ""
