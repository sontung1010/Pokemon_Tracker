"""Turn the runs' decisions.jsonl into chat examples for fine-tuning: one JSON object per decision.

    python -m tools.export_training OUT.jsonl                # every run under logs/runs
    python -m tools.export_training OUT.jsonl RUN [RUN ...]  # only these runs (names or folders)

Each example: {"run", "call", "t", "tools", "messages"}; the last message is the model's own reply, with its reasoning. Nothing is judged here: `run` and `t` lead to run.jsonl,
where the results of the calls and the battles are, so good and bad decisions can be told apart. Replies cut off by the token limit are left out."""
import argparse
import json
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent.parent / "logs" / "runs"


def examples(run_dir: Path):
    """The decisions of one run, put together from their parts."""
    path, parts = run_dir / "decisions.jsonl", {}
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue                                   # the last line of a killed run may be cut short
        if "id" in rec:
            parts[rec["id"]] = rec["part"]
            continue
        reply = rec["reply"]
        if reply["finish"] in ("length", "circles") or rec["tools"] not in parts or any(m not in parts for m in rec["messages"]):
            continue
        answer = {"role": "assistant", "content": reply["content"], "reasoning_content": reply["reasoning"]}
        if reply["tool_calls"]:
            answer["tool_calls"] = [{"type": "function", "function": c} for c in reply["tool_calls"]]
        yield {"run": run_dir.name, "call": rec["call"], "t": rec["t"], "tools": parts[rec["tools"]], "messages": [parts[m] for m in rec["messages"]] + [answer]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("runs", nargs="*")
    args = ap.parse_args(argv)
    dirs = [Path(r) if Path(r).is_dir() else RUNS / r for r in args.runs] or sorted(d for d in RUNS.glob("*") if d.is_dir())
    n = 0
    with open(args.out, "w") as f:
        for d in dirs:
            for ex in examples(d):
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} decisions from {len(dirs)} run(s) -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
