"""Plays a new game (no model) up to the Pokedex and saves it. usage: make_start_save.py OUT.sav [fps]"""

import os, sys, tempfile

R = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
out = os.path.abspath(sys.argv[1])
os.chdir(R)
sys.path.insert(0, R)
if os.path.exists(out):
    sys.exit(out + " already exists")
fps = sys.argv[2] if len(sys.argv) > 2 else "240"
os.environ.update(
    USE_VISION="false", SHOW_WINDOW="false" if fps == "0" else "true", VIEWER_FPS=fps, START_FROM_SAVE="", START_FROM_STATE="", START_NEW_GAME="true"
)
open(out, "wb").write(b"\xff" * 131072)
import main
from game.mgba_core import NativeMGBAClient as C
from game.state import GameContext as G

real = C.reset


def reset(self):
    if not getattr(self, "_blank", 0):
        self._blank = 1
        assert self.load_save(out)
    return real(self)


C.reset = reset
from agent.scripted_policy import ChainPolicy, FakeLLM
from memory.run_log import NullRunLog

t = tempfile.mkdtemp()
rt = main.build_runtime(ltm_path=t + "/l.json", journal_path=t + "/j.jsonl", verbose=False)
assert rt


class NG(ChainPolicy):
    def decide(self):
        if self.r.detect_context() != G.IN_BATTLE and not self.r.read_flag(0x829):
            self.history.append("quest")
            return "quest", {"name": "new_game defaults"}
        return super().decide()


p = NG(rt)
rt.client.llm = FakeLLM(p)
done = lambda: "ready" if rt.reader.read_flag(0x829) and rt.reader.detect_context() == G.OVERWORLD else ""
print(main.run_episode(rt, max_steps=200, max_wall_s=500, verbose=False, run_log=NullRunLog(), should_stop=done).reason)
print(rt.client._save_game())
print("party", [(m.species_name, m.level) for m in rt.reader.read_state().party])
rt.mgba.tick(60)
rt.mgba.close()
b = open(out, "rb").read()
print(out, len(b), "bytes, used", sum(x != 255 for x in b))
