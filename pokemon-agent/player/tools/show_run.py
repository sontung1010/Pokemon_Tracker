"""Prints what the agent decided. usage: show_run.py [RUN_DIR] [last N lines]"""

import glob
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.realpath(__file__)), "../logs/runs/*/")
d = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].isdigit() else sorted(glob.glob(R))[-1]
n = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 60
o = []
for l in open(d + "/run.jsonl"):
    r = json.loads(l)
    t = f"{int(r['t']) // 60}:{int(r['t']) % 60:02d}"
    if r["kind"] == "llm":
        o.append(f"{t} THINK ({r['prompt_tokens']}+{r['completion_tokens']} tok) " + (r["reasoning"] or r["content"] or "")[:220].replace("\n", " "))
    elif r["kind"] == "tool":
        o.append(f"{t}   DO {r['name']} {str(r['args'])[:80]} => " + r["result"][:230].replace("\n", " "))
    elif r["kind"] == "end":
        o.append(f"{t} END {r['reason']}")
print(d)
print("\n".join(o[-n:]))
