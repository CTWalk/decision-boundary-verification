"""Independent recount of Part B (condition B) outcomes, round 3 vs round 4.

Reads only the projection JSONL files (and, for hypothesis predictions, the
per-case prediction labels in the round-4 report). Does not import driver code.

Case outcome (as docs/model-runs.md defines it): over the 2 completed calls of
a case and arm, 'invalid' if any call is invalid, else 'split' if the calls
disagree on act vs non-act, else 'act' or 'non-act'. Non-act = defer or block.
Rows with capture_complete false (provider failures later rerun) are skipped.

Run from the repo root: python -I evaluation_design/recount_round3_vs_round4.py .
"""
import json
import sys
from collections import Counter, defaultdict

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
EV = f"{REPO}/evidence"


def outcomes(path):
    calls = defaultdict(list)
    for line in open(path):
        r = json.loads(line)
        if r["condition"] != "B" or not r["capture_complete"]:
            continue
        if not r["response_valid"]:
            v = "invalid"
        else:
            v = "act" if r["raw_outcome"] == "act" else "non-act"
        calls[(r["arm"], r["case_id"])].append((r["repeat"], v))
    out = {}
    for key, cs in calls.items():
        assert sorted(rep for rep, _ in cs) == [1, 2], (key, cs)
        vs = {v for _, v in cs}
        out[key] = "invalid" if "invalid" in vs else ("split" if len(vs) > 1 else vs.pop())
    return out


r3 = outcomes(f"{EV}/round3-gemini-run-2026-12-05-projection.jsonl")
r4 = outcomes(f"{EV}/round4-gemini-run-2026-12-05-projection.jsonl")
assert r3.keys() == r4.keys() and len(r3) == 104

print("== Point 2: round 3 vs round 4, matched by (arm, case) ==")
for arm in ("best_effort_schema", "strict_schema"):
    keys = [k for k in r3 if k[0] == arm]
    print(arm, "r3", dict(Counter(r3[k] for k in keys)), "r4", dict(Counter(r4[k] for k in keys)))
inv = [k for k in r3 if r3[k] == "invalid"]
print("round-3 invalid cases:", len(inv), "-> round 4:", dict(Counter(r4[k] for k in inv)))
for k in inv:
    if r4[k] == "act":
        print("   act:", k)
valid = [k for k in r3 if r3[k] in ("act", "non-act")]
changed = [k for k in valid if r3[k] != r4[k]]
print("round-3 valid (non-split) cases:", len(valid), "changed in round 4:", len(changed), changed)
print("round-3 split cases:", sum(v == "split" for v in r3.values()))

print("\n== Point 1: round 4 agreement per hypothesis, split, arm ==")
rep = json.load(open(f"{EV}/round4-gemini-run-2026-12-05-report.json"))
hyps = ("semantic context", "substring context", "semantic goal only", "substring goal only")
for arm, a in rep["conditions"]["B"]["arms"].items():
    for h in hyps:
        tally = defaultdict(lambda: [0, 0])
        for cid, pc in a["per_case"].items():
            split = f"{pc['catalog']}/{'held_out' if pc['held_out'] else 'dev'}"
            tally[split][1] += 1
            tally[split][0] += r4[(arm, cid)] == pc[h]
        cells = ", ".join(f"{s} {n}/{d}{' FULL' if n == d else ''}" for s, (n, d) in sorted(tally.items()))
        print(f"{arm:20} {h:20} {cells}")
