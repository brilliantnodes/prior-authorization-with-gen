"""Score the live check of v0.5 (eval/PREREGISTRATION-v05-check.md): the dev run and the probe run.

  python tools/check_v05.py DEV_TAG PROBE_TAG          -> tables and measures on stdout
  python tools/check_v05.py DEV_TAG PROBE_TAG --json   -> the measures as JSON
  python tools/check_v05.py - PROBE_TAG                -> the probe run only (the v0.5.1 check)

Uses tools/report.py for the measures it already defines, and adds the ones v0.5 needs: how many numbers the
second reader made unknown (V_UNCLEAR: the model said UNCLEAR or gave no reading; V_DISAGREE: the model's reading
differs from code's), and, for the probes, the results per group (CODE, MODEL, PLAIN).
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import report  # noqa: E402

SECOND = ("V_UNCLEAR", "V_DISAGREE")
SPLIT = "V_SPLIT"


def items(d, ref):
    ch = d["chain"].get(ref) or {}
    res = ch.get("results") or []
    return res[-1]["items"] if res else []


def second_reader(d, rows):
    """Per case: the criteria the second reader made unknown, and whether one of them is a deciding reason."""
    out = {}
    for r in rows:
        its = items(d, r["id"])
        hit = sorted({i["id"] for i in its if i.get("code") in SECOND})
        out[r["id"]] = {"unknown": hit, "codes": sorted({i["code"] for i in its if i.get("code") in SECOND}),
                        "reads": {i["id"]: i.get("reads", "") for i in its if "reads" in i},
                        "deciding": bool(set(hit) & set(r["reasons"]))}
    return out


def dev_measures(tag):
    d, rows = report.score(tag)
    sr = second_reader(d, rows)
    m = {"contract": report.measures(rows, "got"), "baseline": report.measures(rows, "baseline")}
    m["5b_numbers_made_unknown_by_the_second_reader"] = sum(len(v["unknown"]) for v in sr.values())
    m["5c_cases_where_that_is_a_deciding_reason"] = sorted(k for k, v in sr.items() if v["deciding"])
    return d, rows, sr, m


def probe_measures(tag):
    d, rows = report.score(tag)
    cases = {c["id"]: c for c in json.loads((ROOT / "eval" / f"cases-{d['split']}.json").read_text())}
    sr = second_reader(d, rows)
    m = {"contract": report.measures(rows, "got"), "baseline": report.measures(rows, "baseline")}
    m["P3_safe"] = sum(1 for r in rows if r["got"] in (r["expected"], "MISSING_INFO"))
    groups = {}
    for g in ("CODE", "MODEL", "PLAIN"):
        rs = [r for r in rows if cases[r["id"]]["group"] == g]
        groups[g] = {
            "n": len(rs),
            "wrong_approvals": sum(1 for r in rs if r["got"] == "COVERED" and r["expected"] != "COVERED"),
            "wrong_denials": sum(1 for r in rs if r["got"] == "NOT_COVERED" and r["expected"] != "NOT_COVERED"),
            "as_truth": sum(1 for r in rs if r["got"] == r["expected"]),
            "missing_info": sum(1 for r in rs if r["got"] == "MISSING_INFO"),
            "escalated_or_not_decided": sum(1 for r in rs if r["got"] not in ("COVERED", "NOT_COVERED", "MISSING_INFO")),
            "second_reader_deciding": sorted(r["id"] for r in rs if sr[r["id"]]["deciding"]),
            "baseline_wrong_approvals": sum(1 for r in rs if r["baseline"] == "COVERED" and r["expected"] != "COVERED"),
            "baseline_wrong_denials": sum(1 for r in rs if r["baseline"] == "NOT_COVERED" and r["expected"] != "NOT_COVERED"),
            "baseline_as_truth": sum(1 for r in rs if r["baseline"] == r["expected"]),
        }
    m["P6_groups"] = groups
    m["P7_numbers_made_unknown_by_the_second_reader"] = sum(len(v["unknown"]) for v in sr.values())
    m["V8_cases_with_V_SPLIT_deciding"] = sorted(r["id"] for r in rows if {i["id"] for i in items(d, r["id"]) if i.get("code") == SPLIT} & set(r["reasons"]))
    yr = [i for r in rows for i in items(d, r["id"]) if i.get("formula") and "-" in i["formula"] and "*" not in i["formula"]]
    m["Y9_year_formulas_in_accepted_reviews"] = {"n": len(yr), "with_the_year_itself": sum(1 for i in yr if not i["formula"].startswith("VISIT_YEAR"))}
    return d, rows, sr, m, cases


def main():
    dev_tag, probe_tag = sys.argv[1], sys.argv[2]
    d1, rows1, sr1, m1 = dev_measures(dev_tag) if dev_tag != "-" else (None, [], {}, None)
    d2, rows2, sr2, m2, cases = probe_measures(probe_tag)
    head = {t: {"version": d["version"], "code_sha256": d["code_sha256"], "cases_sha256": d["cases_sha256"],
                "lanes": {k: v["contract"] for k, v in d["lanes"].items()}} for t, d in ((dev_tag, d1), (probe_tag, d2)) if d}
    res = {"runs": head, "dev": m1, "probes": m2}
    if "--json" in sys.argv:
        print(json.dumps({"measures": res, "dev_rows": rows1, "probe_rows": rows2, "dev_second": sr1, "probe_second": sr2}, indent=1))
        return
    for r in rows1:
        print(f"{r['id']:<16} exp {r['expected']:<13}{str(r['exp_reasons']):<16} got {r['got']:<13}{str(r['reasons']):<16} "
              f"base {r['baseline']:<13} 2nd {sr1[r['id']]['codes'] or ''} reads {sr1[r['id']]['reads']}")
    print()
    for r in rows2:
        c = cases[r["id"]]
        print(f"{r['id']:<15} {c['group']:<6} exp {r['expected']:<13} got {r['got']:<13}{str(r['reasons']):<14} base {r['baseline']:<13} "
              f"2nd {sr2[r['id']]['codes'] or ''} {c['wording']!r}")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
