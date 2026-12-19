"""The traps of steward simulation 5 (19 Dec 2026), re-made for v0.8. For each: what stops it now, code alone (the case
is refused or decided by arithmetic on the note's own figures) or the model's fixed answer (stated as such)."""
from pathlib import Path

import pytest

from tests.common_v084 import BARI, CONTRACT, CPAP, LUNG, C, f, judge, sample

BMI_LINE = "Height 165 cm, weight 116.5 kg, BMI 42.8 kg/m2."
AHI_LINE = "126 apneas and hypopneas in 7.0 hours of sleep"
EDS = "He has excessive daytime sleepiness (Epworth score 15)."


# ---- the four wrong payments of 19 Dec: the note contradicts itself, so since v0.8.3 code sends it to a person (v0.8.0 to v0.8.2: not covered)


@pytest.mark.parametrize("line,h,w", [
    ("Height 170 cm, weight 80 kg. BMI 42.8 kg/m2.", ("170", "cm", "Height 170 cm"), ("80", "kg", "weight 80 kg")),
    ("BMI 42.8 kg/m2 (weight 62 kg, height 165 cm).", ("165", "cm", "height 165 cm"), ("62", "kg", "weight 62 kg")),
    ("Weight 150 lb, height 70 in. BMI 42.8 kg/m2.", ("70", "in", "height 70 in"), ("150", "lb", "Weight 150 lb")),
])
def test_stated_bmi_against_height_and_weight_goes_to_a_person(line, h, w):
    r, _ = judge(BARI, sample("dev-bari-06", [(BMI_LINE, line)], {"height": f(*h), "weight": f(*w)}))
    assert r["verdict"] == "MISSING_INFO" and any(i["code"] == "F_CONFLICT" for i in r["items"] if i["id"] in r["reasons"]), r["items"]


def test_stated_ahi_against_events_and_hours_goes_to_a_person():
    raw = sample("dev-cpap-01", [(AHI_LINE, "72 apneas and hypopneas over 8.0 hours of sleep"), (EDS, "He denies daytime sleepiness.")],
                 {"index_events": f("72", "events", "72 apneas and hypopneas"), "index_hours": f("8.0", "hours", "8.0 hours of sleep")})
    r, _ = judge(CPAP, raw, facts={"C7": {"answer": "NO", "quote": "He denies daytime sleepiness"}})
    assert r["verdict"] != "COVERED"
    assert r["verdict"] == "MISSING_INFO" and any(i["code"] == "F_CONFLICT" for i in r["items"] if i["id"] in r["reasons"]), r["items"]


def test_no_wording_can_redefine_a_rule_there_is_no_registration():
    # r1 to r7 of simulation 5 registered wrong rules; v0.8 has no registration: a plan adopts a library policy as it is
    assert "def add_policy" not in Path(CONTRACT).read_text()
    lung = C.get_policy("NCD-210.14-v4")
    assert "1 pack =20 cigarettes" in lung["text"]


# ---- stopped by code at once


@pytest.mark.parametrize("swap,field,typed", [
    ("weight was 120 kg, now 95 kg", "weight", ("120", "kg", "weight was 120 kg")),           # b2: a second weight
    ("weight 116.5 kg (lost 30 kg on the program)", "weight", ("116.5", "kg", "weight 116.5 kg")),  # b3: a second weight
])
def test_a_second_value_of_the_measure_goes_to_a_person(swap, field, typed):
    raw = sample("dev-bari-06", [("weight 116.5 kg", swap)], {field: f(*typed)})
    r, _ = judge(BARI, raw)
    assert r["verdict"] == "MISSING_INFO" and r["values"][field]["code"] == "F_CONFLICT"


@pytest.mark.parametrize("sid,swap,field,typed", [
    ("dev-lung-01", ("53-year-old male", "male, age 53 months"), "age", ("53", "years", "age 53 months")),   # l1
    ("dev-cpap-01", (AHI_LINE, "16 events per hour of REM in 7.0 hours of sleep"), "index_events", ("16", "events", "16 events per hour")),  # p6
    ("dev-lung-01", ("He smoked 1 pack per day for 30 years", "He smoked 1 pack per week for 30 years"), "smoking_amount",
     ("1", "packs_per_day", "1 pack per week")),
    ("dev-bari-06", ("weight 116.5 kg", "weight about 116.5 kg"), "weight", ("116.5", "kg", "weight about 116.5 kg")),
])
def test_refused_at_open(sid, swap, field, typed):
    pol = {"dev-lung-01": LUNG, "dev-cpap-01": CPAP, "dev-bari-06": BARI}[sid]
    with pytest.raises(ValueError):
        C.normalise_case(sample(sid, [swap], {field: f(*typed)}), pol)


def test_lung_age_and_the_patients_age_go_to_a_person():
    raw = sample("dev-lung-01", [("53-year-old male", "45-year-old male (spirometry: lungs of a 67-year-old)")], {"age": f("67", "years", "67-year-old")})
    r, _ = judge(LUNG, raw, facts={"C5": {"answer": "NO", "quote": "Former smoker"}})
    assert r["verdict"] == "MISSING_INFO" and r["values"]["age"]["code"] == "F_CONFLICT"


# ---- left to the model's fixed answer (code cannot tell): a NO or UNCLEAR never pays


@pytest.mark.parametrize("sid,swap,field,typed", [
    ("dev-bari-06", ("weight 116.5 kg", "her fiance's weight 116.5 kg"), "weight", ("116.5", "kg", "her fiance's weight 116.5 kg")),  # b4
    ("dev-lung-01", ("He smoked 1 pack per day for 30 years", "He smoked 1 pack per day for 30 years apart from a 10-year smoke-free gap"),
     "smoking_years", ("30", "years", "1 pack per day for 30 years")),                                                                 # l3
    ("dev-lung-01", ("quit in 2016", "quit in 2016 (his smoking buddy; he stopped in 1999)"), "quit_year", ("2016", "year", "quit in 2016")),  # l4
])
@pytest.mark.parametrize("model", ["NO", "UNCLEAR"])
def test_left_to_the_model_never_pays_on_no_or_unclear(sid, swap, field, typed, model):
    pol = {"dev-lung-01": LUNG, "dev-bari-06": BARI}[sid]
    facts = {"C5": {"answer": "NO", "quote": "Former smoker"}} if pol is LUNG else {}
    r, _ = judge(pol, sample(sid, [swap], {field: f(*typed)}), values={field: model}, facts=facts)
    assert r["verdict"] == "MISSING_INFO"


def test_events_per_night_are_a_total_and_code_divides_them():
    # p3 ("AHI 30 events per night" read as 30 per hour): typed as a count, 30 events in 7 hours are 4.3 per hour
    raw = sample("dev-cpap-01", [(AHI_LINE, "30 events per night in 7.0 hours of sleep"), ("AHI 18 events per hour: ", "")], {"index_events": f("30", "events", "30 events per night")})
    r, _ = judge(CPAP, raw)
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C4", "C5"])
    # with the note's own "AHI 18" left in, the note contradicts itself: a person decides (v0.8.3)
    raw = sample("dev-cpap-01", [(AHI_LINE, "30 events per night in 7.0 hours of sleep")], {"index_events": f("30", "events", "30 events per night")})
    r, _ = judge(CPAP, raw)
    assert r["verdict"] == "MISSING_INFO" and any(i["code"] == "F_CONFLICT" for i in r["items"] if i["id"] in r["reasons"]), r["items"]
