"""Shared helpers. Every note in the tests is made up; none is a patient."""
import json
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = str(ROOT / "contracts" / "prior_authorization.py")
BEGIN, END = "# ==== pa_core: begin", "# ==== pa_core: end ===="


def core():
    src = Path(CONTRACT).read_text()
    ns = {"__name__": "pa_core_block"}
    exec(compile(src[src.index(BEGIN):src.index(END) + len(END)], CONTRACT + ":core", "exec"), ns)
    return types.SimpleNamespace(**ns)


C = core()


def policy_raw(name):
    return json.loads((ROOT / "policies" / f"{name}.json").read_text())


LUNG_ID, CPAP_ID, BARI_ID = "NCD-210.14-v2", "NCD-240.4-v2", "NCD-100.1-v2"
LUNG = C.normalise_policy(policy_raw(LUNG_ID))
CPAP = C.normalise_policy(policy_raw(CPAP_ID))
BARI = C.normalise_policy(policy_raw(BARI_ID))

LUNG_NOTE = ("67-year-old woman seen for lung cancer screening. Former smoker, smoked 1.5 packs per day for 30 years, "
             "quit in 2014. Denies cough, hemoptysis, weight loss or chest pain. Shared decision-making visit today: "
             "eligibility confirmed, decision aid used, counseled on annual adherence, comorbidities and willingness to "
             "be treated, and on staying smoke-free. First screening. LDCT lung cancer screening ordered.")


def lung_answer(**over):
    a = {
        "C1": {"status": "FOUND", "quote": "67-year-old woman", "value": "67", "reads": "EXACT"},
        "C2": {"status": "FOUND", "quote": "67-year-old woman", "value": "67", "reads": "EXACT"},
        "C3": {"status": "MET", "quote": "Denies cough, hemoptysis, weight loss or chest pain"},
        "C4": {"status": "FOUND", "quote": "smoked 1.5 packs per day for 30 years", "value": "", "formula": "1.5 * 30", "reads": "EXACT"},
        "C5": {"status": "NOT_MET", "quote": "Former smoker"},
        "C6": {"status": "FOUND", "quote": "quit in 2014", "value": "", "formula": "VISIT_YEAR - 2014", "reads": "EXACT"},
        "C7": {"status": "MET", "quote": "LDCT lung cancer screening ordered"},
        "C8": {"status": "MET", "quote": "Shared decision-making visit today: eligibility confirmed, decision aid used"},
    }
    for k, v in over.items():
        a[k] = v
    return {"criteria": [dict({"id": k, "value": "", "formula": ""}, **v) for k, v in a.items()]}


def lung_case(note=LUNG_NOTE, **kw):
    raw = {"service": "LDCT_LUNG_SCREENING", "visit_date": "2026-11-30", "note": note}
    raw.update(kw)
    return raw


CPAP_NOTE = ("58-year-old man referred for snoring and witnessed apneas. Clinical evaluation: history and exam done, "
             "Epworth 14, excessive daytime sleepiness. Attended PSG performed in a sleep laboratory, ordered by Dr. Lee: "
             "AHI 22 events per hour. Diagnosis: obstructive sleep apnea. Plan: start CPAP.")


def cpap_answer(ahi="22", quote="AHI 22 events per hour", reads=None, **over):
    """reads: how the model says the note writes the AHI. Left out, it is EXACT for the default note's plain "AHI 22
    events per hour" and not given otherwise (judge() then fills in code's own reading)."""
    r = reads if reads is not None else ("EXACT" if (ahi, quote) == ("22", "AHI 22 events per hour") else None)
    a = {
        "C1": {"status": "MET", "quote": "Diagnosis: obstructive sleep apnea"},
        "C2": {"status": "MET", "quote": "Clinical evaluation: history and exam done"},
        "C3": {"status": "MET", "quote": "Attended PSG performed in a sleep laboratory, ordered by Dr. Lee"},
        "C4": dict({"status": "FOUND", "quote": quote, "value": ahi}, **({"reads": r} if r is not None else {})),
        "C5": dict({"status": "FOUND", "quote": quote, "value": ahi}, **({"reads": r} if r is not None else {})),
        "C6": dict({"status": "FOUND", "quote": quote, "value": ahi}, **({"reads": r} if r is not None else {})),
        "C7": {"status": "MET", "quote": "excessive daytime sleepiness"},
    }
    for k, v in over.items():
        a[k] = v
    return {"criteria": [dict({"id": k, "value": "", "formula": ""}, **v) for k, v in a.items()]}


def cpap_case(note=CPAP_NOTE, **kw):
    raw = {"service": "CPAP_INITIAL_12_WEEKS", "visit_date": "2026-11-20", "note": note}
    raw.update(kw)
    return raw


BARI_NOTE = ("44-year-old woman, BMI 41.2 kg/m2. Type 2 diabetes on metformin, hypertension. Completed a 6-month "
             "medically supervised weight loss program without lasting weight loss. Requests laparoscopic Roux-en-Y "
             "gastric bypass.")


def bari_answer(**over):
    a = {
        "C1": {"status": "FOUND", "quote": "BMI 41.2 kg/m2", "value": "41.2", "reads": "EXACT"},
        "C2": {"status": "MET", "quote": "Type 2 diabetes on metformin"},
        "C3": {"status": "MET", "quote": "Completed a 6-month medically supervised weight loss program without lasting weight loss"},
    }
    for k, v in over.items():
        a[k] = v
    return {"criteria": [dict({"id": k, "value": "", "formula": ""}, **v) for k, v in a.items()]}


def bari_case(note=BARI_NOTE, **kw):
    raw = {"service": "RYGBP_LAPAROSCOPIC", "visit_date": "2026-10-02", "note": note}
    raw.update(kw)
    return raw


def agreeing_reads(answer, policy, case):
    """v0.5: an answer whose FOUND numbers carry no "reads" gets the reading code itself makes of them, as if the
    validator's model agreed with code. Tests written before v0.5 therefore still test code's own reader on its own
    (the second reader adds nothing); tests of the second reader give "reads" explicitly."""
    if not isinstance(answer, dict) or not isinstance(answer.get("criteria"), list):
        return answer
    kinds = {c["id"]: c for c in policy["criteria"] if c["kind"] == "NUMBER"}
    note_l = C.join_soft_lines(C.fold_lines(C.note_text(case)))
    out = []
    for e in answer["criteria"]:
        e = dict(e)
        c = kinds.get(e.get("id"))
        if c is not None and e.get("status") == "FOUND" and "reads" not in e:
            kind = "EXACT"
            if not (str(e.get("formula") or "").strip() and str(e.get("value") or "") == ""):
                import re as _re
                m = _re.search(r"[0-9]+(?:\.[0-9]+)?", str(e.get("value", "")))
                iv, _code = C.value_in_quote(note_l, str(e.get("quote", "")), m.group(0) if m else "x", c)
                kind = C.kind_of(iv) if iv is not None else "EXACT"
            e["reads"] = kind
        out.append(e)
    return dict(answer, criteria=out)


def judge(policy, raw_case, answer):
    case = C.normalise_case(raw_case, policy)
    return C.judge_raw(json.dumps(agreeing_reads(answer, policy, case)), policy, case), case


REG_RE = r"(?s)You check one health plan's registration"


def faithful_answer(raw, answer="FAITHFUL", logic="FAITHFUL", services="FAITHFUL", not_registered=()):
    """A registration check that finds every registered rule faithful (or the given answers)."""
    ids = [c["id"] for c in raw["criteria"]]
    ans = answer if isinstance(answer, dict) else {i: answer for i in ids}
    return {"rules": [{"id": i, "answer": ans.get(i, "FAITHFUL"), "why": "as the policy words say"} for i in ids],
            "logic": logic, "logic_why": "as written", "services": services, "services_why": "covered by the text",
            "not_registered": [{"condition": c, "kind": k} for k, c in not_registered]}
