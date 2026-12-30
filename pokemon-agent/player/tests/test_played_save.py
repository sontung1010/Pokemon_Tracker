"""The agent's progress as a .sav file in agent-saves (agent/played_save.py): the right name, nothing of the user's lost, and a broken copy never ends a run."""
import json
import struct
import zlib
from types import SimpleNamespace

import pytest

from agent import played_save as P
from game.state import GameContext

GAME = "my-team-20261229-235735"


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "AGENT_SAVES_DIR", tmp_path / "agent-saves")
    (tmp_path / "agent-saves").mkdir()
    return tmp_path / "agent-saves"


def put(tmp_path, content, game=GAME):
    new = tmp_path / "new.sav"
    new.write_bytes(content)
    return P.publish(new, P.target(game), game)


def savs(folder):
    return {p.name: p.read_bytes() for p in folder.glob("[!.]*.sav")}


def test_the_file_has_the_name_of_the_save_the_game_began_with():
    assert P.target(GAME).name == "my-team.sav"
    assert P.target("my-team-2").name == "my-team-2.sav"


def test_the_same_game_replaces_its_own_file(tmp_path, folder):
    put(tmp_path, b"one")
    put(tmp_path, b"two")
    assert savs(folder) == {"my-team.sav": b"two"}


def test_a_file_the_user_played_on_is_kept(tmp_path, folder):
    put(tmp_path, b"one")
    (folder / "my-team.sav").write_bytes(b"the user's progress")
    put(tmp_path, b"two")
    left = savs(folder)
    assert left.pop("my-team.sav") == b"two" and list(left.values()) == [b"the user's progress"]


def test_another_game_from_the_same_save_keeps_the_first_ones_file(tmp_path, folder):
    for i in range(3):                                          # in the same minute: the names must differ all the same
        put(tmp_path, b"%d" % i, f"my-team-20261230-00000{i}")
    left = savs(folder)
    assert left.pop("my-team.sav") == b"2" and sorted(left.values()) == [b"0", b"1"]


def test_a_file_that_was_there_before_is_kept(tmp_path, folder):
    (folder / "my-team.sav").write_bytes(b"put here by hand")
    put(tmp_path, b"one")
    assert b"put here by hand" in savs(folder).values()


def test_a_file_open_in_another_program_is_left_alone(tmp_path, folder):
    put(tmp_path, b"one")
    with open(folder / "my-team.sav", "r+b"):
        assert "left alone" in put(tmp_path, b"two")
    assert savs(folder) == {"my-team.sav": b"one"}


def test_only_the_new_save_stays_in_the_file():
    a, b, rest = b"a" * P.SLOT, b"b" * P.SLOT, b"r" * (P.SIZE - 2 * P.SLOT)
    empty = b"\xff" * P.SLOT
    assert P.only_the_new_slot(a + b + rest, b"n" * P.SLOT + b + rest) == b"n" * P.SLOT + empty + rest
    assert P.only_the_new_slot(a + b + rest, a + b"n" * P.SLOT + rest) == empty + b"n" * P.SLOT + rest
    assert P.only_the_new_slot(a + b + rest, a + b + rest) is None


def test_the_battery_save_is_read_from_a_state_file():
    def chunk(kind, body):
        return struct.pack(">I4s", len(body), kind) + body + b"crc!"
    save = bytes(range(256)) * 512
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IDAT", b"picture") + chunk(b"gbAx", struct.pack("<II", 1, 3) + zlib.compress(b"abc"))
    assert P.cartridge_in(png + chunk(b"IEND", b"")) is None
    assert P.cartridge_in(png + chunk(b"gbAx", struct.pack("<II", 2, len(save)) + zlib.compress(save)) + chunk(b"IEND", b"")) == save


def test_a_resumed_run_knows_its_game(tmp_path):
    ltm = SimpleNamespace(data={})
    assert P.game_id(ltm, f"/x/{GAME}.sav") == GAME == ltm.data["played_game"]
    assert P.game_id(ltm, "", tmp_path / "runs/b/checkpoints/c.ss1") == GAME                      # the journal carries it
    assert P.game_id(ltm) != GAME                                                              # a new game is another one


def test_an_old_checkpoint_finds_the_save_its_game_began_with(tmp_path):
    for run, save in (("20261228-1", "/x/other-20261228-000000.sav"), ("20261229-1", f"/x/{GAME}.sav"), ("20261229-2", ""), ("20261230-1", "/x/later-20261230-000000.sav")):
        (tmp_path / run / "checkpoints").mkdir(parents=True)
        (tmp_path / run / "meta.json").write_text(json.dumps({"start_from_save": save}))
    assert P.game_id(SimpleNamespace(data={}), "", tmp_path / "20261229-2/checkpoints/final.ss1") == GAME


class Run:
    """A run whose screen the test sets."""
    def __init__(self, tmp_path, monkeypatch):
        self.now, self.started, self.context, self.coming = 1000.0, [], GameContext.OVERWORLD, False
        monkeypatch.setattr(P.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(P.subprocess, "Popen", lambda cmd, **_: self.started.append(cmd) or SimpleNamespace(poll=lambda: self.code))
        self.code, self.kept = 0, 0
        reader = SimpleNamespace(detect_context=lambda: self.context, trainer_approaching=lambda: self.coming)
        self.save = P.PlayedSave(SimpleNamespace(save_state_file=self.keep), reader, GAME, tmp_path)

    def keep(self, path):
        self.kept += 1
        return True


def test_once_a_minute_and_only_while_the_last_one_is_done(tmp_path, monkeypatch):
    r = Run(tmp_path, monkeypatch)
    r.save.tick()
    assert (r.kept, len(r.started)) == (1, 0)
    r.now += P.EVERY
    r.save.tick()
    r.save.tick()
    assert len(r.started) == 1
    r.now, r.code = r.now + P.EVERY, None                         # the one before is still at work
    r.save.tick()
    assert len(r.started) == 1


@pytest.mark.parametrize("context, coming", [(GameContext.IN_BATTLE, False), (GameContext.DIALOG_OPEN, False), (GameContext.OVERWORLD, True)])
def test_a_moment_the_game_cannot_be_saved_in_is_not_kept(tmp_path, monkeypatch, context, coming):
    r = Run(tmp_path, monkeypatch)
    r.context, r.coming = context, coming
    r.now += P.EVERY
    r.save.tick()
    r.save.close()
    assert (r.kept, r.started) == (0, [])


def test_closed_in_a_battle_the_moment_before_it_is_used(tmp_path, monkeypatch):
    r = Run(tmp_path, monkeypatch)
    r.save.tick()
    r.context = GameContext.IN_BATTLE
    r.save.close()
    assert (r.kept, len(r.started)) == (1, 1)


def test_a_failure_never_reaches_the_run(tmp_path, monkeypatch):
    r = Run(tmp_path, monkeypatch)
    r.save.tick()
    r.save.reader = None
    r.save.tick()
    r.save.close()
    assert len(r.started) == 1                                    # what was kept before is still written


def test_a_moment_that_will_be_taken_back_is_not_kept(tmp_path, monkeypatch):
    r = Run(tmp_path, monkeypatch)
    r.save.over = lambda: ["Ivysaur"]
    r.save.tick()
    assert r.kept == 0
