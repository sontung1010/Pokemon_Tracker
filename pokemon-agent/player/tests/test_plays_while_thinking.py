"""The game runs on while the model thinks: NativeMGBAClient.play_until and AgentClient._ask."""
import threading
from types import SimpleNamespace as NS

import pytest

from agent.lm_studio_client import AgentClient
from game.constants import Addr

core = pytest.importorskip("game.mgba_core")


class Viewer:
    fps, thought, stop = 600, 123.0, False


def emulator(monkeypatch, viewer, party=6):
    m = core.NativeMGBAClient.__new__(core.NativeMGBAClient)
    m._h, m._viewer, m.frames, m.keys = None, viewer, 0, []
    monkeypatch.setattr(core, "lib", NS(pycore_set_keys=lambda h, k: m.keys.append(k)))
    monkeypatch.setattr(m, "read8", lambda a: party if a == Addr.PARTY_COUNT else 0, raising=False)
    monkeypatch.setattr(m, "run_frames", lambda n: setattr(m, "frames", m.frames + n), raising=False)
    return m


def client(m, cycling=False):
    c = AgentClient.__new__(AgentClient)
    c.mgba, c.reader = m, NS(read_flag=lambda f: cycling)
    return c


def slow(seen, m, frames=20):
    """A model that answers once the game has run on for `frames` frames; it notes the thread it was called in."""
    def call():
        seen.append(threading.current_thread())
        for _ in range(500):
            if m.frames >= frames:
                return "answer"
            threading.Event().wait(0.01)
        return "the game stood still"
    return call


def test_the_game_runs_on_with_no_key_pressed_until_the_answer_is_there(monkeypatch):
    m, seen = emulator(monkeypatch, Viewer()), []
    assert client(m)._ask(slow(seen, m)) == "answer"
    assert seen[0] is not threading.current_thread() and set(m.keys) == {0} and m._viewer.thought == 0
    ran = m.frames
    threading.Event().wait(0.03)
    assert m.frames == ran                                  # and not a frame longer


def test_the_brake_is_held_on_the_cycling_road(monkeypatch):
    m = emulator(monkeypatch, Viewer())
    assert client(m, cycling=True)._ask(slow([], m)) == "answer"
    assert core._mask(["B"]) in m.keys and m.keys[-1] == 0


@pytest.mark.parametrize("viewer, party", [(None, 6), (Viewer(), 0)])
def test_unwatched_or_on_the_title_screen_it_just_waits(monkeypatch, viewer, party):
    m = emulator(monkeypatch, viewer, party)
    assert client(m)._ask(lambda: "answer") == "answer" and m.frames == 0


def test_an_error_of_the_call_reaches_the_caller(monkeypatch):
    def fail():
        raise ValueError("no such model")
    with pytest.raises(ValueError, match="no such model"):
        client(emulator(monkeypatch, Viewer()))._ask(fail)


def test_closing_the_window_ends_the_wait_at_once(monkeypatch):
    v = Viewer()
    v.stop = True
    m = emulator(monkeypatch, v)

    def end():
        raise KeyboardInterrupt
    monkeypatch.setattr(m, "flush_viewer", end, raising=False)
    never = threading.Event()
    with pytest.raises(KeyboardInterrupt):
        client(m)._ask(never.wait)
    never.set()


def test_at_max_the_wait_is_faster_than_normal_speed_but_not_flat_out(monkeypatch):
    v = Viewer()
    v.fps = 0
    m = emulator(monkeypatch, v)
    pauses = []

    class Done:
        def is_set(self):
            return len(pauses) == 10

        def wait(self, secs):
            pauses.append(secs)
    m.play_until(Done())
    assert m.frames == 100 and pauses == [1 / 60] * 10         # 10 frames for each 1/60 s
