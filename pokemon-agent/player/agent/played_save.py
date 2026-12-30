"""The agent's progress as a normal .sav file, to play on yourself: ../agent-saves/<the name of the save the game began with>.

A run keeps its progress in emulator states; the game itself writes its battery save only when somebody saves in its menu. So whenever the agent stands free on the map
the moment is kept (field.ss1 in the run's folder), and once a minute and at the end a second process loads it into an emulator of its own, saves there through the
game's menu and puts the file in place. The game on screen does not notice.

A game is known by the working copy it began with, <name>-<date>-<time> (play.sh makes it); the journal carries that, so a resumed run knows it too. A file in agent-saves
that is not the last one written for the same game (it is from an earlier game, or the user played on it) is renamed, never overwritten."""
import fcntl
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

from agent.skills.base import log_once
from config import AGENT_SAVES_DIR, PROJECT_ROOT, ROM_PATH

STAMP = re.compile(r"-\d{8}-\d{6}$")
EVERY = 60                                          # seconds between two files
SLOT = 14 * 4096                                    # the game keeps two saves in turn, 14 sectors each, and loads the one with the higher number
SIZE = 128 * 1024


def game_id(ltm, start_save="", start_state="") -> str:
    """Which game a run plays, kept in its journal."""
    if start_state:
        known = ltm.data.get("played_game") or _began_with(Path(start_state))
    else:
        known = Path(start_save).stem if start_save else ""
    ltm.data["played_game"] = known or f"{Path(ROM_PATH).stem}-{time.strftime('%Y%m%d-%H%M%S')}"          # a new game: called like the ROM, as emulators do
    return ltm.data["played_game"]


def _began_with(state: Path) -> str:
    """For checkpoints from before 2026-12-30, which do not say it: the save of the newest run, up to the checkpoint's own, that began with one."""
    run = state.resolve().parent.parent
    for meta in sorted(run.parent.glob("*/meta.json"), reverse=True):
        try:
            if meta.parent.name <= run.name and (save := json.loads(meta.read_text()).get("start_from_save")):
                return Path(save).stem
        except (OSError, ValueError):
            pass
    return ""


def target(game: str) -> Path:
    return AGENT_SAVES_DIR / (STAMP.sub("", game) + ".sav")


class PlayedSave:
    """Keeps the file up to date while a run plays. Never raises: a missing copy must not end a run."""
    def __init__(self, mgba, reader, game: str, run_dir, over=lambda: False):
        """`over()`: is this moment going to be taken back (somebody went over the level cap)?"""
        self.mgba, self.reader, self.game, self.field, self.over = mgba, reader, game, Path(run_dir) / "field.ss1", over
        self._at, self._fresh, self._child = time.monotonic(), False, None

    def tick(self) -> None:
        """After every tool call: keep the moment if the game could be saved now."""
        try:
            self._keep()
            if self._fresh and time.monotonic() - self._at >= EVERY and (self._child is None or self._child.poll() is not None):
                self._export()
        except Exception:
            log_once("played_save.tick", "played_save: the copy in agent-saves was not updated (will try again)")

    def close(self) -> None:
        """The run is over: the last moment on the map goes into the file."""
        try:
            self._keep()
        except Exception:
            log_once("played_save.keep", "played_save: the last moment could not be kept (the one before it is used)")
        try:
            if self._fresh:
                self._export()                          # it waits for one still at work, and outlives this process
        except Exception:
            log_once("played_save.close", "played_save: the copy in agent-saves was not updated")

    def _keep(self) -> None:
        from game.state import GameContext
        if self.reader.detect_context() == GameContext.OVERWORLD and not self.reader.trainer_approaching() and not self.over() and self.mgba.save_state_file(str(self.field)):
            self._fresh = True

    def _export(self) -> None:
        self._at, self._fresh = time.monotonic(), False
        with open(self.field.with_name("played_save.log"), "w") as log:
            self._child = subprocess.Popen(["nice", sys.executable, "-m", "agent.played_save", str(self.field), self.game], cwd=PROJECT_ROOT, start_new_session=True,
                                           stdin=subprocess.DEVNULL, stdout=log, stderr=log)


# ── the second process ──────────────────────────────────────────────────
def export(state, game: str) -> str:
    AGENT_SAVES_DIR.mkdir(parents=True, exist_ok=True)
    with open(AGENT_SAVES_DIR / ".lock", "w") as lock, tempfile.TemporaryDirectory(prefix="played-save-") as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        kept, sav = Path(tmp) / "field.ss1", Path(tmp) / "game.sav"
        shutil.copyfile(state, kept)                    # the run goes on replacing it: read the save and the state from the same one
        before = cartridge_in(kept.read_bytes()) or b"\xff" * SIZE
        sav.write_bytes(before)
        said = _save_in_game(kept, sav, Path(tmp))
        after = only_the_new_slot(before, sav.read_bytes())
        if after is None:
            return f"not saved: {said}"
        sav.write_bytes(after)
        return publish(sav, target(game), game)


def cartridge_in(state: bytes) -> bytes | None:
    """The battery save inside a state file: a PNG whose gbAx chunks hold a tag, a length and packed data; tag 2 is the save."""
    at = 8
    while at + 8 <= len(state):
        size, kind = struct.unpack(">I4s", state[at:at + 8])
        body = state[at + 8:at + 8 + size]
        if kind == b"gbAx" and struct.unpack("<I", body[:4])[0] == 2:
            data = zlib.decompress(body[8:])
            return data if len(data) == SIZE else None
        at += 12 + size
    return None


def _save_in_game(state: Path, sav: Path, tmp: Path) -> str:
    from agent.lm_studio_client import AgentClient
    from game.memory_reader import LeafGreenReader
    from game.mgba_core import NativeMGBAClient
    from memory.long_term import LongTermMemory
    mgba = NativeMGBAClient(show_window=False)
    try:
        if not mgba.load_save(str(sav)) or not mgba.load_state_file(str(state)):
            return "the state or the save could not be loaded"
        mgba.tick(30)
        said = AgentClient(mgba, LeafGreenReader(mgba, decrypt=True), LongTermMemory(path=tmp / "ltm.json"))._save_game()
        mgba.tick(60)                                   # until the emulator has written the file
        return said
    finally:
        mgba.close()


def only_the_new_slot(before: bytes, after: bytes) -> bytes | None:
    """`after` without the save that was in it already: a later one, from a time line that was undone, would win over the new one. None when nothing was saved."""
    new = [before[i * SLOT:(i + 1) * SLOT] != after[i * SLOT:(i + 1) * SLOT] for i in (0, 1)]
    if sum(new) != 1:
        return None
    old = new.index(False) * SLOT
    return after[:old] + b"\xff" * SLOT + after[old + SLOT:]


def publish(sav: Path, dest: Path, game: str) -> str:
    """Put the file in place. What is there and not ours to replace gets another name first."""
    if _open_elsewhere(dest):
        return f"{dest.name} is open in another program: left alone"
    note = dest.with_name(f".{dest.stem}.json")
    if dest.exists():
        try:
            last = json.loads(note.read_text())
        except (OSError, ValueError):
            last = {}
        if last != {"game": game, "sha256": _sha(dest)}:
            stem = f"{dest.stem} (until {time.strftime('%Y-%m-%d %H.%M', time.localtime(dest.stat().st_mtime))})"
            aside, n = dest.with_name(f"{stem}.sav"), 1
            while aside.exists():
                n += 1
                aside = dest.with_name(f"{stem} {n}.sav")
            dest.rename(aside)
    part = dest.with_name(f".{dest.stem}.part")
    shutil.copyfile(sav, part)
    note.write_text(json.dumps({"game": game, "sha256": _sha(part)}))
    os.replace(part, dest)
    return f"saved {dest}"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _open_elsewhere(p: Path) -> bool:
    """An emulator that has the file open would go on writing to the replaced one, and the user's progress would be gone."""
    for fd in Path("/proc").glob("[0-9]*/fd/*"):
        try:
            if os.readlink(fd) == str(p.resolve()):
                return True
        except OSError:
            pass
    return False


if __name__ == "__main__":
    print(export(*sys.argv[1:3]))
