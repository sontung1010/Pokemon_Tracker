"""hm_helper: bring one boxed Pokémon along to carry the HM moves the main team must not learn, and send it home again."""
from knowledge import house_rules, hm_policy


class HMHelperMixin:
    def _boxed_helper(self, move: str):
        return hm_policy.best_helper(self.reader.read_boxes(), move)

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
                out = mine[0] if mine else hm_policy.leaver(party, house_rules.training(self.ltm, party), rooted)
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
        return f"{party[slot].species_name} is the HM helper in the last slot. {taught} It never fights. When the way is clear, hm_helper() sends it home and brings the main Pokémon back."

    def _helper_home(self, party, mine) -> str:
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
