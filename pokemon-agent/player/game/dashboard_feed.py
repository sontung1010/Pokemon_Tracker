"""Feeds the dashboard window. Same interface as PygameViewer, but frames and live values go to files in shared memory;
../dashboard/server.py shows them. FEED_DIR/frame: 240x160 RGBX. FEED_DIR/state.json: the values. FEED_DIR/control.json: {"paused", "fps", "stop"} from the window; "stop" ends the run at the next decision, never halfway through a menu."""
import json
import mmap
import os
import signal
import time
from pathlib import Path
from types import SimpleNamespace

from config import VIEWER_FPS

DIR = Path(os.environ.get("FEED_DIR") or f"/dev/shm/pokemon-agent-{os.getuid()}")


def _write(path: Path, obj) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False))
    os.replace(tmp, path)


class DashboardFeed:
    def __init__(self, width: int, height: int):
        DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.size = width * height * 4
        with open(DIR / "frame", "wb") as f:
            f.write(bytes(self.size))
        self._file = open(DIR / "frame", "r+b")
        self._map = mmap.mmap(self._file.fileno(), self.size)
        self.fps, self.paused, self.stop = VIEWER_FPS, False, False
        self._due = self._drawn = self._state_at = self._control_at = 0.0
        self._control_mtime = None
        self.snapshot = None                              # set by attach(): () -> dict
        self.thought = 0                                  # since when the model thinks (0 = it does not); the game runs on meanwhile
        self.state = {"pid": os.getpid(), "started": time.time()}

    # ── called by the emulator ──────────────────────────────────────────
    def render(self, buf) -> None:
        now = time.perf_counter()
        if now - self._control_at > 0.2:
            self._control(buf)
            now = self._control_at = time.perf_counter()
        if self.fps > 0 and self.snapshot and not self.stop:                 # full speed until the save is loaded
            if now - self._due > 0.25:
                self._due = now
            self._due += 1.0 / self.fps
            if self._due > now:
                time.sleep(self._due - now)
                now = time.perf_counter()
        if now - self._drawn >= 1 / 70:                     # every frame at normal speed (60 a second)
            self._map[:] = bytes(buf)
            self._drawn = now
        if now - self._state_at >= 0.4:
            self._publish()

    def flush(self, buf) -> None:
        """The model starts to think (NativeMGBAClient.play_until ends it)."""
        self._map[:] = bytes(buf)
        self.thought = time.time()
        self._control(buf)
        self._publish()
        if self.stop:
            os.kill(os.getpid(), signal.SIGTERM)          # main.py saves a checkpoint and ends

    def close(self) -> None:
        self.state["ended"] = time.time()
        self.thought = 0
        self._publish()

    # ── inside ──────────────────────────────────────────────────────────
    def _control(self, buf) -> None:
        path = DIR / "control.json"
        while True:
            try:
                m = path.stat().st_mtime_ns
                if m != self._control_mtime:
                    c = json.loads(path.read_text())
                    self.fps, self.paused, self.stop, self._control_mtime = max(0, int(c.get("fps", self.fps))), bool(c.get("paused")), bool(c.get("stop")), m
            except (OSError, ValueError, TypeError):
                pass
            if self.stop or not self.snapshot or not (self.paused or self._unwatched()):        # it loads the save first, then waits for play
                return
            if not self.state.get("paused") or "party" not in self.state:
                self._map[:] = bytes(buf)
                self._publish()
            time.sleep(0.15)

    @staticmethod
    def _unwatched() -> bool:
        """The dashboard's server renews FEED_DIR/lease every second. No server, nobody watching: the game waits."""
        try:
            return time.time() - (DIR / "lease").stat().st_mtime > 15
        except OSError:
            return True

    def _publish(self) -> None:
        self._state_at = time.perf_counter()
        try:
            if self.snapshot:
                self.state.update(self.snapshot(), read_error="")
        except Exception as e:                            # a half-loaded map must never stop the game
            self.state["read_error"] = type(e).__name__
        self.state.update(paused=self.paused, fps=self.fps, thinking=self.thought, at=time.time())
        try:
            _write(DIR / "state.json", self.state)
        except OSError:
            pass


def attach(mgba, ltm, client, run_dir="", model="", next_step=None) -> None:
    """Start sending live values, read with a reader of our own so the agent's cached reads are never touched."""
    feed = mgba._viewer
    if not isinstance(feed, DashboardFeed):
        return
    from game.constants import Addr
    from game.memory_reader import LeafGreenReader, active_slot
    from game.state import GameContext
    from knowledge import house_rules, key_fights
    from knowledge.cap_plan import TRAINER_FLAG_START
    from knowledge.growth import exp_for_level
    from knowledge.data.growth_data import GROWTH_RATE
    from knowledge.boss_plan import place_of
    from knowledge.data.move_data import MOVE_DATA
    from knowledge.mon_quality import nature_effect, nature_name, projected_stats
    from knowledge.places import place_name
    from knowledge.shopping import ITEM_NAMES
    r = LeafGreenReader(mgba, decrypt=True)
    seen = {"gyms": set(ltm.data.get("gyms_beaten", [])), "hof": None, "before": [], "fighting": False, "against": ""}
    feed.state.update(run=str(run_dir), model=model, journal=str(Path(ltm.path).parent.name))

    def mon(p, exp):
        """Everything the window shows of one Pokémon. One from the PC (a SimpleNamespace of read_boxes) has no HP and stats of its own: it comes out healed, with those of its level."""
        rate = GROWTH_RATE.get(p.species_id, 0)
        lo, hi = (exp_for_level(rate, p.level) if p.level > 1 else 0), exp_for_level(rate, min(100, p.level + 1))
        ability, gender = r.read_traits(p)
        return {"id": p.species_id, "pid": p.personality, "ability": ability, "gender": gender, "nature": nature_name(p.personality), "nature_effect": nature_effect(p.personality),
                "ivs": list(p.ivs), "evs": list(p.evs), "name": p.species_name, "nick": p.nickname, "level": p.level, "hp": p.current_hp, "max": p.max_hp, "status": p.status,
                "exp": max(0, min(1, (exp - lo) / (hi - lo))) if exp is not None and hi > lo else 0,
                "moves": [[n, q] for n, q in zip(p.move_names, p.pp) if n], "item": ITEM_NAMES.get(p.held_item, "") if p.held_item else "", "stats": list(p.stats)}

    def stored(p):
        stats = projected_stats(p.species_id, p.ivs, p.evs, p.personality, p.level) or (1,) * 6
        full = [MOVE_DATA.get(m, (0, "", 0))[2] for m in p.move_names]
        return {**mon(SimpleNamespace(**{**vars(p), "stats": stats, "current_hp": stats[0], "max_hp": stats[0], "status": "healthy", "pp": full}), p.exp), "pc": True}

    def chosen(carried) -> list:
        """The six the player chose at the start, always in the same order, also while some of them wait in the PC; whoever is carried for the moment only (an HM helper, a catch) is not one of them."""
        main = ltm.data.get("main_team") or []
        here = {p["pid"]: p for p in carried}
        if not main:
            return carried
        boxes = {m["personality"]: m for m in r.read_boxes()} if set(main) - set(here) else {}
        return [here.get(pid) or stored(SimpleNamespace(**boxes[pid])) for pid in main if pid in here or pid in boxes]

    def battle(party) -> dict:
        """Both sides as they stand. The opponent's team is what it really has in this game's memory."""
        lead, team = r.read_enemy_lead(), r.read_enemy_party()
        trainer = bool(mgba.read32(Addr.BATTLE_TYPE_FLAGS) & Addr.BATTLE_TYPE_TRAINER)
        if not trainer:
            team = team[:1]
        at, us = place_of(lead, team), active_slot(r, party)
        if at is not None:
            team[at] = lead                                # the party block of the one that is out is stale
        elif team:                                         # the intro: the battle data are still those of the last battle
            at, us = 0, next((i for i, p in enumerate(party) if p.current_hp), None)
        who = r.read_trainer_opponent()
        if who and who[1] in ("RIVAL", "CHAMPION"):
            who = (*who[:2], r.read_rival_name() or who[2])
        state = []
        for side in (0, 1):
            extra = [label for key, label in (("confused", "Confused"), ("infatuated", "Infatuated"), ("wrapped", "Trapped"), ("escape_prevention", "Can't escape"), ("nightmare", "Nightmare"),
                                              ("cursed", "Cursed"), ("tormented", "Tormented")) if r.read_battle_volatiles(side).get(key)]
            state.append({"stages": r.read_stat_stages(side), "extra": extra + (["Leech Seed"] if r.is_seeded(side) else [])})
        field = r.read_battle_field()
        for side, there in zip(state, field.pop("sides")):
            side["field"] = there
        return {"trainer": trainer, "foes": [mon(f, None) for f in team], "foe_at": at, "us_at": us, "sides": state, **field,
                "who": {"class": who[1].title(), "name": who[2].title()} if who else None}

    def record(name, now):
        levels = seen["before"] or [[p["name"], p["level"]] for p in now]
        kept = ltm.data["boss_levels"] = [b for b in ltm.data.get("boss_levels", []) if b["boss"] != name]       # in the journal, so a resumed run keeps it
        kept.append({"boss": name, "team": levels, "best": max((lv for _, lv in levels), default=0), "at": time.time(), "lost": ltm.data.get("battles_lost", 0)})
        ltm.save()

    def snapshot() -> dict:
        party = r.read_party()
        exp = r.read_party_exp()
        ctx = r.detect_context()
        out = {"context": ctx.name, "party": [mon(p, exp[i] if i < len(exp) else None) for i, p in enumerate(party)]}
        out["six"] = chosen(out["party"])
        fight = ctx == GameContext.IN_BATTLE or (seen["fighting"] and mgba.read32(Addr.GMAIN_CALLBACK2) == Addr.CB2_PARTY_MENU and mgba.read8(Addr.BATTLE_OUTCOME) == 0)      # choosing the next one
        out["battle"] = battle(party) if fight else None
        if fight and not seen["fighting"]:
            seen["before"] = [[p["name"], p["level"]] for p in out["party"]]
            seen["against"] = key_fights.BY_TRAINER.get(mgba.read16(Addr.TRAINER_OPPONENT), "") if out["battle"]["trainer"] else ""
        seen["fighting"] = fight
        n, bits = r.read_badges()
        order = [p.personality for p in house_rules.training(ltm, house_rules.whole(party))]
        d = ltm.data
        top, who = house_rules.cap(ltm)
        sb2 = mgba.read32(Addr.SAVEBLOCK2_PTR)
        for g in d.get("gyms_beaten", []):
            if g not in seen["gyms"]:
                seen["gyms"].add(g)
                record(g, out["party"])
        beaten = key_fights.beaten(lambda trainer: r.read_flag(TRAINER_FLAG_START + trainer))
        if not fight and seen["against"]:                  # a gym leader and the champion are recorded above and below
            if seen["against"] in beaten and seen["against"] not in d.get("gyms_beaten", []) and not seen["against"].startswith("Champion"):
                record(seen["against"], out["party"])
            seen["against"] = ""
        hof = r.read_game_stat(Addr.GAME_STAT_ENTERED_HOF)
        if hof is not None and hof < 1000:
            if seen["hof"] is not None and hof == seen["hof"] + 1:
                record("Champion Blue" if hof == 1 else "Champion Blue (rematch)", out["party"])
            seen["hof"] = hof
        out.update(order=order, place=place_name(tuple(r.read_current_map())), money=r.read_money(), badges=n, badge_bits=bits, cap=top, cap_who=who, bosses=d.get("boss_levels", []), beaten=beaten,
                   dex=len(r.read_dex_national_ids()), won=d.get("battles_won", 0), lost=d.get("battles_lost", 0), fled=d.get("battles_fled", 0), hof=seen["hof"] or 0,
                   girl=bool(sb2 and mgba.read8(sb2 + 0x08)),           # which of the two characters the player is
                   time=[mgba.read16(sb2 + 0x0E), mgba.read8(sb2 + 0x10), mgba.read8(sb2 + 0x11)] if sb2 else None,
                   calls=getattr(client, "llm_calls", 0), tokens=getattr(client, "total_tokens", 0), next=next_step(r, ltm) if next_step else "")
        return out
    feed.snapshot = snapshot
