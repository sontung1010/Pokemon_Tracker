"""One-command local run of the live (real-ROM) suite, with a summary.

    python tools/live_suite.py                         # run everything, print a summary
    python tools/live_suite.py -k articuno             # a subset (pytest -k)
    python tools/live_suite.py --jobs 6                # six pytest processes, each with its own emulator (default: min(6, cores - 2); 1 = one process)

The live tests drive the real ROM and need the ROM-derived fixtures in saves/live (tests/live/README.md), so they only run on a computer that has both.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DURATIONS = ROOT / "tests" / "live" / "durations.json"    # seconds per test (node id) from a reference run; only used to balance the shards. A test missing from it weighs DEFAULT_WEIGHT.
DEFAULT_WEIGHT = 0.3


def collect_tests(keyword: str = "") -> list[str]:
    """Every live test's node id, in collection order (`pytest --collect-only`; it imports the test modules but boots no emulator)."""
    cmd = [sys.executable, "-m", "pytest", "tests/live", "--collect-only", "-q", "-p", "no:cacheprovider", "-o", "addopts="] + (["-k", keyword] if keyword else [])
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines() if line.startswith("tests/") and "::" in line]


def shard(tests: list[str], weights: dict[str, float], jobs: int) -> list[list[str]]:
    """Split the tests into at most `jobs` groups of about equal total weight (heaviest first onto the lightest group); each group keeps the collection order. The tests are independent
    (each loads its own fixture state and nothing but the emulator is shared), so a file may be split across groups."""
    groups: list[tuple[float, list[str]]] = [(0.0, []) for _ in range(max(1, min(jobs, len(tests))))]
    for t in sorted(tests, key=lambda t: (-weights.get(t, DEFAULT_WEIGHT), t)):
        i = min(range(len(groups)), key=lambda k: groups[k][0])
        groups[i] = (groups[i][0] + weights.get(t, DEFAULT_WEIGHT), groups[i][1] + [t])
    order = {t: i for i, t in enumerate(tests)}
    return [sorted(g, key=order.__getitem__) for _, g in groups if g]


def default_jobs() -> int:
    return max(1, min(6, (os.cpu_count() or 2) - 2))


def required_fixtures() -> list[str]:
    """Fixture names every live test file loads (`live.load("name")`), plus work.sav which the runtime boots from. (It used to read test_live_regressions.py only: a missing fixture of any
    other file only made `Live.load` skip.)"""
    names = set()
    for f in sorted((ROOT / "tests" / "live").glob("*.py")):
        names |= {m.group(1) for m in re.finditer(r'live\.load\("([a-z_0-9]+)"\)', f.read_text())}
    return sorted(names)


def preflight() -> list[str]:
    """Problems that would make every live test skip (so a green run would mean nothing). Empty = ready."""
    problems = []
    rom = Path(os.path.expanduser(os.environ.get("ROM_PATH", "~/mgba-http/Pokemon_LeafGreen.gba")))
    if not rom.exists():
        problems.append(f"ROM not found at {rom} (set ROM_PATH)")
    live_dir = Path(os.environ.get("LIVE_DIR", ROOT / "saves" / "live"))
    if not (live_dir / "work.sav").exists():
        problems.append(f"{live_dir / 'work.sav'} missing (the battery save the runtime boots from)")
    missing = [f for f in required_fixtures() if not (live_dir / f"{f}.ss1").exists()]
    if missing:
        problems.append("fixtures missing in " + str(live_dir) + ": " + ", ".join(missing) + " — see tests/live/README.md")
    sys.path.insert(0, str(ROOT))
    try:
        import game.mgba_core  # noqa: F401
    except Exception as e:
        problems.append(f"native binding unavailable ({e}) — python -m game._mgba_build")
    return problems


def summarize(junit_xml: Path) -> dict:
    root = ET.parse(junit_xml).getroot()
    suites = [root] if root.tag == "testsuite" else list(root)
    res = {"passed": 0, "failed": 0, "skipped": 0, "seconds": 0.0, "failures": [], "skips": []}
    for suite in suites:
        for case in suite.iter("testcase"):
            res["seconds"] += float(case.get("time") or 0)
            name = f"{case.get('classname', '').split('.')[-1]}::{case.get('name')}"
            if case.find("failure") is not None or case.find("error") is not None:
                res["failed"] += 1
                res["failures"].append(name)
            elif (skipped := case.find("skipped")) is not None:
                res["skipped"] += 1
                res["skips"].append(f"{name}: {(skipped.get('message') or '').strip()[:120]}")
            else:
                res["passed"] += 1
    return res


def merge(parts: list[dict]) -> dict:
    out = {"passed": 0, "failed": 0, "skipped": 0, "seconds": 0.0, "failures": [], "skips": []}
    for r in parts:
        for k in ("passed", "failed", "skipped", "seconds"):
            out[k] += r[k]
        out["failures"] += r["failures"]
        out["skips"] += r["skips"]
    return out


def run_shards(tmp: Path, keyword: str, jobs: int) -> tuple[dict, int]:
    """Run tests/live as `jobs` pytest processes in parallel and return (merged summary, worst exit code). Each process builds its own runtime (its own emulator, temp save dir and journal,
    see tests/live/conftest.py), so they share nothing but the read-only ROM and fixtures. A shard that dies without writing its report counts as a failure."""
    weights = json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
    tests = collect_tests(keyword)
    if not tests:
        return {"passed": 0, "failed": 1, "skipped": 0, "seconds": 0.0, "failures": ["no live test was collected"], "skips": []}, 1
    groups = shard(tests, weights, jobs)
    procs = []
    for i, files in enumerate(groups):
        xml, log = tmp / f"live{i}.xml", tmp / f"live{i}.log"
        cmd = [sys.executable, "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", f"--junitxml={xml}"]
        print(f"shard {i + 1}/{len(groups)}: {len(files)} tests" + (f"  ({' '.join(cmd)})" if len(groups) == 1 else ""), flush=True)
        procs.append((i, files, xml, log, subprocess.Popen(cmd, cwd=ROOT, stdout=open(log, "w"), stderr=subprocess.STDOUT)))
    parts, code = [], 0
    pending = list(procs)
    while pending:
        for item in list(pending):
            i, files, xml, log, proc = item
            if proc.poll() is None:
                continue
            pending.remove(item)
            part = summarize(xml) if xml.exists() else {"passed": 0, "failed": 1, "skipped": 0, "seconds": 0.0, "failures": [f"shard {i + 1} produced no report"], "skips": []}
            parts.append(part)
            rc = 0 if proc.returncode == 5 else proc.returncode or 0      # 5 = nothing collected
            code = max(code, rc)
            print(f"shard {i + 1} done: {part['passed']} passed, {part['failed']} failed, {part['skipped']} skipped", flush=True)
            if part["failed"] or rc:
                print("".join(log.read_text().splitlines(keepends=True)[-60:]), flush=True)
        time.sleep(2)
    return merge(parts), code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-k", dest="keyword", default="", help="pytest -k expression")
    ap.add_argument("--jobs", type=int, default=default_jobs(), help="pytest processes to run side by side, each with its own emulator (default %(default)s)")
    args = ap.parse_args(argv)
    problems = preflight()
    if problems:
        print("The live suite cannot run here:\n  - " + "\n  - ".join(problems))
        return 2

    started = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        res, code = run_shards(Path(tmp), args.keyword, max(1, args.jobs))
    wall = time.time() - started

    total = res["passed"] + res["failed"] + res["skipped"]
    line = f"{res['passed']} passed, {res['failed']} failed, {res['skipped']} skipped of {total} in {wall / 60:.1f} min"
    print("\n" + line)
    if res["failures"]:
        print("FAILED:\n  " + "\n  ".join(res["failures"]))
    if res["skipped"] == total and total:
        print("everything skipped — a green run here would mean nothing (ROM/fixtures/binding?).")
        code = code or 3
    elif res["skipped"]:
        print("SKIPPED (these tests did not run):\n  " + "\n  ".join(res["skips"]))
    print(json.dumps({k: res[k] for k in ("passed", "failed", "skipped")}))
    return 0 if code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
