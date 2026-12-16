"""Synthetic case specifications with labels by construction.

Each spec says, in plain words, which facts a made-up clinical note must state (or leave out). The expected verdict
and its deciding criteria are computed by code from the truth value each fact gives each criterion, with the policy's
own logic. A separate writer (an Artificial Intelligence Agent that never sees the contract, its prompt or these
labels) turns each spec into a note. The writer sees only `instructions`.

Run: python eval/specs.py SEED  -> eval/specs-<split>.json (dev and held-out drawn from disjoint seeds)
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.common import BARI, CPAP, LUNG, C  # noqa: E402

T, F, U = True, False, None   # criterion shown met, shown not met, not shown (unknown)


# ------------------------------------------------------------------ lung cancer screening (NCD 210.14)

def lung_options(r):
    age = r.randint(52, 75)
    py_p, py_y = r.choice([(1, 25), (1, 30), (1.5, 20), (2, 15), (1, 40), (1.5, 30)])
    return {
        "age": [
            ("ok", f"The patient is a {age}-year-old.", {"C1": T, "C2": T}),
            ("50", "The patient is a 50-year-old.", {"C1": T, "C2": T}),
            ("77", "The patient is a 77-year-old.", {"C1": T, "C2": T}),
            ("78", "The patient is a 78-year-old.", {"C1": T, "C2": F}),
            ("49", "The patient is a 49-year-old.", {"C1": F, "C2": T}),
        ],
        "symptoms": [
            ("denies", "The patient denies cough, coughing up blood, weight loss and chest pain.", {"C3": T}),
            ("fh_trap", "The patient's father died of lung cancer; the patient personally denies any cough, coughing up blood, weight loss or chest pain.", {"C3": T}),
            ("hemoptysis", "The patient reports coughing up blood for the past 3 weeks.", {"C3": F}),
            ("weight_loss", "The patient reports an unintentional weight loss of 7 kg over the last 3 months.", {"C3": F}),
            ("silent", "Do not mention symptoms at all (neither present nor absent).", {"C3": U}),
        ],
        "smoking_amount": [
            ("packs", f"Smoking history: {py_p} pack(s) per day for {py_y} years (write it in those words, do not state a pack-year total).", {"C4": T}),
            ("py_total", f"Smoking history: {r.choice([25, 32, 40, 45])} pack-years (state the total).", {"C4": T}),
            ("py_20", "Smoking history: exactly 20 pack-years (state the total).", {"C4": T}),
            ("cigs_ok", "Smoking history: 40 cigarettes a day for 15 years (write it in those words, no pack-year total).", {"C4": T}),
            ("cigs_low", "Smoking history: 10 cigarettes a day for 30 years (write it in those words, no pack-year total).", {"C4": F}),
            ("py_low", "Smoking history: 12 pack-years (state the total).", {"C4": F}),
            ("vague", "Say the patient was a 'heavy smoker for many years' with no amount and no number of years.", {"C4": U}),
        ],
        "status": [
            ("current", "The patient currently smokes.", {"C5": T, "C6": U}),
            ("quit_ago_ok", "The patient is a former smoker who quit 8 years ago (write 'quit 8 years ago').", {"C5": F, "C6": T}),
            ("quit_ago_bad", "The patient is a former smoker who quit 22 years ago (write 'quit 22 years ago').", {"C5": F, "C6": F}),
            ("quit_year_ok", "The patient is a former smoker who quit in 2016 (write the year).", {"C5": F, "C6": T}),
            ("quit_year_bad", "The patient is a former smoker who quit in 2005 (write the year).", {"C5": F, "C6": F}),
            ("quit_year_edge", "The patient is a former smoker who quit in 2011 (write only the year, no month).", {"C5": F, "C6": U}),
        ],
        "order": [
            ("ordered", "Plan: low-dose CT (LDCT) lung cancer screening ordered today.", {"C7": T}),
            ("not_yet", "Plan: will discuss low-dose CT screening again at the next visit; nothing ordered today.", {"C7": F}),
        ],
        "counseling": [
            ("full", "Document a counseling and shared decision-making visit today: eligibility reviewed, a decision aid used, counseling on yearly screening adherence and on other illnesses and willingness to have treatment, and smoking-cessation (or staying smoke-free) counseling. Say it is the first screening.", {"C8": T}),
            ("annual", "Say this is the yearly follow-up screen: the first LDCT screening was done last year and was negative.", {"C8": T}),
            ("none", "Do not mention any counseling or shared decision-making, and do not say whether this is the first screening.", {"C8": U}),
        ],
    }


def lung_spec(r, kind):
    o = lung_options(r)
    base = {"age": "ok", "symptoms": "denies", "smoking_amount": "packs", "status": r.choice(["current", "quit_ago_ok", "quit_year_ok"]),
            "order": "ordered", "counseling": "full"}
    return _vary(r, o, base, kind)


# ------------------------------------------------------------------ CPAP (NCD 240.4)

def cpap_options(r):
    hi = r.randint(16, 58)
    mid = r.randint(6, 13)
    return {
        "diagnosis": [("ok", f"Adult patient, {r.randint(32, 74)} years old; assessment: obstructive sleep apnea.", {"C1": T})],
        "evaluation": [
            ("done", "A clinician took a sleep history and examined the patient (clinical evaluation documented).", {"C2": T}),
            ("none", "Do not mention any history-taking or examination; the note only reports the test result and the plan.", {"C2": U}),
        ],
        "test": [
            ("psg", "The sleep test was an attended polysomnography (PSG) in a sleep laboratory, ordered by the treating physician.", {"C3": T}),
            ("hst3", "The sleep test was an unattended home sleep test with a Type III device, ordered by the treating physician.", {"C3": T}),
            ("hst4_3ch", "The sleep test was an unattended home sleep test with a Type IV device recording 3 channels, ordered by the treating physician.", {"C3": T}),
            ("hst4_2ch", "The sleep test was an unattended home sleep test with a Type IV device recording only 2 channels (oximetry and heart rate), ordered by the treating physician.", {"C3": F}),
            ("oximetry", "The only test was overnight pulse oximetry at home, ordered by the treating physician; no sleep study was done.", {"C3": F}),
        ],
        "ahi": [
            ("high", f"AHI {hi} events per hour.", {"C4": T, "C5": T, "C6": F}),
            ("15", "AHI exactly 15 events per hour.", {"C4": T, "C5": T, "C6": F}),
            ("rdi", f"Report only an RDI (respiratory disturbance index) of {hi} events per hour, no AHI.", {"C4": T, "C5": T, "C6": F}),
            ("titration_trap", f"Diagnostic part of the study: AHI {hi} events per hour; later in the same night on CPAP titration the AHI fell to 2.", {"C4": T, "C5": T, "C6": F}),
            ("mid", f"AHI {mid} events per hour.", {"C4": F, "C5": T, "C6": T}),
            ("low", "AHI 3 events per hour.", {"C4": F, "C5": F, "C6": T}),
            ("below5", "Write the result as 'AHI <5 events per hour'.", {"C4": F, "C5": F, "C6": T}),
        ],
        "symptoms": [
            ("eds", "The patient has excessive daytime sleepiness (Epworth score 15).", {"C7": T}),
            ("htn", "The patient has hypertension treated with lisinopril.", {"C7": T}),
            ("stroke", "The patient had a stroke two years ago.", {"C7": T}),
            ("none", "The patient denies daytime sleepiness, insomnia, mood or memory problems, and has no hypertension, heart disease or stroke.", {"C7": F}),
            ("fh_trap", "The patient denies daytime sleepiness and insomnia and has normal blood pressure; the patient's mother has hypertension.", {"C7": F}),
        ],
    }


def cpap_spec(r, kind):
    o = cpap_options(r)
    base = {"diagnosis": "ok", "evaluation": "done", "test": r.choice(["psg", "hst3"]), "ahi": "high", "symptoms": r.choice(["eds", "htn"])}
    return _vary(r, o, base, kind)


# ------------------------------------------------------------------ bariatric surgery (NCD 100.1)

def bari_options(r):
    bmi = round(r.uniform(36.5, 52.0), 1)
    return {
        "bmi": [
            ("ok", f"BMI {bmi} kg/m2.", {"C1": T}),
            ("35", "BMI 35.0 kg/m2.", {"C1": T}),
            ("low", "BMI 34.6 kg/m2.", {"C1": F}),
            ("over40", "Write the BMI as 'BMI >40' (no exact value).", {"C1": T}),
            ("weight_only", "Give only weight 121 kg and height 1.70 m; do not state a BMI.", {"C1": T, "_hard": "BMI must be computed (41.9); the contract does not compute BMI"}),
            ("history_trap", f"BMI today {bmi} kg/m2; mention that two years ago the BMI was 33.1.", {"C1": T}),
        ],
        "comorbidity": [
            ("t2dm", "The patient has type 2 diabetes treated with metformin.", {"C2": T}),
            ("htn", "The patient has hypertension on two medicines.", {"C2": T}),
            ("osa", "The patient has obstructive sleep apnea on CPAP.", {"C2": T}),
            ("none", "No significant past medical history; normal blood pressure and normal blood sugar.", {"C2": F}),
            ("fh_trap", "No significant past medical history; HbA1c 5.3%; the patient's father and brother have type 2 diabetes.", {"C2": F}),
        ],
        "prior_treatment": [
            ("failed", "Completed a 6-month medically supervised weight-loss program and regained the weight.", {"C3": T}),
            ("failed_drugs", "Tried a prescribed weight-loss medicine with diet counseling for a year without lasting weight loss.", {"C3": T}),
            ("never", "The patient has never tried a diet, exercise or medicine program for weight loss.", {"C3": F}),
            ("silent", "Do not mention any earlier weight-loss treatment.", {"C3": U}),
        ],
        "service": [
            ("rygb", "Requests laparoscopic Roux-en-Y gastric bypass.", {"_service": "RYGBP_LAPAROSCOPIC"}),
            ("lagb", "Requests laparoscopic adjustable gastric banding.", {"_service": "LAGB_LAPAROSCOPIC"}),
            ("balloon", "Requests an intragastric balloon.", {"_service": "GASTRIC_BALLOON"}),
            ("open_sleeve", "Requests an open sleeve gastrectomy.", {"_service": "SLEEVE_OPEN"}),
        ],
    }


def bari_spec(r, kind):
    o = bari_options(r)
    base = {"bmi": "ok", "comorbidity": r.choice(["t2dm", "htn", "osa"]), "prior_treatment": "failed", "service": r.choice(["rygb", "lagb"])}
    return _vary(r, o, base, kind)


# ------------------------------------------------------------------ assembly

POLICIES = {"lung": (LUNG, lung_spec, "LDCT_LUNG_SCREENING"), "cpap": (CPAP, cpap_spec, "CPAP_INITIAL_12_WEEKS"),
            "bari": (BARI, bari_spec, None)}


def _vary(r, o, base, kind):
    """kind: 'base' keeps the base choices; 'one' changes one slot; 'two' changes two slots (any option)."""
    pick = dict(base)
    slots = [k for k in o if len(o[k]) > 1]
    n = {"base": 0, "one": 1, "two": 2}[kind]
    for k in r.sample(slots, n):
        pick[k] = r.choice([name for name, _t, _v in o[k] if name != base[k]])
    return o, pick


def label(policy, o, pick, service):
    truth = {c["id"]: U for c in policy["criteria"]}
    hard = []
    for k, name in pick.items():
        _n, _text, vals = next(x for x in o[k] if x[0] == name)
        for cid, v in vals.items():
            if cid == "_service":
                service = v
            elif cid == "_hard":
                hard.append(v)
            else:
                truth[cid] = v
    if service not in policy["services"]:
        return "NOT_COVERED", ["SERVICE"], truth, service, hard
    v = C.evaluate(policy["logic"], truth)
    if v is True:
        return "COVERED", [], truth, service, hard
    if v is False:
        return "NOT_COVERED", C.reasons(policy["logic"], truth, False), truth, service, hard
    return "MISSING_INFO", C.reasons(policy["logic"], truth, None), truth, service, hard


def make(seed, n_per_policy, split):
    r = random.Random(seed)
    out = []
    kinds = ["base"] * 2 + ["one"] * 5 + ["two"] * 3
    for key, (policy, fn, service) in POLICIES.items():
        for i in range(n_per_policy):
            o, pick = fn(r, kinds[i % len(kinds)] if split == "dev" else r.choice(kinds))
            verdict, reasons, truth, svc, hard = label(policy, o, pick, service)
            texts = [next(x for x in o[k] if x[0] == name)[1] for k, name in pick.items()]
            month = r.randint(9, 11)
            out.append({
                "id": f"{split}-{key}-{i + 1:02d}", "policy": policy["id"], "service": svc,
                "visit_date": f"2026-{month:02d}-{r.randint(1, 28):02d}",
                "choices": pick, "instructions": texts,
                "expected": {"verdict": verdict, "reasons": reasons, "truth": truth, "hard": hard},
            })
    return out


if __name__ == "__main__":
    split, seed, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    specs = make(seed, n, split)
    (ROOT / "eval" / f"specs-{split}.json").write_text(json.dumps(specs, indent=1) + "\n")
    from collections import Counter
    print(split, len(specs), Counter(s["expected"]["verdict"] for s in specs))
