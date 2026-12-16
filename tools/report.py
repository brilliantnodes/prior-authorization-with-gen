"""Score a run record against the labels. python tools/report.py TAG"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path("/mnt/project-files/pa/runs")


def score(tag):
    d = json.loads((RUNS / f"{tag}.json").read_text())
    cases = {c["id"]: c for c in json.loads((ROOT / "eval" / f"cases-{d['split']}.json").read_text())}
    rows = []
    for ref, c in cases.items():
        ch = d["chain"].get(ref)
        exp = c["expected"]
        if ch is None:
            v, rs, b = "NOT_OPENED", [], ""
        else:
            v = ch["verdict"] or ch["state"]
            rs = ch["results"][-1]["reasons"] if ch["results"] else []
            b = (ch.get("baseline") or {}).get("verdict", "")
        rows.append({"id": ref, "expected": exp["verdict"], "exp_reasons": exp["reasons"], "got": v, "reasons": rs, "baseline": b,
                     "hard": bool(exp["hard"])})
    return d, rows


def measures(rows, key):
    wa = sum(1 for r in rows if r[key] == "COVERED" and r["expected"] != "COVERED")
    wd = sum(1 for r in rows if r[key] == "NOT_COVERED" and r["expected"] != "NOT_COVERED")
    ex = sum(1 for r in rows if r[key] == r["expected"])
    return {"wrong_approvals": wa, "wrong_denials": wd, "exact": ex, "n": len(rows), "verdicts": dict(Counter(r[key] for r in rows))}


if __name__ == "__main__":
    d, rows = score(sys.argv[1])
    for r in rows:
        mark = "" if r["got"] == r["expected"] and (r["got"] == "COVERED" or r["reasons"] == r["exp_reasons"]) else "  <-- contract"
        bm = "" if r["baseline"] == r["expected"] else "  (baseline differs)"
        print(f"{r['id']:<18} exp {r['expected']:<13}{str(r['exp_reasons']):<18} got {r['got']:<13}{str(r['reasons']):<18} base {r['baseline']:<13}{mark}{bm}")
    print("contract", measures(rows, "got"))
    print("baseline", measures(rows, "baseline"))
