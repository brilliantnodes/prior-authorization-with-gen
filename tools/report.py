"""Score a run record against the labels: all seven pre-registered measures (eval/PREREGISTRATION.md).

  python tools/report.py TAG          -> table and measures on stdout
  python tools/report.py TAG --json   -> the measures as JSON (used by the project page)

Escalations are split by cause: the review transaction was not accepted (UNDETERMINED or similar), no result came
back, nothing was sent, or the model gave no usable answer (CANNOT_JUDGE). Cases never opened are counted apart
(OPEN_SENT_NO_ID: the open_case was handed to the node with no id, so the case may exist on chain), and so are cases
left OPEN or AWAITING_INFO (no measure counts them as decided). Rotations are read from
<TAG>-rotations.json when it exists (leader rotations the network used for each review, read back from Studio).
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path("/mnt/project-files/pa/runs")
# NCD 240.4's "furnished under appropriate physician supervision" is not encoded as a criterion (see README): the
# baseline is also scored without the cases where it asked for that clause and nothing else.
SUPERVISION = {"heldout-cpap-09", "heldout-cpap-14", "heldout-cpap-16"}


def score(tag):
    d = json.loads((RUNS / f"{tag}.json").read_text())
    cases = {c["id"]: c for c in json.loads((ROOT / "eval" / f"cases-{d['split']}.json").read_text())}
    reviews, opens = {}, {}
    for s in d["steps"]:
        if s["what"] == "review":
            reviews[s["case"]] = s
        if s["what"] == "open_case":
            opens[s["case"]] = s
    rows = []
    for ref, c in cases.items():
        ch = d["chain"].get(ref)
        exp = c["expected"]
        st = reviews.get(ref)
        if ch is None:   # an open_case handed to the node with no id may still exist on chain: say so
            taken = (opens.get(ref) or {}).get("status") == "TAKEN_NO_ID"
            v, rs, b, cause = "NOT_OPENED", [], "", ("OPEN_SENT_NO_ID" if taken else "NOT_OPENED")
        else:
            v = ch["verdict"] or ch["state"]
            rs = ch["results"][-1]["reasons"] if ch["results"] else []
            b = (ch.get("baseline") or {}).get("verdict", "")
            cause = ""
            if v == "NO_CONSENSUS":
                cause = st["status"] if st else "NOT_SENT"
            elif v == "CANNOT_JUDGE":
                cause = "CANNOT_JUDGE"
        votes = list((st or {}).get("votes", {}).values()) if st and st.get("status") in ("ACCEPTED", "FINALIZED") else []
        rows.append({"id": ref, "expected": exp["verdict"], "exp_reasons": exp["reasons"], "got": v, "reasons": rs, "baseline": b,
                     "cause": cause, "votes": votes, "tx": (st or {}).get("tx", "")})
    return d, rows


def measures(rows, key):
    wa = sum(1 for r in rows if r[key] == "COVERED" and r["expected"] != "COVERED")
    wd = sum(1 for r in rows if r[key] == "NOT_COVERED" and r["expected"] != "NOT_COVERED")
    ex = sum(1 for r in rows if r[key] == r["expected"])
    out = {"n": len(rows), "1_wrong_approvals": wa, "2_wrong_denials": wd, "3_exact_verdict": ex,
           "6_unneeded_missing_info": sum(1 for r in rows if r[key] == "MISSING_INFO" and r["expected"] != "MISSING_INFO"),
           "verdicts": dict(Counter(r[key] for r in rows))}
    if key == "got":
        neg = [r for r in rows if r["got"] == r["expected"] and r["got"] in ("NOT_COVERED", "MISSING_INFO")]
        out["4_reasons_match"] = f"{sum(1 for r in neg if r['reasons'] == r['exp_reasons'])} of {len(neg)}"
        out["5_escalations"] = dict(Counter(r["cause"] for r in rows if r["cause"] and r["got"] != "NOT_OPENED"))
        out["not_opened"] = dict(Counter(r["cause"] for r in rows if r["got"] == "NOT_OPENED"))
        out["left_open"] = sorted(r["id"] for r in rows if r["got"] in ("OPEN", "AWAITING_INFO"))
        acc = [r for r in rows if r["votes"]]
        out["7_accepted_with_a_dissent"] = f"{sum(1 for r in acc if any(v != 'agree' for v in r['votes'] if v != 'idle'))} of {len(acc)}"
        out["voters_per_review"] = dict(Counter(sum(1 for v in r["votes"] if v != "idle") for r in acc))
    return out


def rotations(tag):
    f = RUNS / f"{tag}-rotations.json"
    if not f.exists():
        return None
    rot = json.loads(f.read_text())
    rv = [v for v in rot.values() if v["what"] == "review"]
    return {"reviews_read_back": len(rv), "with_a_rotation": sorted(v["case"] for v in rv if v.get("rotation_count")),
            "max_rotations_allowed": sorted({v.get("config_rotation_rounds") for v in rv}, key=str)}


if __name__ == "__main__":
    tag = sys.argv[1]
    d, rows = score(tag)
    res = {"tag": tag, "version": d["version"], "code_sha256": d["code_sha256"], "cases_sha256": d["cases_sha256"],
           "contract": measures(rows, "got"), "baseline": measures(rows, "baseline"),
           "baseline_without_supervision_cases": measures([r for r in rows if r["id"] not in SUPERVISION], "baseline"),
           "rotations": rotations(tag)}
    if "--json" in sys.argv:
        print(json.dumps({"measures": res, "rows": rows}, indent=1))
        sys.exit(0)
    for r in rows:
        mark = "" if r["got"] == r["expected"] and (r["got"] == "COVERED" or r["reasons"] == r["exp_reasons"]) else "  <-- contract"
        bm = "" if r["baseline"] == r["expected"] else "  (baseline differs)"
        print(f"{r['id']:<18} exp {r['expected']:<13}{str(r['exp_reasons']):<18} got {r['got']:<13}{str(r['reasons']):<18} base {r['baseline']:<13}{mark}{bm}")
    print(json.dumps(res, indent=1))
