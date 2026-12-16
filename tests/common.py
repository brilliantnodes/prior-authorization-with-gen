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


LUNG_ID, CPAP_ID, BARI_ID = "NCD-210.14-v1", "NCD-240.4-v1", "NCD-100.1-v1"
LUNG = C.normalise_policy(policy_raw(LUNG_ID))
CPAP = C.normalise_policy(policy_raw(CPAP_ID))
BARI = C.normalise_policy(policy_raw(BARI_ID))

LUNG_NOTE = ("67-year-old woman seen for lung cancer screening. Former smoker, smoked 1.5 packs per day for 30 years, "
             "quit in 2014. Denies cough, hemoptysis, weight loss or chest pain. Shared decision-making visit today: "
             "eligibility confirmed, decision aid used, counseled on annual adherence, comorbidities and willingness to "
             "be treated, and on staying smoke-free. First screening. LDCT lung cancer screening ordered.")


def lung_answer(**over):
    a = {
        "C1": {"status": "FOUND", "quote": "67-year-old woman", "value": "67"},
        "C2": {"status": "FOUND", "quote": "67-year-old woman", "value": "67"},
        "C3": {"status": "MET", "quote": "Denies cough, hemoptysis, weight loss or chest pain"},
        "C4": {"status": "FOUND", "quote": "smoked 1.5 packs per day for 30 years", "value": "", "formula": "1.5 * 30"},
        "C5": {"status": "NOT_MET", "quote": "Former smoker"},
        "C6": {"status": "FOUND", "quote": "quit in 2014", "value": "", "formula": "VISIT_YEAR - 2014"},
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


def cpap_answer(ahi="22", quote="AHI 22 events per hour", **over):
    a = {
        "C1": {"status": "MET", "quote": "Diagnosis: obstructive sleep apnea"},
        "C2": {"status": "MET", "quote": "Clinical evaluation: history and exam done"},
        "C3": {"status": "MET", "quote": "Attended PSG performed in a sleep laboratory, ordered by Dr. Lee"},
        "C4": {"status": "FOUND", "quote": quote, "value": ahi},
        "C5": {"status": "FOUND", "quote": quote, "value": ahi},
        "C6": {"status": "FOUND", "quote": quote, "value": ahi},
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
        "C1": {"status": "FOUND", "quote": "BMI 41.2 kg/m2", "value": "41.2"},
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


def judge(policy, raw_case, answer):
    case = C.normalise_case(raw_case, policy)
    return C.judge_raw(json.dumps(answer), policy, case), case
