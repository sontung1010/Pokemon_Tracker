"""The numbers of docs/study.md, computed again from the run logs.

    python -m tools.study [--until RUN] [runs folder]          Markdown tables (default: every run in logs/runs)

Reads only run.jsonl and decisions.jsonl. What each number means, and what it cannot say, is in docs/study.md.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

MOVE = re.compile(r"\[\d\]([^\[]+)\[([^/\]]+)/(\w+)([^\]]*)\]")          # [1]Razor Leaf[Grass/Spec ×1 STAB PP:21]
CUT = ("length", "circles")                                                # a thought ended by the token limit, or by the check for repeated phrases


def records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def shown_moves(text: str) -> tuple[dict[str, float], str]:
    """The last list of moves in a message -> ({damaging move: type multiplier}, the move the code names as best)."""
    at = text.rfind("Your moves:")
    if at < 0:
        return {}, ""
    line = text[at:].split("\n", 1)[0]
    moves = {}
    for name, _type, _kind, rest in MOVE.findall(line):
        if "NO damage" not in rest and (times := re.search(r"×([\d.]+)", rest)):
            moves[name.strip()] = float(times[1])
    best = re.search(r"Best move: ([A-Z][\w' -]*?)(?= \(|\s*[|.\n]|$)", line)
    return moves, best[1].strip() if best else ""


def choices(path: Path) -> Counter:
    """How the attacks the model asked for compare with the list it had been shown."""
    parts, n = {}, Counter()
    for rec in records(path):
        if "id" in rec:
            parts[rec["id"]] = rec["part"]
            continue
        asked = next((c for c in rec["reply"].get("tool_calls") or [] if c["name"] == "use_move"), None)
        if not asked:
            continue
        try:
            move = json.loads(asked["arguments"]).get("move", "")
        except (ValueError, AttributeError):
            continue
        for key in reversed(rec["messages"]):
            text = parts[key].get("content")
            if isinstance(text, str) and parts[key].get("role") != "system" and "Your moves:" in text:
                moves, best = shown_moves(text)
                break
        else:
            continue
        if move not in moves:
            n["status move or not in the list"] += 1
            continue
        n["attacks"] += 1
        n["best multiplier"] += moves[move] == max(moves.values())
        n[f"×{moves[move]:g}"] += 1
        if len(set(moves.values())) > 1:
            n["had a choice"] += 1
            n["had a choice, took the best"] += moves[move] == max(moves.values())
        if best:
            n["suggested"] += 1
            n["took the suggestion"] += move == best
    return n


def measure(run: Path) -> dict:
    recs = records(run / "run.jsonl")
    n, tokens, waits, badges, before = Counter(), [], [], [], 0.0
    for e in recs:
        t, kind = e.get("t", before), e["kind"]
        if kind == "llm":
            waits.append(t - before)
            tokens.append(e.get("completion_tokens") or 0)
        elif kind == "tool":
            n["frames"] += e.get("frames") or 0
            if e["name"] == "use_move":
                n["moves"] += 1
                n["unknown move"] += "is not a known move" in str(e["result"])
        elif kind == "ev":
            if e["ev"] == "battle_end":
                n[f"{'trainer' if e.get('trainer') else 'wild'} {e['outcome']}"] += 1
            elif e["ev"] == "badge":
                badges.append((t, len(waits), e["text"]))
            elif e["ev"] == "faint":
                n["faints"] += 1
            elif "the game is back at the moment before" in e.get("text", ""):
                n["taken back"] += 1
        before = t
    decisions = run / "decisions.jsonl"
    replies = [r["reply"].get("finish") for r in records(decisions) if "call" in r] if decisions.exists() else []
    if len(replies) == len(waits):                                          # the same calls in both files
        n["cut seconds"] = round(sum(w for w, f in zip(waits, replies) if f in CUT))
    n.update({"calls": len(waits), "tokens": sum(tokens), "decisions": len(replies), "cut": sum(f in CUT for f in replies)})
    return {"run": run.name, "n": n, "tokens": tokens, "waits": waits, "badges": badges, "seconds": before, "choices": choices(decisions) if decisions.exists() else Counter()}


def share(part: float, whole: float) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "–"


def interval(part: int, whole: int, z: float = 1.96) -> str:
    """The 95% Wilson interval. It takes the cases as independent, which decisions of one game are not: a lower bound for the doubt."""
    if not whole:
        return "–"
    p, d = part / whole, 1 + z * z / whole
    middle, half = p + z * z / 2 / whole, z * math.sqrt(p * (1 - p) / whole + z * z / 4 / whole ** 2)
    return f"{100 * (middle - half) / d:.1f}–{100 * (middle + half) / d:.1f}%"


def counted(label: str, part: int, whole: int) -> list[str]:
    return [label, f"{part} of {whole}", share(part, whole), interval(part, whole)]


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in [head, ["---"] * len(head), *rows])


def report(runs: list[dict]) -> str:
    n, c = sum((r["n"] for r in runs), Counter()), sum((r["choices"] for r in runs), Counter())
    waits, tokens = sorted(w for r in runs for w in r["waits"]), [t for r in runs for t in r["tokens"]]
    seconds, thinking = sum(r["seconds"] for r in runs), sum(waits)
    out = ["### Runs", table(
        ["Run", "Hours", "Model calls", "Tokens written", "Trainer battles won / lost", "Wild battles won / fled / caught", "Taken back by the code"],
        [[r["run"], f"{r['seconds'] / 3600:.2f}", r["n"]["calls"], f"{r['n']['tokens']:,}", f"{r['n']['trainer won']} / {r['n']['trainer lost']}",
          f"{r['n']['wild won']} / {r['n']['wild fled']} / {r['n']['wild caught']}", r["n"]["taken back"]] for r in runs]
        + [["**All**", f"{seconds / 3600:.2f}", n["calls"], f"{n['tokens']:,}", f"{n['trainer won']} / {n['trainer lost']}", f"{n['wild won']} / {n['wild fled']} / {n['wild caught']}", n["taken back"]]])]
    hours = calls = 0
    rows = []
    for r in runs:
        rows += [[text, f"{(hours + t) / 3600:.2f}", calls + k] for t, k, text in r["badges"]]
        hours, calls = hours + r["seconds"], calls + r["n"]["calls"]
    out += ["### Badges", table(["Badge", "Hours of play", "Model calls"], rows)]
    out += ["### Time and tokens", table(["Measure", "Value"], [
        ["Share of the time spent waiting for the model", share(thinking, seconds)],
        ["Share of that waiting spent on thoughts that were cut off", share(n["cut seconds"], thinking)],
        ["Wait for one call: median / 90th percentile", f"{statistics.median(waits):.1f} s / {waits[int(.9 * len(waits))]:.1f} s"],
        ["Tokens written per call: median / mean", f"{statistics.median(tokens):.0f} / {statistics.mean(tokens):.0f}"],
        ["Game time run by the tools", f"{n['frames'] / 60 / 3600:.1f} h"]])]
    out += ["### Decisions", table(["Measure", "Count", "Share", "95% interval"], [
        counted("Thoughts cut off (token limit or going in circles)", n["cut"], n["decisions"]),
        counted("Moves asked for that the Pokémon does not know", n["unknown move"], n["moves"]),
        counted("Attacks with the highest type multiplier available", c["best multiplier"], c["attacks"]),
        counted("The same, only where the attacks differ in multiplier", c["had a choice, took the best"], c["had a choice"]),
        counted("Attacks that follow the code's suggestion", c["took the suggestion"], c["suggested"])])]
    return "\n\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description="The numbers of docs/study.md, from the run logs")
    ap.add_argument("runs", nargs="?", type=Path, default=Path(__file__).resolve().parent.parent / "logs/runs")
    ap.add_argument("--until", default="~", metavar="RUN", help="the last run to count, e.g. 20261231-022749")
    a = ap.parse_args()
    print(report([measure(p.parent) for p in sorted(a.runs.glob("*/run.jsonl")) if p.parent.name <= a.until]))


if __name__ == "__main__":
    main()
