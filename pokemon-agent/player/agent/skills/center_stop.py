"""Every Pokémon Center on the way is a stop (the player, 2027-01-01): heal, however little is missing, and leave a checkpoint there, also with a healthy team, so that a lost battle costs the way
from the last Center and no more.

Walking in is enough to make a Center the place where the game wakes the player up after a whiteout (checked on the real game: lastHealLocation changes at the door, not at the nurse). The
checkpoint of the code is team_center.ss1 (agent/skills/team_out.py). A stop is skipped when nothing was gained since the last one in the same Center."""
from agent.skills.base import log_once
from game.state import GameContext
from knowledge import house_rules


class CenterStopMixin:
    def _center_here(self):
        """The Pokémon Center we stand in, or None."""
        from knowledge.map_graph import MAP_KIND
        here = tuple(self.reader.read_current_map())
        return here if MAP_KIND.get(here) == "pokecenter" else None

    def _center_near(self) -> bool:
        """Is there a Pokémon Center in this town, or outside the building or cave we are in: a few doors away and no road to walk?"""
        from knowledge.map_graph import nearest_of_kind, node_for
        near = nearest_of_kind(node_for(*self.reader.read_current_map(), *self.reader.read_player_pos()), ("pokecenter",))
        return bool(near) and len(near[1]) <= 3 and all(step[0] == "warp" for step in near[1])

    def _heal_while_here(self) -> None:
        """Nobody leaves a Pokémon Center hurt, not even by 1 HP: the nurse is free and a few steps away. The trips to the PC (an HM helper, a catch, who was at the level cap) walked out again
        with a fainted lead. Called before every decision and before every way out; does nothing outside a Center, and asks the nurse once per visit when she fails."""
        try:
            if self._center_here() is None:
                self._nurse_failed = False
                return
            if self.reader.detect_context() != GameContext.OVERWORLD:
                return
            hurt = not self._nurse_failed and self._party_needs_heal()
        except Exception:
            log_once("center_stop.heal", "center_stop: could not tell whether somebody is hurt in the Pokémon Center (walking on)")
            return
        if hurt:
            self._nurse_failed = not self._heal(tidy=False).startswith("Healed")
        self._center_keep()

    def _center_stamp(self, center) -> list:
        """What a checkpoint in `center` would hold: another one is worth it only when this has changed."""
        return [list(center), sum(self.reader.read_party_exp()), sorted(p.personality for p in self.reader.read_party()), self.reader.read_badges()[0], sorted(self.reader.read_key_items())]

    def _center_keep(self) -> None:
        """Leave the checkpoint of this visit: the game and the journal, to go back to when the team is beaten."""
        if not house_rules.level_rule():
            return
        try:
            stamp = self._center_stamp(self._center_here())
            if stamp == self.ltm.data.get("center_stop") or self.reader.detect_context() != GameContext.OVERWORLD or self._undo():
                return
            self.ltm.data["center_stop"] = stamp
            self._cap_watch()
        except Exception:
            log_once("center_stop.keep", "center_stop: could not keep a checkpoint in the Pokémon Center (the older one stays)")

    def _stop_by_center(self, target, stop_at_maps=()) -> None:
        """On a trip to `target`: is there a Pokémon Center in this town (its door on this map, on our side of it)? Then go in first, if there is something to heal or to keep."""
        from knowledge.map_graph import MAP_KIND, nearest_of_kind, node_for
        if not house_rules.level_rule() or self._in_town_visit or stop_at_maps or MAP_KIND.get(tuple(target)[:2]) == "pokecenter" or self.reader.detect_context() != GameContext.OVERWORLD:
            return
        try:
            here = tuple(self.reader.read_current_map())
            near = nearest_of_kind(node_for(*here, *self.reader.read_player_pos()), ("pokecenter",))
            if not near or len(near[1]) != 1 or near[1][0][0] != "warp":
                return
            center = tuple(near[0][:2])
            stamp = self._center_stamp(center)
            if stamp == self._center_shut or stamp == self.ltm.data.get("center_stop") and not self._party_needs_heal():
                return
        except Exception:
            log_once("center_stop.stop", "center_stop: could not tell whether a Pokémon Center is on the way (walking on)")
            return
        trip, self._in_town_visit = self._trip, True
        try:
            self._go_to(f"map:{center[0]},{center[1]}", mode="flee")
            if self._center_here() == center:
                self._heal_while_here()
                seen = self.ltm.data.setdefault("pc_visited", [])
                if here in self._PC_TOWNS and (key := f"{here[0]},{here[1]}") not in seen:
                    seen.append(key)
        finally:
            self._in_town_visit, self._trip = False, trip
        if (self.ltm.data.get("center_stop") or [None])[0] != list(center) or self._nurse_failed:
            self._center_shut = stamp                                 # it did not work: not again before something has changed
