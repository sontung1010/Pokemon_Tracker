"""Per-run structured trace (JSONL) for post-hoc analysis.

One directory per run: ``logs/runs/<YYYYmmdd-HHMMSS>/`` containing
  run.jsonl   one JSON object per line: {"t": secs-since-start, "kind": ..., ...}
  decisions.jsonl   the training data: every model call word for word (see `decision`)
  meta.json   config snapshot written at start, result summary written at end

Event kinds: ``start``, ``tick`` (observation + state), ``llm`` (one completion:
tokens, reasoning, requested tool calls), ``tool`` (name, args, result, seconds,
state snapshot), ``end``. Writes are flushed per line so a crash or Ctrl-C keeps
everything. All I/O is best-effort: logging must never break a run.
The logs are shared, so the user's home folder, and with it their account name, is written as ``~``.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from memory.atomic import atomic_write_json


HOME = str(Path.home()).rstrip("/")


def _dumps(value, **how) -> str:
    text = json.dumps(value, default=str, ensure_ascii=False, **how)
    return text.replace(HOME + "/", "~/") if HOME else text


def _no_image(message: dict) -> dict:
    """The message with its screenshot replaced by a mark: the picture is large and the observation says the same."""
    content = message.get("content")
    if not isinstance(content, list):
        return message
    return {**message, "content": [{"type": "text", "text": "[screenshot]"} if c.get("type") == "image_url" else c for c in content]}


class NullRunLog:
    """Do-nothing log (default, and used by the eval harness / tests)."""
    path: Path | None = None

    def event(self, kind: str, **fields) -> None:
        pass

    def decision(self, n: int, messages: list, tools: list, reply: dict) -> None:
        pass

    def write_meta(self, **fields) -> None:
        pass

    def close(self) -> None:
        pass


class RunLog(NullRunLog):
    def __init__(self, root: Path | str, stamp: str | None = None):
        stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
        self.dir = Path(root) / stamp
        self.t0 = time.time()
        self._f = self._d = None
        self._stored: set[str] = set()          # what decisions.jsonl already holds
        try:
            Path(root).mkdir(parents=True, exist_ok=True)
            # Two runs started in the same second (parallel chain runs) used to share one directory and interleave their records; each gets its own.
            n = 1
            while True:
                try:
                    self.dir.mkdir()
                    break
                except FileExistsError:
                    n += 1
                    self.dir = Path(root) / f"{stamp}-{n}"
            self._f = open(self.dir / "run.jsonl", "a", buffering=1)
            self._d = open(self.dir / "decisions.jsonl", "a", buffering=1)
        except OSError:
            self._f = None
        self.path = self.dir / "run.jsonl"
        self._meta: dict = {}

    def event(self, kind: str, **fields) -> None:
        if self._f is None:
            return
        try:
            rec = {"t": round(time.time() - self.t0, 2), "kind": kind, **fields}
            self._f.write(_dumps(rec) + "\n")
        except Exception:
            pass

    def _part(self, value) -> str:
        """The id of a message or a tool list. It is written the first time only: a conversation is sent again with every call."""
        text = _dumps(value, sort_keys=True)
        key = hashlib.sha1(text.encode()).hexdigest()[:16]
        if key not in self._stored:
            self._d.write(f'{{"id": "{key}", "part": {text}}}\n')
            self._stored.add(key)
        return key

    def decision(self, n: int, messages: list, tools: list, reply: dict) -> None:
        """One model call exactly as it was sent and answered. `t` is the clock of run.jsonl, so what came of it can be looked up there. tools/export_training.py puts the parts together."""
        if self._d is None:
            return
        try:
            rec = {"call": n, "t": round(time.time() - self.t0, 2), "tools": self._part(tools), "messages": [self._part(_no_image(m)) for m in messages], "reply": reply}
            self._d.write(_dumps(rec) + "\n")
        except Exception:
            pass

    def write_meta(self, **fields) -> None:
        self._meta.update(fields)
        try:
            atomic_write_json(self.dir / "meta.json", json.loads(_dumps(self._meta)), indent=2)
        except Exception:
            pass

    def close(self) -> None:
        for f in (self._f, self._d):
            try:
                if f:
                    f.close()
            except Exception:
                pass
        self._f = self._d = None
