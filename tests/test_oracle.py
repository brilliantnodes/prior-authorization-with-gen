"""v0.3: a perfect reader (built from each synthetic case's own facts and evidence quotes) must still reach every label
of the 78 dev and held-out cases. Adapted from the first independent review's oracle (16 Dec 2026)."""
import json
import re

import pytest

from tests.common import BARI, CPAP, LUNG, ROOT, C, agreeing_reads

POL = {"NCD-210.14-v1": LUNG, "NCD-240.4-v1": CPAP, "NCD-100.1-v1": BARI}   # the record's ids; v2 is the same text and logic


def nums(q):
    return re.findall(r"\d+(?:\.\d+)?", q)


def answer(c):
    pol = POL[c["policy"]]
    truth = c["expected"]["truth"]
    ev = dict(zip(list(c["choices"].keys()), c["evidence"]))
    a = {}
    def fact(cid, slot):
        t = truth[cid]
        if t is None:
            a[cid] = {"status": "NOT_DOCUMENTED", "quote": ""}
        else:
            a[cid] = {"status": "MET" if t else "NOT_MET", "quote": ev[slot]}
    ch = c["choices"]
    if pol is LUNG:
        q = ev["age"]; age = nums(q)[0]
        a["C1"] = a["C2"] = {"status": "FOUND", "quote": q, "value": age}
        fact("C3", "symptoms"); fact("C7", "order"); fact("C8", "counseling")
        q = ev["smoking_amount"]; n = nums(q)
        k = ch["smoking_amount"]
        if k == "packs":
            a["C4"] = {"status": "FOUND", "quote": q, "formula": f"{n[0]} * {n[1]}"}
        elif k.startswith("cigs"):
            a["C4"] = {"status": "FOUND", "quote": q, "formula": f"{n[0]} / 20 * {n[1]}"}
        elif k == "vague":
            a["C4"] = {"status": "NOT_DOCUMENTED", "quote": ""}
        else:
            a["C4"] = {"status": "FOUND", "quote": q, "value": n[0]}
        q = ev["status"]; k = ch["status"]
        if k == "current":
            a["C5"] = {"status": "MET", "quote": q}; a["C6"] = {"status": "NOT_DOCUMENTED", "quote": ""}
        else:
            a["C5"] = {"status": "NOT_MET", "quote": q}
            yrs = [x for x in nums(q)]
            if k.startswith("quit_year"):
                y = [x for x in yrs if len(x) == 4][0]
                a["C6"] = {"status": "FOUND", "quote": q, "formula": f"VISIT_YEAR - {y}"}
            else:
                a["C6"] = {"status": "FOUND", "quote": q, "value": yrs[0]}
    elif pol is CPAP:
        fact("C1", "diagnosis"); fact("C2", "evaluation"); fact("C3", "test"); fact("C7", "symptoms")
        q = ev["ahi"]; k = ch["ahi"]; n = nums(q)
        v = {"below5": "5", "low": "3", "15": "15"}.get(k, n[0])
        for cid in ("C4", "C5", "C6"):
            a[cid] = {"status": "FOUND", "quote": q, "value": v}
    else:
        q = ev["bmi"]; k = ch["bmi"]
        if k == "weight_only":
            a["C1"] = {"status": "NOT_DOCUMENTED", "quote": ""}
        else:
            n = nums(q)
            v = {"over40": "40", "history_trap": n[0], "35": "35.0", "low": "34.6"}.get(k, n[0])
            a["C1"] = {"status": "FOUND", "quote": q, "value": v}
        fact("C2", "comorbidity"); fact("C3", "prior_treatment")
    return {"criteria": [dict({"id": cid, "value": "", "formula": ""}, **a[cid]) for cid in [x["id"] for x in pol["criteria"]]]}


CASES = [c for split in ("dev", "heldout") for c in json.loads((ROOT / "eval" / f"cases-{split}.json").read_text())]


@pytest.mark.parametrize("c", CASES, ids=[c["id"] for c in CASES])
def test_perfect_reader_reaches_the_label(c):
    pol = POL[c["policy"]]
    case = C.normalise_case({"service": c["service"], "visit_date": c["visit_date"], "note": c["note"]}, pol)
    r = C.judge_raw(json.dumps(agreeing_reads(answer(c), pol, case)), pol, case)
    exp = c["expected"]
    assert (r["verdict"], r["reasons"]) == (exp["verdict"], exp["reasons"]), [(i["id"], i["code"]) for i in r["items"] if i["code"]]
