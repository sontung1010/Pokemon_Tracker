"""../dashboard/server.py: the window gets every picture the game draws, and closing it ends everything."""
import json
import mmap
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2] / "dashboard" / "server.py"


@pytest.fixture
def window(tmp_path):
    """(ask for the picture unless it is `have`, the feed's folder) of a server of its own."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    (tmp_path / "frame").write_bytes(bytes(64))
    server = subprocess.Popen([sys.executable, str(SERVER), str(port)], env={**os.environ, "FEED_DIR": str(tmp_path)})

    def ask(have=""):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/frame?have={have}", timeout=5) as reply:
            return reply.status, reply.headers.get("X-Frame"), reply.read()
    try:
        for _ in range(100):
            try:
                ask()
                break
            except OSError:
                time.sleep(0.05)
        yield ask, tmp_path
    finally:
        server.kill()
        server.wait()


def test_a_picture_written_through_shared_memory_is_sent_once(window):
    ask, feed = window
    with open(feed / "frame", "r+b") as f, mmap.mmap(f.fileno(), 64) as game:
        have = ask()[1]
        for shade in (1, 2, 3):                      # the file's time does not move with these writes: the window once showed 1 picture in 24
            before = (feed / "frame").stat()
            game[:] = bytes([shade]) * 64
            os.utime(feed / "frame", ns=(before.st_atime_ns, before.st_mtime_ns))
            status, frame, pixels = ask(have)
            assert (status, pixels) == (200, bytes([shade]) * 64)
            assert ask(frame)[0] == 204                  # already shown: nothing to send
            have = frame


def test_closing_the_window_ends_the_agent_then_the_model_then_the_server(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    agent_dir, model_dir = tmp_path / "player", tmp_path / "ollama"
    for folder in (agent_dir, model_dir):
        folder.mkdir()
    (agent_dir / "knowledge").symlink_to(SERVER.parents[1] / "player" / "knowledge")
    (agent_dir / "main.py").write_text("import time\ntime.sleep(60)")
    shutil.copy("/bin/sleep", model_dir / "ollama")
    agent = subprocess.Popen([sys.executable, "main.py"], cwd=agent_dir)
    model = subprocess.Popen([str(model_dir / "ollama"), "60"])
    other = subprocess.Popen(["/bin/sleep", "60"])                   # not ours: it must survive
    (tmp_path / "state.json").write_text(json.dumps({"pid": agent.pid, "thinking": 1}))
    server = subprocess.Popen([sys.executable, str(SERVER), str(port)],
                              env={**os.environ, "FEED_DIR": str(tmp_path), "AGENT_DIR": str(agent_dir), "MODEL_DIR": str(model_dir), "CLOSE_AFTER": "1"})

    def visit():
        return urllib.request.urlopen(f"http://127.0.0.1:{port}/state?page=window1", timeout=5).read()

    def leave():
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/leave", b'{"page": "window1"}', {"X-Pokemon-Agent": "1"}), timeout=5).read()
    try:
        for _ in range(100):
            try:
                visit()
                break
            except OSError:
                time.sleep(0.05)
        leave()
        time.sleep(1.5)
        visit()                                      # it was only a reload
        time.sleep(5)
        assert [p.poll() for p in (agent, model, server)] == [None] * 3
        leave()
        assert server.wait(20) == 0
        assert agent.wait(1) and model.wait(1)
        assert other.poll() is None
    finally:
        for p in (agent, model, other, server):
            p.kill()
            p.wait()
