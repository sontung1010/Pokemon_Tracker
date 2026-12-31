"""hm_helper: bring one boxed Pokémon along to carry the HM moves the main team must not learn, and send it home again.

The main six are together as much as possible (the player, 2026-12-31): a trip that needs Cut or Strength fetches the helper first (_fetch_for_trip), and the next Pokémon Center after the work is
done takes it back (cap_bench._team_at_pc). journal: helper_for = {"move", "visits"}, what it was fetched for and has not done yet."""
from agent.skills.base import log_once
from game.state import GameContext
from knowledge import house_rules, hm_policy

WAITS_VISITS = 3                # Pokémon Centers a helper may pass without having used the move it was fetched for: then it was not needed after all


def boxed_helper(reader, ltm, move: str):
    main = set(ltm.data.get("main_team") or [])                    # one of the six may wait in the PC too: it is no helper
    return hm_policy.best_helper([m for m in reader.read_boxes() if m["personality"] not in main], move)


def helper_ready(reader, ltm, move: str) -> bool:
    """Could a helper from the PC do `move` right away: it knows it, or we have the HM and it can learn it?"""
    if not house_rules.swaps_locked():
        return False
    try:
        from knowledge.tmhm import resolve_tmhm
        pick = boxed_helper(reader, ltm, move)
        return pick is not None and (move in (pick.get("move_names") or []) or resolve_tmhm(move) in dict(reader.read_tmhm_pocket()))
    except Exception:
        log_once("hm_helper.ready", "hm_helper: could not tell whether a helper waits in the PC (taken as no)")
        return False


class HMHelperMixin:
    def _boxed_helper(self, move: str):
        return boxed_helper(self.reader, self.ltm, move)

    def _helper_ready(self, move: str) -> bool:
        """Could a helper from the PC do `move` right away: it knows it, or we have the HM and it can learn it?"""
        return house_rules.swaps_locked() and helper_ready(self.reader, self.ltm, move)

    def _cut_at_hand(self) -> bool:
        """Can the team get through a Cut tree, with a helper fetched from the PC if need be?"""
        return self._knows_cut() or self._helper_ready("Cut")

    def _hm_for_trip(self, destination: str) -> tuple:
        """(the HM move the way to `destination` needs that nobody in the party knows and a helper in the PC does, the Pokémon Center nearest to where it is needed), or ("", None)."""
        from knowledge.map_graph import nearest_of_kind, node_for, route_to
        if not house_rules.swaps_locked() or self.reader.detect_context() != GameContext.OVERWORLD:
            return "", None
        try:
            target = self._resolve_destination(destination)[0]
            if target is None:
                return "", None
            here = node_for(*tuple(self.reader.read_current_map()), *self.reader.read_player_pos())
            from knowledge.gates import HM_BADGE, unmet_gates
            badges = self.reader.read_badges()[1]

            def fetchable(req) -> bool:
                return req.kind == "hm" and req.value in hm_policy.HELPER_ONLY + hm_policy.LAST_RESORT and req.value in HM_BADGE \
                    and bool(badges >> HM_BADGE[req.value][1] & 1) and self._helper_ready(req.value)

            # Exact routes only (coarse=False): the region-blind fallback of route_to does not see the tree and calls the shut road a way round.
            shut, first = set(), None
            for _ in range(6):
                route = route_to(here, tuple(target), avoid_maps=self._avoid_maps, avoid_edges=shut, coarse=False)
                if not route:
                    break
                lacks = unmet_gates(route, self._gate_ok)
                if not lacks:
                    return "", None                                                      # a way without the HM: no helper
                if first is None and all(fetchable(req) for _i, req in lacks):
                    i, req = lacks[0]
                    first = (req.value, here if i == 0 else route[i - 1][2])
                i = lacks[0][0]
                shut.add((here if i == 0 else route[i - 1][2], route[i][0], route[i][1]))
            if first:
                near = nearest_of_kind(first[1], ("pokecenter",))
                return (first[0], tuple(near[0][:2])) if near else ("", None)
            return "", None
        except Exception:
            log_once("hm_helper.trip", "hm_helper: could not tell whether the trip needs an HM (walking as before)")
            return "", None

    def _fetch_for_trip(self, destination: str, mode: str, auto_trainers: bool, resume_call) -> str:
        """Before a trip that needs a helper: fetch it, from the PC nearest to the place where it is needed, so that the six stay together until there.
        '' = go on; else why the trip stops here (a battle on the way to the PC, or the PC did not do it)."""
        move, center = self._hm_for_trip(destination)
        if not move:
            return ""
        if tuple(self.reader.read_current_map()) != center:
            out = self._go_to(f"map:{center[0]},{center[1]}", mode=mode, auto_trainers=auto_trainers, resume_call=resume_call)
            if tuple(self.reader.read_current_map()) != center:
                return out
        out = self._hm_helper(move)
        if self.reader.detect_context() != GameContext.IN_BATTLE and any(move in (p.move_names or []) for p in self.reader.read_party()):
            return ""
        return f"The way needs {move}, and the HM helper has to come from the PC first: {out} Then call {resume_call or 'the same tool'} again."

    def _hm_used(self, label: str) -> None:
        """The field move `label` worked: the helper has done what it was fetched for."""
        if (self.ltm.data.get("helper_for") or {}).get("move") == label:
            self.ltm.data["helper_for"] = {}

    def _hm_needed(self) -> set:
        """The HM moves a helper in the team is still needed for, seen from a Pokémon Center."""
        need = {(self.ltm.data.get("helper_for") or {}).get("move")} - {None, ""}
        if self._boss_place()[1] in hm_policy.CUT_GYMS and self._in_boss_town():
            party = self.reader.read_party()
            if not house_rules.train_first(self.ltm, party) and not house_rules.road_wait(self.ltm, party):          # the tree before his gym grows again whenever we come back
                need.add("Cut")
        return need - {m for p in self.reader.read_party() if not house_rules.is_helper(p) for m in (p.move_names or [])}

    def _count_visit(self) -> None:
        """A new visit to a Pokémon Center: a helper that never got to work does not stay for ever."""
        job = self.ltm.data.get("helper_for") or {}
        if job.get("move"):
            job = {**job, "visits": job.get("visits", 0) + 1}
            self.ltm.data["helper_for"] = job if job["visits"] <= WAITS_VISITS else {}

    def _hm_rule(self, move: str, slot: int | None, party) -> tuple[list | None, str]:
        """(party slots that may be taught the HM `move`, note). None = nobody here may: the note says what happens instead."""
        if not house_rules.swaps_locked():
            return ([slot] if slot is not None else list(range(len(party)))), ""
        able = [i for i, p in enumerate(party) if hm_policy.learns(p.species_id, move)]
        helpers = [i for i in able if house_rules.is_helper(party[i])]
        ready = bool(helpers) or self._boxed_helper(move) is not None
        if slot is not None:
            if house_rules.is_helper(party[slot]):
                return [slot], ""
            why = hm_policy.refusal(move, party[slot], ready)
            return (None, why) if why else ([slot], "")
        if helpers:
            return helpers, ""
        good = [i for i in able if not hm_policy.refusal(move, party[i], ready)]
        return (good, "") if good else (None, f"Nobody in the main team should learn {move}.")

    def _hm_helper(self, move: str = "") -> str:
        """With `move`: fetch a helper from the PC, put it in the last slot and teach it. Without: send the helper home and take the main member back."""
        if not house_rules.swaps_locked():
            return "The team is not locked: use pc('swap') and teach_move()."
        party = self.reader.read_party()
        mine = [p for p in party if house_rules.is_helper(p)]
        if not str(move or "").strip():
            return self._helper_home(party, mine)
        from knowledge.tmhm import TMHM, resolve_tmhm
        iid = resolve_tmhm(move)
        name = TMHM[iid][1] if iid in TMHM else ""
        if name not in hm_policy.GOOD + hm_policy.LAST_RESORT + hm_policy.HELPER_ONLY:
            return f"{move!r} is not an HM move. hm_helper(move='Cut') brings a helper, hm_helper() sends it home."
        if any(name in (p.move_names or []) for p in party):
            return f"The party can already use {name}: go on."
        self.ltm.data["helper_for"] = {"move": name, "visits": 0}
        if iid not in dict(self.reader.read_tmhm_pocket()):
            return f"You do not have the HM for {name} yet."
        if not any(hm_policy.learns(p.species_id, name) for p in mine):
            pick = self._boxed_helper(name)
            if pick is None:
                self.ltm.data["helper_wanted"] = name
                return (f"No Pokémon in the PC can learn {name}. Catch one (it is only the HM helper): {hm_policy.where_to_catch(name)}. Then call hm_helper(move='{name}') again.")
            boxed = f"{pick['box'] + 1}:{pick['slot']}"
            if len(party) < 6 and not mine:                         # a free slot: nobody has to leave
                res = self._pc_withdraw(boxed)
            else:
                rooted = {p.personality for p, xp in zip(party, self.reader.read_party_exp()) if xp == 0}
                under = [p for p in party if p.level < house_rules.cap(self.ltm)[0]] if house_rules.level_rule() else party          # who is at the cap is here for the boss
                out = mine[0] if mine else hm_policy.leaver(under or party, house_rules.training(self.ltm, under or party), rooted)
                if out is None:
                    return "Nobody can make room yet: a Pokémon with 0 EXP becomes level 0 in the PC. Let one of the lower-priority members share in a wild battle first (switch training), then call again."
                slot = next(i for i, p in enumerate(party) if p.personality == out.personality) + 1
                res = self._pc_swap(str(slot), boxed, force=True)
            if "Withdrew" not in res:
                return res
            party = self.reader.read_party()
        self.ltm.data["helper_wanted"] = ""
        slot = next((i for i, p in enumerate(party) if house_rules.is_helper(p) and hm_policy.learns(p.species_id, name)), None)
        if slot is None:
            return "The helper did not arrive in the party: call hm_helper again."
        taught = self._teach_move(name, str(slot + 1))
        return f"{party[slot].species_name} is the HM helper in the last slot. {taught} It never fights. When the way is clear, the next Pokémon Center takes it back and the main Pokémon returns."

    def _helper_home(self, party, mine) -> str:
        self.ltm.data["helper_for"] = {}
        main = set(self.ltm.data.get("main_team") or [])
        away = [m for m in self.reader.read_boxes() if m["personality"] in main]
        if house_rules.level_rule():                             # who is at the cap stays there until the boss (cap_bench)
            away = [m for m in away if m["level"] < house_rules.cap(self.ltm)[0]]
        if not mine and not away:
            return "The main team is complete, no HM helper is with you."
        if not away:
            return self._pc_deposit(str(party.index(mine[0]) + 1), force=True)
        out = self._pc_deposit(str(party.index(mine[0]) + 1), force=True) + " " if mine else ""
        if mine and not out.startswith("Deposited"):
            return out.strip()
        return out + self._pc_withdraw(f"{away[0]['box'] + 1}:{away[0]['slot']}")

    def _full_team_first(self, boss: str) -> str:
        """Bosses are fought with the main six: '' or what to do first."""
        if not house_rules.swaps_locked() or not any(house_rules.is_helper(p) for p in self.reader.read_party()):
            return ""
        return f"An HM helper is in the team. {boss} is fought with the full main six: call hm_helper() first (it goes to the PC and brings your Pokémon back)."
