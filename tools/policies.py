"""The three registered policies, built from the CMS texts in policies/*.txt (each paragraph checked word for word
against cms.gov on 16 Dec 2026). Writes policies/<id>.json. Run: python tools/policies.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CMS = "https://www.cms.gov/medicare-coverage-database/view/ncd.aspx?NCDId="


def text(name):
    return (ROOT / "policies" / name).read_text()


LUNG = {
    "id": "NCD-210.14-v2",
    "title": "Medicare NCD 210.14: Lung Cancer Screening with Low Dose Computed Tomography (LDCT), eligibility (B)",
    "source_url": CMS + "364",
    "text": text("ncd-210.14-text.txt"),
    "services": ["LDCT_LUNG_SCREENING"],
    "service_names": {"LDCT_LUNG_SCREENING": "lung cancer screening with low dose computed tomography (LDCT)"},
    "criteria": [
        {"id": "C1", "kind": "NUMBER", "ask": "The patient's age at the visit is at least 50.", "policy_quote": "Age 50 - 77 years",
         "measure": "age", "op": ">=", "threshold": 50, "unit": "years",
         "before": ["age", "aged"], "after": ["year-old", "year old", "years old", "years of age", "yo", "y/o", "y.o.", "yr old", "yr-old", "yrs old", "yof", "yom"], "now": True, "valid": [0, 120]},
        {"id": "C2", "kind": "NUMBER", "ask": "The patient's age at the visit is at most 77.", "policy_quote": "Age 50 - 77 years",
         "measure": "age", "op": "<=", "threshold": 77, "unit": "years",
         "before": ["age", "aged"], "after": ["year-old", "year old", "years old", "years of age", "yo", "y/o", "y.o.", "yr old", "yr-old", "yrs old", "yof", "yom"], "now": True, "valid": [0, 120]},
        {"id": "C3", "kind": "FACT", "ask": "The patient has no signs or symptoms of lung cancer (for example no unexplained cough, coughing blood, weight loss or chest pain).",
         "policy_quote": "Asymptomatic (no signs or symptoms of lung cancer)"},
        {"id": "C4", "kind": "NUMBER", "ask": "The patient's tobacco smoking history in pack-years (packs per day times years smoked; 20 cigarettes = 1 pack).",
         "policy_quote": "Tobacco smoking history of at least 20 pack-years", "measure": "smoking history", "op": ">=", "threshold": 20,
         "unit": "pack-years", "derive": "pack_years", "before": ["pack-years", "pack-year", "pack years", "pack year", "pack-yrs"],
         "after": ["pack-year", "pack-years", "pack year", "pack years", "pack-yr", "pack-yrs", "pack yrs", "pk-yr", "pk-yrs", "pk yrs", "py"],
         "exclude": ["household", "secondhand", "second-hand", "passive", "exposure", "marijuana", "cannabis", "chew", "snuff", "vap", "e-cig", "hookah", "pipe"], "valid": [0, 300]},
        {"id": "C5", "kind": "FACT", "ask": "The patient currently smokes.", "policy_quote": "Current smoker"},
        {"id": "C6", "kind": "NUMBER", "ask": "For a former smoker: years since the patient quit smoking.",
         "policy_quote": "one who has quit smoking within the last 15 years", "measure": "years since quitting", "op": "<=",
         "threshold": 15, "unit": "years", "derive": "years_since",
         "before": ["quit", "quit smoking", "quitting", "stopped smoking", "ceased smoking", "gave up smoking"],
         "units": ["years ago", "year ago", "yrs ago", "yr ago"], "unit_required": True, "context": ["smok", "tobacco", "cigar"],
         "exclude": ["vap", "e-cig", "ecig", "alcohol", "drink", "marijuana", "cannabis", "chew", "snuff"],
         "valid": [0, 100]},
        {"id": "C7", "kind": "FACT", "ask": "The treating practitioner has ordered lung cancer screening with LDCT (an order given, not only discussed).",
         "policy_quote": "Receive an order for lung cancer screening with LDCT"},
        {"id": "C8", "kind": "FACT", "ask": "If this is the patient's first LDCT screening, the note documents a counseling and shared decision-making visit: eligibility determined, shared decision-making with one or more decision aids, counseling on yearly adherence and on comorbidities and willingness to be treated, and counseling on stopping or staying off smoking. MET also if the note shows this is not the first screening.",
         "policy_quote": "the beneficiary must receive a counseling and shared decision-making visit"},
    ],
    "logic": {"all": ["C1", "C2", "C3", "C4", {"any": ["C5", "C6"]}, "C7", "C8"]},
}

CPAP = {
    "id": "NCD-240.4-v2",
    "title": "Medicare NCD 240.4: CPAP Therapy for Obstructive Sleep Apnea, initial 12-week period (B)",
    "source_url": CMS + "226",
    "text": text("ncd-240.4-text.txt"),
    "services": ["CPAP_INITIAL_12_WEEKS"],
    "service_names": {"CPAP_INITIAL_12_WEEKS": "continuous positive airway pressure (CPAP) therapy, initial 12-week period"},
    "criteria": [
        {"id": "C1", "kind": "FACT", "ask": "The patient is an adult diagnosed with obstructive sleep apnea (OSA).",
         "policy_quote": "The use of CPAP is covered under Medicare when used in adult patients with OSA."},
        {"id": "C2", "kind": "FACT", "ask": "The diagnosis includes a clinical evaluation (history and examination by a clinician).",
         "policy_quote": "A positive diagnosis of OSA for the coverage of CPAP must include a clinical evaluation"},
        {"id": "C3", "kind": "FACT", "ask": "The sleep test was of an accepted type and ordered by the treating physician: attended polysomnography (PSG) in a sleep laboratory, or an unattended home sleep test (HST) with a Type II or Type III device, or a Type IV device measuring at least 3 channels. Judge only the type of test and who ordered it here; the result is judged by the AHI criteria.",
         "policy_quote": "attended PSG performed in a sleep laboratory"},
        {"id": "C4", "kind": "NUMBER", "ask": "The apnea-hypopnea index (AHI) or respiratory disturbance index (RDI) from that sleep test, in events per hour.",
         "policy_quote": "AHI or RDI greater than or equal to 15 events per hour", "measure": "AHI or RDI", "op": ">=", "threshold": 15,
         "unit": "events per hour", "before": ["ahi", "rdi", "rei", "pahi", "apnea-hypopnea index", "apnea hypopnea index", "apnoea-hypopnoea index", "respiratory disturbance index", "respiratory event index"],
         "units": ["events per hour", "events/hour", "events/hr", "events/h", "per hour", "/h", "/hr", "events"], "exclude": ["pap", "bilevel", "titrat", "residual", "treated", "treatment", "therapy", "oral appliance", "rem sleep", "in rem", "rem ahi", "rem-ahi", "(rem)", "supine", "positional", "non-rem"], "now": True, "valid": [0, 200]},
        {"id": "C5", "kind": "NUMBER", "ask": "The same AHI or RDI (events per hour), for the lower band.",
         "policy_quote": "AHI or RDI greater than or equal to 5 events and less than or equal to 14 events per hour", "measure": "AHI or RDI",
         "op": ">=", "threshold": 5, "unit": "events per hour", "before": ["ahi", "rdi", "rei", "pahi", "apnea-hypopnea index", "apnea hypopnea index", "apnoea-hypopnoea index", "respiratory disturbance index", "respiratory event index"],
         "units": ["events per hour", "events/hour", "events/hr", "events/h", "per hour", "/h", "/hr", "events"], "exclude": ["pap", "bilevel", "titrat", "residual", "treated", "treatment", "therapy", "oral appliance", "rem sleep", "in rem", "rem ahi", "rem-ahi", "(rem)", "supine", "positional", "non-rem"], "now": True, "valid": [0, 200]},
        {"id": "C6", "kind": "NUMBER", "ask": "The same AHI or RDI (events per hour), for the upper end of the lower band.",
         "policy_quote": "AHI or RDI greater than or equal to 5 events and less than or equal to 14 events per hour", "measure": "AHI or RDI",
         "op": "<=", "threshold": 14, "unit": "events per hour", "before": ["ahi", "rdi", "rei", "pahi", "apnea-hypopnea index", "apnea hypopnea index", "apnoea-hypopnoea index", "respiratory disturbance index", "respiratory event index"],
         "units": ["events per hour", "events/hour", "events/hr", "events/h", "per hour", "/h", "/hr", "events"], "exclude": ["pap", "bilevel", "titrat", "residual", "treated", "treatment", "therapy", "oral appliance", "rem sleep", "in rem", "rem ahi", "rem-ahi", "(rem)", "supine", "positional", "non-rem"], "now": True, "valid": [0, 200]},
        {"id": "C7", "kind": "FACT", "ask": "The note documents at least one of: excessive daytime sleepiness, impaired cognition, a mood disorder, insomnia, hypertension, ischemic heart disease, or a history of stroke.",
         "policy_quote": "documented symptoms of excessive daytime sleepiness, impaired cognition, mood disorders or insomnia, or documented hypertension, ischemic heart disease, or history of stroke"},
    ],
    "logic": {"all": ["C1", "C2", "C3", {"any": ["C4", {"all": ["C5", "C6", "C7"]}]}]},
}

BARIATRIC = {
    "id": "NCD-100.1-v2",
    "title": "Medicare NCD 100.1: Bariatric Surgery for Co-Morbid Conditions Related to Morbid Obesity, national coverage (B, C)",
    "source_url": CMS + "57",
    "text": text("ncd-100.1-text.txt"),
    "services": ["RYGBP_OPEN", "RYGBP_LAPAROSCOPIC", "BPD_DS_OPEN", "BPD_DS_LAPAROSCOPIC", "LAGB_LAPAROSCOPIC"],
    "service_names": {"RYGBP_OPEN": "open Roux-en-Y gastric bypass", "RYGBP_LAPAROSCOPIC": "laparoscopic Roux-en-Y gastric bypass",
                      "BPD_DS_OPEN": "open biliopancreatic diversion with duodenal switch",
                      "BPD_DS_LAPAROSCOPIC": "laparoscopic biliopancreatic diversion with duodenal switch",
                      "LAGB_LAPAROSCOPIC": "laparoscopic adjustable gastric banding"},
    "criteria": [
        {"id": "C1", "kind": "NUMBER", "ask": "The patient's body-mass index (BMI), in kg/m2.", "policy_quote": "body-mass index ≥ 35",
         "measure": "BMI", "op": ">=", "threshold": 35, "unit": "kg/m2",
         "before": ["bmi", "body mass index", "body-mass index"], "units": ["kg/m2", "kg/m^2"], "exclude": ["pregnan", "postpartum", "starting", "highest", "lowest", "peak", "heaviest", "goal", "target"], "now": True, "valid": [10, 100]},
        {"id": "C2", "kind": "FACT", "ask": "The patient has at least one co-morbidity related to obesity (type 2 diabetes counts; examples: hypertension, obstructive sleep apnea, osteoarthritis of a weight-bearing joint).",
         "policy_quote": "have at least one co-morbidity related to obesity"},
        {"id": "C3", "kind": "FACT", "ask": "The patient has previously tried medical treatment for obesity (for example a supervised diet, exercise or drug program) without success.",
         "policy_quote": "have been previously unsuccessful with medical treatment for obesity"},
    ],
    "logic": {"all": ["C1", "C2", "C3"]},
}

# v3 of the CPAP registration (18 Dec 2026): the validators' registration check found that v2 asks nobody whether the
# sleep test was "furnished under appropriate physician supervision". v3 registers that sentence as its own rule (C8);
# C3 now judges only the type of test. v2 stays as it was: the earlier records were made with it.
CPAP3 = json.loads(json.dumps(CPAP))
CPAP3["id"] = "NCD-240.4-v3"
CPAP3["criteria"][2]["ask"] = (
    "The sleep test was of an accepted type: attended polysomnography (PSG) in a sleep laboratory, or an unattended "
    "home sleep test (HST) with a Type II or Type III device, or a Type IV device measuring at least 3 channels. "
    "Judge only the type of test here; who ordered and supervised it is C8, and the result is judged by the AHI criteria.")
CPAP3["criteria"].append({
    "id": "C8", "kind": "FACT",
    "ask": "The sleep test was ordered beforehand by the patient's treating physician and was furnished under appropriate "
           "physician supervision.",
    "policy_quote": "The sleep test must have been previously ordered by the beneficiary\u2019s treating physician and furnished "
                    "under appropriate physician supervision."})
CPAP3["logic"] = {"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": ["C5", "C6", "C7"]}]}]}
# the policy names the AHI and the RDI only: v3 drops REI and pAHI (related measures the policy does not name, which
# the validators' check refused) and the bare word "events" after the number
for _c in CPAP3["criteria"]:
    if _c["kind"] == "NUMBER":
        _c["before"] = [b for b in _c["before"] if b not in ("rei", "pahi", "respiratory event index")]
        _c["units"] = [u for u in _c["units"] if u != "events"]

# v3 of the lung registration (18 Dec 2026): the validators' registration check found that v2 narrows two rules. C7
# asked for an order by the treating practitioner (the policy asks only that the patient receive an order), and C8
# left out parts of the counseling visit the policy lists ("diagnosis and treatment", cessation information). v3 asks
# what the policy's words ask. v2 stays as it was: the earlier records were made with it.
LUNG3 = json.loads(json.dumps(LUNG))
LUNG3["id"] = "NCD-210.14-v3"
LUNG3["criteria"][6]["ask"] = ("The patient has received an order for lung cancer screening with LDCT (an order given, not "
                               "only discussed).")
LUNG3["criteria"][7]["ask"] = (
    'For a first LDCT screening only: a counseling and shared decision-making visit before it, documented in the no'
    'te, covering eligibility; shared decision-making with one or more decision aids; adherence to annual screening'
    ', impact of comorbidities, and ability or willingness to undergo diagnosis and treatment; and staying smoke-fr'
    'ee (former smoker) or quitting (current smoker), with cessation information if appropriate. MET also if the no'
    'te shows this is not the first screening.')

ALL = [LUNG, CPAP, BARIATRIC, CPAP3, LUNG3]
# every service a provider may ask for in the demo (the policy lists only the covered ones)
SERVICES = {
    "NCD-210.14-v2": ["LDCT_LUNG_SCREENING"],
    "NCD-210.14-v3": ["LDCT_LUNG_SCREENING"],
    "NCD-240.4-v2": ["CPAP_INITIAL_12_WEEKS"],
    "NCD-240.4-v3": ["CPAP_INITIAL_12_WEEKS"],
    "NCD-100.1-v2": ["RYGBP_LAPAROSCOPIC", "RYGBP_OPEN", "BPD_DS_LAPAROSCOPIC", "BPD_DS_OPEN", "LAGB_LAPAROSCOPIC", "LSG_LAPAROSCOPIC",
                     "SLEEVE_OPEN", "AGB_OPEN", "VBG", "INTESTINAL_BYPASS", "GASTRIC_BALLOON"],
}

# since v0.7.2 a NUMBER rule names one of the contract's own measure readers; how the measure is read in a note (its
# names, units, exclusions, plausible values) is the contract's, not the plan's
READER_OF = {"age": "age", "BMI": "bmi", "AHI or RDI": "ahi", "smoking history": "pack_years", "years since quitting": "years_since_quit"}
READER_FIELDS = ("measure", "unit", "derive", "before", "after", "units", "unit_required", "now", "context", "exclude", "valid")
for _p in ALL:
    for _c in _p["criteria"]:
        if _c["kind"] == "NUMBER":
            _c["reader"] = READER_OF[_c["measure"]]
            for _f in READER_FIELDS:
                _c.pop(_f, None)

if __name__ == "__main__":
    for p in ALL:
        (ROOT / "policies" / (p["id"] + ".json")).write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n")
        print("wrote", p["id"])
