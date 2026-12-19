"""Shared helpers for v0.8.2 (typed values, fixed answers). Every note in the tests is made up; none is a patient."""
import copy
import json
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = str(ROOT / "contracts" / "prior_authorization_v082.py")
BEGIN, END = "# ==== pa_core: begin", "# ==== pa_core: end ===="


def core():
    src = Path(CONTRACT).read_text()
    ns = {"__name__": "pa_core_v082"}
    exec(compile(src[src.index(BEGIN):src.index(END) + len(END)], CONTRACT + ":core", "exec"), ns)
    return types.SimpleNamespace(**ns)


C = core()
BARI_ID, CPAP_ID, LUNG_ID = "NCD-100.1-v3", "NCD-240.4-v4", "NCD-210.14-v4"
BARI, CPAP, LUNG = C.get_policy(BARI_ID), C.get_policy(CPAP_ID), C.get_policy(LUNG_ID)
SAMPLES = {s["id"]: s for s in json.loads((ROOT / "web/src/data-v082.json").read_text())["samples"]}


def sample(sid, swaps=(), fields=None, drop=()):
    """A try-page sample as the provider sends it, with passages of the note swapped and typed values replaced."""
    s = copy.deepcopy(SAMPLES[sid])
    for a, b in swaps:
        assert a in s["note"], (sid, a)
        s["note"] = s["note"].replace(a, b)
    fl = dict(s["fields"])
    for k in drop:
        fl.pop(k, None)
    fl.update(fields or {})
    return {"service": s["service"], "visit_date": s["visit_date"], "note": s["note"], "fields": fl}


def f(value, unit, quote):
    return {"value": value, "unit": unit, "quote": quote}


def policy_of(sid):
    return C.get_policy(SAMPLES[sid]["policy"])


def facts_yes(policy, case, **over):
    """Every fact YES with a passage of the note (the first sentence that names it in the tests' notes is not needed:
    a short passage of the note is enough for the evidence check), overridden per id."""
    out = {}
    for c in policy["criteria"]:
        if c["kind"] == "FACT":
            out[c["id"]] = {"answer": "YES", "quote": " ".join(case["note"].strip().split("\n")[0].split()[:4])}
    for k, v in over.items():
        out[k] = v if isinstance(v, dict) else {"answer": v}
    return out


def answer(policy, case, values=None, facts=None, service="YES"):
    vals = {k: "YES" for k in C.all_fields(case)}
    vals.update(values or {})
    return {"values": vals, "facts": facts_yes(policy, case, **(facts or {})), "service": service}


def judge(policy, raw_case, values=None, facts=None, service="YES"):
    c = C.normalise_case(raw_case, policy)
    return C.judge_raw(json.dumps(answer(policy, c, values, facts, service)), policy, c), c
