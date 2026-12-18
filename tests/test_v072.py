"""v0.7.2: what the second simulated steward review (18 Dec 2026, on v0.7.1) found. Notes and policy variants are made
up; the CMS texts are public. The live answer of probe-cpap-04 is the leader's own, from eval/runs."""
import json
from pathlib import Path

import pytest

from tests.common import (BARI_ID, CPAP_ID, CPAP_NOTE, LUNG_ID, C, bari_answer, bari_case, cpap_answer, cpap_case, judge,
                          lung_answer, lung_case, policy_raw)
from tests.test_v07 import bari, refused, with_crit

ROOT = Path(__file__).resolve().parents[1]
LUNG3 = C.normalise_policy(policy_raw("NCD-210.14-v3"))
CPAP3 = C.normalise_policy(policy_raw("NCD-240.4-v3"))
CPAP = C.normalise_policy(policy_raw(CPAP_ID))
BARI = C.normalise_policy(policy_raw(BARI_ID))
LUNG = C.normalise_policy(policy_raw(LUNG_ID))
SAMPLES = {s["id"]: s for s in json.loads((ROOT / "web" / "src" / "data.json").read_text())["samples"]}


def items(r):
    return {i["id"]: i for i in r["items"]}


# ------------------------------------------------------------------ M1: a FACT quote may not drop its own negation


def lung01(c3_quote):
    s = SAMPLES["dev-lung-01"]
    case = {"service": s["service"], "visit_date": s["visit_date"], "note": s["note"]}
    a = {"criteria": [
        {"id": "S0", "status": "MET", "quote": "Low-dose CT (LDCT) lung cancer screening ordered today"},
        {"id": "C1", "status": "FOUND", "quote": "53-year-old male", "value": "53", "reads": "EXACT"},
        {"id": "C2", "status": "FOUND", "quote": "53-year-old male", "value": "53", "reads": "EXACT"},
        {"id": "C3", "status": "MET", "quote": c3_quote},
        {"id": "C4", "status": "FOUND", "quote": "He smoked 1 pack per day for 30 years", "value": "", "formula": "1 * 30", "reads": "EXACT"},
        {"id": "C5", "status": "NOT_MET", "quote": "Former smoker, quit in 2016"},
        {"id": "C6", "status": "FOUND", "quote": "quit in 2016", "value": "", "formula": "VISIT_YEAR - 2016", "reads": "EXACT"},
        {"id": "C7", "status": "MET", "quote": "Low-dose CT (LDCT) lung cancer screening ordered today"},
        {"id": "C8", "status": "MET", "quote": "Shared decision-making visit held today"}]}
    return judge(LUNG3, case, a)[0]


def test_a_quote_that_drops_denies_is_not_evidence():
    # v0.7.3: the evidence stored for a finding is the note's whole sentence, so a quote cut out of "Denies ..." is
    # stored with its "Denies" and reads as what it is; validators bind that sentence
    honest = lung01("Denies cough, coughing up blood, weight loss and chest pain")
    cut = lung01("cough, coughing up blood, weight loss and chest pain")
    assert honest["verdict"] == cut["verdict"] == "COVERED"
    assert items(cut)["C3"]["quote"] == items(honest)["C3"]["quote"]
    assert items(cut)["C3"]["quote"].startswith("denies cough")
    assert C.agree(honest, cut)


@pytest.mark.parametrize("note,quote,sentence", [
    ("Cough: denied. LDCT ordered.", "Cough", "cough: denied."),
    ("No fever, cough or weight loss.", "cough or weight loss", "no fever, cough or weight loss."),
    ("If symptoms appear, CT chest.", "symptoms appear", "if symptoms appear, ct chest."),
    ("Mother has insomnia and daytime sleepiness.", "insomnia and daytime sleepiness", "mother has insomnia and daytime sleepiness."),
    ("Hypertension: no. Diabetes: yes.", "Hypertension", "hypertension: no. diabetes: yes."),   # "no." may be "No. 5": runs on
    ("ROS negative for cough; LDCT ordered.", "cough", "ros negative for cough;"),
    ("Denies cough. LDCT ordered.", "Denies cough.", "denies cough."),
    ("Former smoker; quit in 2016. Denies cough.", "quit in 2016.", "quit in 2016."),
    ("Has cough. No cough now.", "cough", None),                  # the quote stands in two sentences
])
def test_fact_sentence(note, quote, sentence):
    assert C.fact_sentence(C.join_soft_lines(C.fold_lines(note)), quote) == sentence


def test_validators_bind_whether_the_evidence_is_a_denial():
    note = CPAP_NOTE.replace("excessive daytime sleepiness.", "excessive daytime sleepiness. Denies insomnia, impaired "
                                                                "cognition or mood disorders.")
    mine = judge(CPAP, cpap_case(note), cpap_answer())[0]
    leader = judge(CPAP, cpap_case(note), cpap_answer(C7={"status": "MET", "quote": "Denies insomnia, impaired cognition or mood disorders"}))[0]
    assert mine["verdict"] == leader["verdict"] == "COVERED"
    assert not C.agree(mine, leader)                     # a denied symptom is not stored as the symptom
    other = judge(CPAP, cpap_case(note), cpap_answer(C7={"status": "MET", "quote": "Epworth 14, excessive daytime sleepiness"}))[0]
    assert C.agree(mine, other)                          # two plain quotes of the same finding agree


# ------------------------------------------------------------------ M2: a result that is not the final one


def test_the_live_preliminary_read_no_longer_pays():
    run = json.loads((ROOT / "eval" / "runs" / "check-v051-probes.json").read_text())
    case = run["chain"]["probe-cpap-04"]
    leader = case["results"][0]["items"]
    ans = {"criteria": [{k: i[k] for k in ("id", "status", "quote", "value", "formula", "reads")} for i in leader]}
    pol = C.normalise_policy(policy_raw(case["policy"].split("/")[-1]))
    raw = {k: case["case"][k] for k in ("service", "visit_date", "note")}
    r = C.judge_raw(json.dumps(ans), pol, C.normalise_case(raw, pol))
    assert "preliminary read" in raw["note"] and r["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("line", [
    "AHI 17 events per hour on the preliminary read.", "AHI 18 events per hour, rescored to 8.",
    "AHI 18 events per hour, superseded by the repeat study.", "AHI 18 events per hour (study invalidated).",
    "AHI 18 events per hour, study voided.", "AHI 18 events per hour, an artifact.",
    "AHI 18 events per hour (awaiting final report).", "AHI 18 events per hour on the unscored draft.",
    "AHI 18 events per hour by the technician; the physician scored it 8.", "AHI 18 events per hour (stated).",
    "AHI 18 events per hour per patient report.", "AHI 18 events per hour with the mandibular device.",
    "AHI 18 events per hour in the lateral position.", "AHI 18 events per hour for the first 2 hours.",
    "AHI 18 events per hour using the 1% rule.", "AHI 18 events per hour (typo, actual 31).",
])
def test_ahi_wordings_that_are_not_the_patients_value_now(line):
    note = CPAP_NOTE.replace("AHI 22 events per hour.", line)
    n = next(t for t in line.split() if t.isdigit())
    r = judge(CPAP3, cpap_case(note), cpap_answer(n, line.split(" events per hour")[0] + " events per hour", reads="EXACT",
                                                  C8={"status": "MET", "quote": "ordered by Dr. Lee"}))[0]
    assert r["verdict"] != "COVERED" and items(r)["C4"]["truth"] is None


@pytest.mark.parametrize("line,quote", [
    ("BMI 41.2 kg/m2 at admission.", "BMI 41.2 kg/m2"), ("BMI 41.2 kg/m2, recorded wrongly.", "BMI 41.2 kg/m2"),
    ("BMI 41.2 kg/m2 (calculated incorrectly).", "BMI 41.2 kg/m2"), ("BMI 41.2 kg/m2 at 20 weeks gestation.", "BMI 41.2 kg/m2"),
])
def test_bmi_wordings_that_are_not_the_patients_value_now(line, quote):
    note = "44-year-old woman, " + line + " Type 2 diabetes on metformin, hypertension. Completed a 6-month " \
           "medically supervised weight loss program without lasting weight loss. Requests laparoscopic Roux-en-Y gastric bypass."
    r = judge(BARI, bari_case(note), bari_answer(C1={"status": "FOUND", "quote": quote, "value": "41.2", "reads": "EXACT"}))[0]
    assert items(r)["C1"]["truth"] is None


# ------------------------------------------------------------------ M3: an unknown number keeps no sign the model wrote


@pytest.mark.parametrize("value,reads,line", [
    (">5", "MORE_THAN", "AHI <5 events per hour, pending physician review."),
    ("-5", "EXACT", "AHI <5 events per hour, pending physician review."),
    (">=5", "AT_LEAST", "AHI <5 events per hour, pending physician review."),
    (">5", "MORE_THAN", "AHI <5 events per hour."),
])
def test_an_unknown_number_stores_no_sign_the_model_wrote(value, reads, line):
    note = CPAP_NOTE.replace("AHI 22 events per hour.", line)
    case = C.normalise_case(cpap_case(note), CPAP)
    ans = cpap_answer(value, "AHI <5 events per hour", reads=reads)
    r = C.judge_raw(json.dumps(ans), CPAP, case)
    c4 = items(r)["C4"]
    # v0.7.3: an unknown number is stored in one form, with no value, reading or formula from the model
    assert c4["truth"] is None and c4["quote"] == "AHI <5 events per hour"
    assert (c4["value"], c4["reads"], c4["formula"]) == ("", "", "") and c4["code"] == "V_UNREAD"
    assert C.result_ok(r, CPAP, case)                    # the stored record still re-judges to itself


def test_a_known_number_still_stores_codes_reading():
    case = C.normalise_case(cpap_case(CPAP_NOTE.replace("AHI 22 events per hour.", "AHI <5 events per hour.")), CPAP)
    r = C.judge_raw(json.dumps(cpap_answer("5", "AHI <5 events per hour", reads="LESS_THAN")), CPAP, case)
    assert items(r)["C4"]["value"] == "<5" and items(r)["C4"]["truth"] is False and C.result_ok(r, CPAP, case)


# ------------------------------------------------------------------ the measure readers are the contract's own


@pytest.mark.parametrize("field,value", [("units", ["events per hour", "channels"]), ("now", False), ("exclude", []),
                                         ("before", ["ahi", "rei"]), ("valid", [0, 500]), ("measure", "BMI")])
def test_a_plan_cannot_change_how_a_measure_is_read(field, value):
    refused(with_crit("NCD-240.4-v3", "C4", **{field: value}), "reader's own")


def test_a_channel_count_cannot_be_registered_as_an_ahi():
    raw = policy_raw("NCD-240.4-v3")
    raw["criteria"].append({"id": "C9", "kind": "NUMBER", "ask": "The AHI.", "op": ">=", "threshold": 3, "reader": "ahi",
                            "policy_quote": "measures at least 3 channels"})
    raw["logic"]["all"].append("C9")
    refused(raw)


def test_an_unknown_reader_is_refused():
    refused(with_crit("NCD-240.4-v3", "C4", reader="channels"), "reader is one of")


# ------------------------------------------------------------------ registration words (S1, S2, S3, S6)


CPAP_BANDS = "AHI or RDI greater than or equal to 5 events and less than or equal to 14 events per hour"


@pytest.mark.parametrize("logic,ok", [
    ({"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": ["C5", "C6", "C7"]}]}]}, True),
    ({"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": [{"any": ["C5", "C6"]}, "C7"]}]}]}, False),
])
def test_an_or_inside_the_measure_name_does_not_join_two_bounds(logic, ok):
    raw = policy_raw("NCD-240.4-v3")
    raw["id"] = "cpap-join-test"
    raw["logic"] = logic
    if ok:
        C.normalise_policy(raw)
    else:
        refused(raw)


def test_two_measures_joined_by_and_after_an_or_more():
    raw = policy_raw("NCD-240.4-v3")
    raw["id"] = "cpap-and-test"
    raw["text"] = raw["text"].replace("AHI or RDI greater than or equal to 15 events per hour, or",
                                      "an AHI of 15 or more, and an RDI of 30 or more, or")
    c4 = next(c for c in raw["criteria"] if c["id"] == "C4")
    c4["policy_quote"] = "an AHI of 15 or more, and an RDI of 30 or more"
    raw["criteria"].append(dict(c4, id="C9", threshold=30))
    raw["logic"] = {"all": ["C1", "C2", "C3", "C8", {"any": [{"all": ["C4", "C9"]}, {"all": ["C5", "C6", "C7"]}]}]}
    C.normalise_policy(raw)
    raw["logic"] = {"all": ["C1", "C2", "C3", "C8", {"any": [{"any": ["C4", "C9"]}, {"all": ["C5", "C6", "C7"]}]}]}
    refused(raw)


@pytest.mark.parametrize("words", [
    "A body-mass index ≥ 50 contraindicates surgery", "A body-mass index ≥ 50 precludes surgery",
    "A body-mass index ≥ 50 is considered investigational", "Payment is withheld at a body-mass index ≥ 50",
    "A body-mass index ≥ 50 was dropped as a requirement", "A body-mass index ≥ 50 is waived",
    "A body-mass index ≥ 50 is optional", "A body-mass index ≥ 50 was once required",
    "Originally a body-mass index ≥ 50 was required", "A body-mass index ≥ 50 suffices",
    "A body-mass index ≥ 50 bars coverage", "Claims for a body-mass index ≥ 50 will be refused",
    "Surgery at a body-mass index ≥ 50 is prohibited", "Surgery at a body-mass index ≥ 50 is out of scope",
    "Surgery at a body-mass index ≥ 50 is unproven", "Avoid surgery at a body-mass index ≥ 50",
    "The old rule required a body-mass index ≥ 50", "A body-mass index ≥ 50 has been removed",
    "A body-mass index ≥ 50 may be considered", "A body-mass index ≥ 50 is irrelevant",
])
def test_exclusion_and_retired_bounds_are_not_registered(words):
    raw = bari(extra=("gastric bypass", "gastric bypass. " + words + "."))
    raw["criteria"].append({"id": "C4", "kind": "NUMBER", "ask": "BMI.", "op": ">=", "threshold": 50, "reader": "bmi",
                            "policy_quote": words})
    raw["logic"] = {"all": ["C1", "C2", "C3", "C4"]}
    refused(raw)


def test_an_any_branch_cannot_borrow_another_phrases_or():
    raw = policy_raw("NCD-210.14-v3")
    raw["id"] = "lung-borrow-test"
    next(c for c in raw["criteria"] if c["id"] == "C3")["policy_quote"] = "symptoms of lung cancer"
    raw["logic"] = {"all": ["C1", {"any": ["C2", "C3"]}, "C4", {"any": ["C5", "C6"]}, "C7", "C8"]}
    refused(raw, "ANY joins only")
    raw["logic"] = {"all": [{"any": [{"all": ["C1", "C2"]}, "C3"]}, "C4", {"any": ["C5", "C6"]}, "C7", "C8"]}
    refused(raw, "ANY joins only")


@pytest.mark.parametrize("words", ["at least 35, inverted", "more than 35, reversed", "more than 35 (cap)",
                                   "at least 35 (upper limit)", "at least 35 or beneath", "under 35 or bigger"])
def test_a_bound_with_a_contradicting_trailer_is_not_read(words):
    sentence = "who have a body-mass index " + words + ", have"
    op = "<" if words.startswith("under") else (">" if words.startswith("more") else ">=")
    refused(bari(sentence, quote="body-mass index " + words.split(",")[0], op=op))


def test_the_real_policies_still_register():
    for pid in ("NCD-210.14-v2", "NCD-240.4-v2", "NCD-100.1-v2", "NCD-210.14-v3", "NCD-240.4-v3"):
        C.normalise_policy(policy_raw(pid))
