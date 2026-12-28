"""The all-in-one window's little server. This computer only.
The game runs only while the player has pressed play AND at least one page is open: nobody watching = pause until play is pressed again.
usage: server.py [port]"""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
AGENT = Path(os.environ.get("AGENT_DIR") or ROOT / "player").resolve()
FEED = Path(os.environ.get("FEED_DIR") or f"/dev/shm/pokemon-agent-{os.getuid()}")
SPRITES = ROOT.parent / "pokesprite/pokemon-gen8/regular"
BADGES = ROOT.parent / "team-tracker/badges.png"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
CHUNK = 400_000
PAGE = {"/": ("index.html", "text/html; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        "/icon.svg": ("icon.svg", "image/svg+xml")}
STARTING = 45                                            # seconds a start may take
AWAY = {"near": 20, "far": 90}                           # seconds without a sign of life before a page counts as closed; a hidden window is slowed down by the browser


class Desk:
    """What every open page shares: who is watching, play or pause, the speed, a start or a stop under way."""
    def __init__(self):
        self.lock = threading.RLock()
        self.pages: dict[str, float] = {}                # page id -> when it counts as gone
        self.started = 0.0                               # when a start was asked for (0: none)
        self.failed = self.stopping = False

    def control(self) -> dict:
        try:
            c = json.loads((FEED / "control.json").read_text())
            return {"paused": bool(c.get("paused", True)), "fps": int(c.get("fps", 180)), "stop": bool(c.get("stop"))}
        except (OSError, ValueError, TypeError, AttributeError):
            return {"paused": True, "fps": 180, "stop": False}

    def write(self, **change) -> None:
        with self.lock:
            FEED.mkdir(mode=0o700, parents=True, exist_ok=True)
            (FEED / "control.tmp").write_text(json.dumps({**self.control(), **change}))
            os.replace(FEED / "control.tmp", FEED / "control.json")

    def seen(self, page: str, away: str = "near") -> None:
        if re.fullmatch(r"[a-z0-9]{6,20}", page):
            with self.lock:
                if page in self.pages or len(self.pages) < 50:
                    self.pages[page] = time.monotonic() + AWAY.get(away, 20)

    def left(self, page: str) -> None:
        with self.lock:
            if page in self.pages:
                self.pages[page] = time.monotonic() + 3      # a reload comes back within that time

    def tick(self) -> None:
        with self.lock:
            now = time.monotonic()
            self.pages = {p: t for p, t in self.pages.items() if t > now}
            running = state()["alive"]
            if running:
                self.started, self.failed = 0.0, False
            else:
                self.stopping = False
                if self.started and now - self.started > STARTING:
                    self.started, self.failed = 0.0, True
            c = self.control()
            if not self.pages and not c["paused"] and not c["stop"]:
                self.write(paused=True)
            FEED.mkdir(mode=0o700, parents=True, exist_ok=True)
            (FEED / "lease").touch()                      # the game pauses by itself when this stops being renewed (this server died)

    def play(self) -> None:
        with self.lock:
            if self.stopping:
                return
            self.write(paused=False, stop=False)
            if state()["alive"] or self.started:
                return
            self.started, self.failed = time.monotonic(), False
            subprocess.Popen([str(ROOT / "play.sh"), "resume"], env={**os.environ, "NO_WINDOW": "1", "PLAY_NOW": "1"}, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self) -> None:
        with self.lock:
            s = state()
            if not s["alive"]:
                return
            if self.stopping or s.get("thinking"):
                os.kill(s["pid"], signal.SIGTERM)         # it saves a checkpoint, then ends
            else:                                         # let it finish the menu or the walk it is in
                self.write(paused=False, stop=True)
            self.stopping = True

    def view(self) -> dict:
        with self.lock:
            c = self.control()
            return {**state(), "paused": c["paused"], "fps": c["fps"], "starting": bool(self.started), "failed": self.failed, "stopping": self.stopping,
                    "pages": len(self.pages), "ui": int(max((HERE / name).stat().st_mtime for name, _ in PAGE.values()))}


def watch(desk: Desk) -> None:
    time.sleep(3)                                         # after a restart the open pages report within a second
    while True:
        try:
            desk.tick()
        except Exception as e:                            # keep watching whatever happens
            print("watch:", type(e).__name__, e, file=sys.stderr, flush=True)
        time.sleep(1)


def state() -> dict:
    try:
        s = json.loads((FEED / "state.json").read_text())
    except (OSError, ValueError):
        return {"alive": False}
    s["alive"] = alive(s.get("pid"))
    return s


def alive(pid) -> bool:
    """Is that process really our agent (and not another program that got the same number)?"""
    try:
        return b"main.py" in Path(f"/proc/{int(pid)}/cmdline").read_bytes() and Path(f"/proc/{int(pid)}/cwd").resolve() == AGENT
    except (OSError, TypeError, ValueError):
        return False


def log(start: int, run: str) -> dict:
    """New entries of the current run's log from byte `start` (a different run starts again from its last part)."""
    path = Path(state().get("run") or "") / "run.jsonl"
    name = path.parent.name
    try:
        size = path.stat().st_size
        if run != name or start > size:
            start = max(0, size - CHUNK)
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(CHUNK)
    except OSError:
        return {"run": name, "next": 0, "items": []}
    end = data.rfind(b"\n") + 1
    items = []
    for line in data[:end].splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue                                      # the first line may be cut
        k, t = o.get("kind"), o.get("t", 0)
        if k == "llm":
            text = (o.get("reasoning") or o.get("content") or "").strip()
            if text:
                items.append({"t": t, "k": "think", "text": text[:900]})
        elif k == "tool":
            args = o.get("args") or ""
            try:
                a = json.loads(args)
                args = ", ".join(str(v) if isinstance(v, (int, str)) else json.dumps(v) for v in a.values())
            except (ValueError, AttributeError):
                pass
            items.append({"t": t, "k": "do", "name": o.get("name", ""), "args": args[:120], "text": str(o.get("result", ""))[:600]})
        elif k == "ev" and o.get("text"):
            items.append({"t": t, "k": "ev", "text": str(o["text"])[:300]})
        elif k == "end":
            items.append({"t": t, "k": "ev", "text": "Lượt chạy kết thúc: " + str(o.get("reason", ""))})
    return {"run": name, "next": start + end, "items": items}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def allowed(self) -> bool:
        """This computer only: a web page elsewhere must not read this through DNS tricks."""
        return self.headers.get("Host") in HOSTS

    def send(self, body, kind="application/json", code=200, cache="no-store", **headers):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        if code != 204:                                   # an answer without a body
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def file(self, path, kind, cache="max-age=86400", **headers):
        try:
            self.send(path.read_bytes(), kind, cache=cache, **headers)
        except OSError:
            self.send({"error": "not found"}, code=404)

    def frame(self, have: str):
        """The game's picture, or 204 when the page already shows it (the game stands still while the model thinks)."""
        try:
            now = str((FEED / "frame").stat().st_mtime_ns)
        except OSError:
            now = ""
        if now == have:
            return self.send(b"", code=204)
        self.file(FEED / "frame", "application/octet-stream", "no-store", X_Frame=now)

    def do_GET(self):
        if not self.allowed():
            return self.send({"error": "forbidden"}, code=403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in PAGE:
            name, kind = PAGE[u.path]
            return self.file(HERE / name, kind, "no-store")
        if u.path == "/frame":
            return self.frame(q.get("have", ""))
        if u.path == "/state":
            DESK.seen(q.get("page", ""), q.get("away", ""))
            return self.send(DESK.view())
        if u.path == "/log":
            at = q.get("from", "0")
            return self.send(log(int(at) if at.isdigit() else 0, q.get("run", "")))
        if u.path == "/badges.png":
            return self.file(BADGES, "image/png")
        if m := re.fullmatch(r"/sprite/([a-z0-9-]{1,40})\.png", u.path):
            return self.file(SPRITES / f"{m[1]}.png", "image/png")
        self.send({"error": "not found"}, code=404)

    def do_POST(self):
        size = self.headers.get("Content-Length") or "0"
        body = self.rfile.read(min(int(size), 4096)) if size.isdigit() else b""
        if not self.allowed() or self.headers.get("X-Pokemon-Agent") != "1":
            return self.send({"error": "forbidden"}, code=403)
        try:
            c = json.loads(body or b"{}")
            page = str(c.get("page", ""))
            if self.path == "/leave":
                DESK.left(page)
                return self.send({"ok": True})
            DESK.seen(page)
            if self.path == "/play":
                DESK.play()
            elif self.path == "/pause":
                DESK.write(paused=True)
            elif self.path == "/speed":
                DESK.write(fps=max(0, min(2000, int(c["fps"]))))
            elif self.path == "/stop":
                DESK.stop()
            else:
                return self.send({"error": "not found"}, code=404)
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.send({"error": "bad request"}, code=400)
        self.send(DESK.view())


DESK = Desk()

if __name__ == "__main__":
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
    threading.Thread(target=watch, args=(DESK,), daemon=True).start()
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
