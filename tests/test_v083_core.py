"""v0.8 core: typed values checked against the note, exact arithmetic, fixed answers and the verdict."""
import json
from fractions import Fraction

import pytest

from tests.common_v083 import BARI, CPAP, LUNG, ROOT, SAMPLES, C, answer, f, judge, policy_of, sample


def test_library_matches_its_json_and_quotes_its_words():
    lib = json.loads((ROOT / "policies" / "library-v08.json").read_text())
    assert C.LIBRARY == lib
    for pid, p in C.LIBRARY.items():
        ids = [c["id"] for c in p["criteria"]]
        assert len(ids) == len(set(ids))
        for c in p["criteria"]:
            assert c["policy_quote"] in p["text"], (pid, c["id"])
            if c["kind"] == "MEASURE":
                assert all(k in p["fields"] for k in C.MEASURE_FIELDS[c["measure"]])
        got = []
        C.evaluate(p["logic"], {i: True for i in ids})   # every id in the logic is a criterion
        for c in ids:
            got.append(c in json.dumps(p["logic"]))
        assert all(got), pid


@pytest.mark.parametrize("sid", sorted(SAMPLES))
def test_every_sample_gets_its_expected_verdict_when_the_model_says_yes(sid):
    s = SAMPLES[sid]
    p = policy_of(sid)
    facts = {}
    if sid == "dev-lung-06":
        facts = {"C5": {"answer": "YES", "quote": "currently smokes"}}
    elif sid.startswith("dev-lung"):
        facts = {"C5": {"answer": "NO", "quote": "quit in 2016"}}
    elif s["expected"] == "MISSING_INFO":   # v0.8.1: these notes never write the fact, so the model says so
        facts = {c: "NOT_DOCUMENTED" for c in s["expected_reasons"]}
    r, _c = judge(p, sample(sid), facts=facts)
    assert r["verdict"] == s["expected"], (sid, r["verdict"], r["reasons"], r["items"])
    assert r["reasons"] == s.get("expected_reasons", r["reasons"])


def test_a_long_verbatim_fact_passage_is_still_evidence():
    """v0.8.1: the live check of v0.8.0 split on a 500-character passage (unknown for one model, known for another)."""
    s = sample("dev-lung-01")
    para = [ln for ln in s["note"].split("\n") if len(ln) > 400]
    assert para, "the lung sample has a long paragraph"
    long_q = para[0][:1400]
    r, _c = judge(LUNG, s, facts={"C5": {"answer": "NO", "quote": "quit in 2016"}, "C8": {"answer": "YES", "quote": long_q}})
    c8 = [i for i in r["items"] if i["id"] == "C8"][0]
    assert c8["truth"] is True and c8["evidence"], c8
    assert r["verdict"] == "COVERED"
    # a passage that is not the note's own words is still refused, however long
    r, _c = judge(LUNG, s, facts={"C5": {"answer": "NO", "quote": "quit in 2016"}, "C8": {"answer": "YES", "quote": long_q + " and more"}})
    assert [i for i in r["items"] if i["id"] == "C8"][0]["code"] == "Q_UNVERIFIED"
    # and the typed values' own passages keep the 400-character limit
    assert C.MAX_QUOTE == 400 and C.MAX_FACT_QUOTE == 1500


def test_bmi_is_computed_exactly_on_the_threshold():
    r, _ = judge(BARI, sample("dev-bari-04"))
    c1 = next(i for i in r["items"] if i["id"] == "C1")
    assert c1["truth"] is True and c1["value"] == "35.0"
    assert Fraction("113.4") / Fraction("1.80") ** 2 == 35


def test_steward_e1_height_and_weight_decide_not_a_stated_bmi():
    note_sw = [("Height 165 cm, weight 116.5 kg, BMI 42.8 kg/m2.", "Height 170 cm, weight 80 kg. BMI 42.8 kg/m2.")]
    raw = sample("dev-bari-06", note_sw, {"height": f("170", "cm", "Height 170 cm"), "weight": f("80", "kg", "weight 80 kg")})
    r, _ = judge(BARI, raw)
    assert r["verdict"] == "MISSING_INFO" and r["reasons"] == ["C1"]     # v0.8.3: the stated 42.8 contradicts: a person
    assert next(i for i in r["items"] if i["id"] == "C1")["code"] == "F_CONFLICT"
    raw = sample("dev-bari-06", [("Height 165 cm, weight 116.5 kg, BMI 42.8 kg/m2.", "Height 170 cm, weight 80 kg.")],
                 {"height": f("170", "cm", "Height 170 cm"), "weight": f("80", "kg", "weight 80 kg")})
    r, _ = judge(BARI, raw)
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C1"])


def test_a_stated_bmi_cannot_be_typed_as_a_weight():
    with pytest.raises(ValueError, match="followed by its unit"):
        C.normalise_case(sample("dev-bari-06", fields={"weight": f("42.8", "kg", "BMI 42.8 kg/m2")}), BARI)


@pytest.mark.parametrize("quote,value,unit", [
    ("weight 116.5 kg", "116.5", "lb"),            # wrong unit
    ("weight 116.5 kg", "116", "kg"),              # not the number written
    ("weight 116.5 kg", "16.5", "kg"),             # part of a number
    ("Height 165 cm", "165", "in"),
])
def test_typed_value_must_stand_in_its_passage_exactly(quote, value, unit):
    name = "weight" if "weight" in quote else "height"
    with pytest.raises(ValueError):
        C.normalise_case(sample("dev-bari-06", fields={name: f(value, unit, quote)}), BARI)


@pytest.mark.parametrize("swap", ["weight about 116.5 kg", "weight < 116.5 kg", "weight ~116.5 kg", "weight up to 116.5 kg",
                                  "weight 110-116.5 kg", "weight approximately 116.5 kg", "weight estimated 116.5 kg"])
def test_a_bound_or_estimate_before_the_number_is_refused(swap):
    raw = sample("dev-bari-06", [("weight 116.5 kg", swap)], {"weight": f("116.5", "kg", swap)})
    with pytest.raises(ValueError, match="no sign, bound or estimate"):
        C.normalise_case(raw, BARI)


def test_quote_must_be_the_notes_own_words():
    with pytest.raises(ValueError, match="note's own words"):
        C.normalise_case(sample("dev-bari-06", fields={"weight": f("116.5", "kg", "weight 116.5 kgs")}), BARI)


def test_a_second_weight_in_the_note_sends_the_case_to_a_person():
    raw = sample("dev-bari-06", [("weight 116.5 kg,", "weight 116.5 kg (120 kg at program entry),")])
    r, _ = judge(BARI, raw)
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C1"])
    assert r["values"]["weight"]["code"] == "F_CONFLICT"


def test_same_weight_in_two_units_is_not_a_conflict():
    raw = sample("dev-bari-06", [("weight 116.5 kg,", "weight 116.5 kg (256.8 lb),")])
    r, _ = judge(BARI, raw)
    assert r["verdict"] == "COVERED"


def test_a_value_counts_only_on_yes():
    for ans, code in (("NO", "F_NO"), ("UNCLEAR", "F_UNCLEAR")):
        r, _ = judge(BARI, sample("dev-bari-06"), values={"weight": ans})
        assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C1"])
        assert next(i for i in r["items"] if i["id"] == "C1")["code"] == code


def test_missing_value_is_missing_info():
    r, _ = judge(BARI, sample("dev-bari-06", drop=("height",)))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C1"])


def test_ahi_from_events_and_hours_and_the_two_hour_rule():
    raw = sample("dev-cpap-01", [("126 apneas and hypopneas in 7.0 hours of sleep", "40 apneas and hypopneas in 90 minutes of sleep"), ("AHI 18 events per hour: ", "")],
                 {"index_events": f("40", "events", "40 apneas and hypopneas"), "index_hours": f("90", "minutes", "90 minutes of sleep")})
    r, _ = judge(CPAP, raw)
    c4 = next(i for i in r["items"] if i["id"] == "C4")
    assert c4["value"] == "20.0" and c4["truth"] is True     # 40 events over less than 2 hours count as 40 / 2, not 40 / 1.5
    assert r["verdict"] == "COVERED"


def test_ahi_between_14_and_15_goes_to_a_person_not_a_denial():
    # with symptoms, 102 events in 7 hours (14.57 per hour) is in neither band of the words: a person decides
    raw = sample("dev-cpap-01", [("126 apneas", "102 apneas"), ("AHI 18 events", "AHI 14.6 events")], {"index_events": f("102", "events", "102 apneas and hypopneas")})
    r, _ = judge(CPAP, raw)
    assert next(i for i in r["items"] if i["id"] == "C6")["code"] == "N_GAP"
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"])
    # without symptoms neither band can be met, whatever the gap: not covered
    raw = sample("dev-cpap-01", [("126 apneas", "102 apneas"), ("AHI 18 events", "AHI 14.6 events"), ("He has excessive daytime sleepiness (Epworth score 15).", "He denies daytime sleepiness.")],
                 {"index_events": f("102", "events", "102 apneas and hypopneas")})
    r, _ = judge(CPAP, raw, facts={"C7": {"answer": "NO", "quote": "He denies daytime sleepiness"}})
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C4", "C7"])


def test_a_rate_per_hour_cannot_be_typed_as_a_count():
    raw = sample("dev-cpap-01", fields={"index_events": f("18", "events", "AHI 18 events per hour")})
    with pytest.raises(ValueError, match="followed by its unit"):
        C.normalise_case(raw, CPAP)


def test_pack_years_from_cigarettes_and_years():
    r, _ = judge(LUNG, sample("dev-lung-06"), facts={"C5": {"answer": "YES", "quote": "currently smokes"}})
    c4 = next(i for i in r["items"] if i["id"] == "C4")
    assert c4["value"] == "30.0" and c4["truth"] is True


def test_packs_per_week_cannot_be_typed_as_per_day():
    raw = sample("dev-lung-01", [("1 pack per day for 30 years", "1 pack per week for 30 years")],
                 {"smoking_amount": f("1", "packs_per_day", "He smoked 1 pack per week for 30 years"),
                  "smoking_years": f("30", "years", "He smoked 1 pack per week for 30 years")})
    with pytest.raises(ValueError, match="smoking_amount"):
        C.normalise_case(raw, LUNG)


def test_years_since_quit_uncertainty_and_the_month():
    base = sample("dev-lung-01", [("quit in 2016", "quit in 2011")], {"quit_year": f("2011", "year", "quit in 2011")})
    r, _ = judge(LUNG, base, facts={"C5": {"answer": "NO", "quote": "Former smoker"}})
    assert next(i for i in r["items"] if i["id"] == "C6")["code"] == "N_BETWEEN"     # 2026 - 2011 = 15: month needed
    with_month = sample("dev-lung-01", [("quit in 2016", "quit in December 2011")],
                        {"quit_year": f("2011", "year", "quit in December 2011"), "quit_month": f("12", "month", "quit in December 2011")})
    r, _ = judge(LUNG, with_month, facts={"C5": {"answer": "NO", "quote": "Former smoker"}})
    c6 = next(i for i in r["items"] if i["id"] == "C6")
    assert c6["truth"] is True    # December 2011 to October 2026: 178 months +/- 1 < 180
    early = sample("dev-lung-01", [("quit in 2016", "quit in March 2011")],
                   {"quit_year": f("2011", "year", "quit in March 2011"), "quit_month": f("3", "month", "quit in March 2011")})
    r, _ = judge(LUNG, early, facts={"C5": {"answer": "NO", "quote": "Former smoker"}})
    assert next(i for i in r["items"] if i["id"] == "C6")["truth"] is False   # 187 months


def test_month_must_be_written_before_the_year():
    raw = sample("dev-lung-01", fields={"quit_month": f("3", "month", "quit in 2016")})
    with pytest.raises(ValueError, match="quit_month"):
        C.normalise_case(raw, LUNG)


@pytest.mark.parametrize("swap", ["53 months old", "age 53 months", "53-week-old"])
def test_age_in_months_or_weeks_is_refused(swap):
    raw = sample("dev-lung-01", [("53-year-old male", swap + " male")], {"age": f("53", "years", swap)})
    with pytest.raises(ValueError, match="age"):
        C.normalise_case(raw, LUNG)


def test_a_second_age_in_the_note_goes_to_a_person():
    raw = sample("dev-lung-01", [("53-year-old male", "53-year-old male (spirometry: lungs of a 67-year-old)")])
    r, _ = judge(LUNG, raw, facts={"C5": {"answer": "NO", "quote": "Former smoker"}})
    assert r["verdict"] == "MISSING_INFO" and r["values"]["age"]["code"] == "F_CONFLICT"


def test_fact_answers_and_their_passages():
    r, c = judge(BARI, sample("dev-bari-06"), facts={"C2": {"answer": "YES", "quote": "not in the note at all"}})
    c2 = next(i for i in r["items"] if i["id"] == "C2")
    assert (c2["truth"], c2["code"]) == (None, "Q_UNVERIFIED")
    r, c = judge(BARI, sample("dev-bari-06"), facts={"C3": {"answer": "NO", "quote": "regained the weight"}})
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C3"])
    c3 = next(i for i in r["items"] if i["id"] == "C3")
    assert c3["evidence"].startswith("history: completed a 6-month")     # the whole sentence is stored
    r, c = judge(BARI, sample("dev-bari-06"), facts={"C2": "NOT_DOCUMENTED"})
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C2"])


def test_service_no_goes_to_a_person_and_unknown_service_is_not_covered():
    r, _ = judge(BARI, sample("dev-bari-06"), service="NO")
    assert r["verdict"] == "MISSING_INFO" and "S0" in r["reasons"]
    raw = sample("dev-bari-06")
    raw["service"] = "GASTRIC_BALLOON"
    r, _ = judge(BARI, raw)
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["SERVICE"])


@pytest.mark.parametrize("raw", ["not json", json.dumps({"values": {}, "facts": {}, "service": "YES"}),
                                 json.dumps({"values": {"height": "MAYBE", "weight": "YES"}, "facts": {}, "service": "YES"}),
                                 json.dumps({"values": {"height": "YES", "weight": "YES"}, "facts": {"C2": {"answer": "TRUE"}}, "service": "YES"})])
def test_malformed_answers_cannot_judge(raw):
    c = C.normalise_case(sample("dev-bari-06"), BARI)
    assert C.judge_raw(raw, BARI, c)["verdict"] == "CANNOT_JUDGE"


def test_result_ok_reruns_the_leaders_answers():
    r, c = judge(BARI, sample("dev-bari-06"))
    assert C.result_ok(r, BARI, c)
    forged = json.loads(json.dumps(r))
    forged["verdict"] = "NOT_COVERED"
    assert not C.result_ok(forged, BARI, c)
    forged = json.loads(json.dumps(r))
    forged["answers"]["values"]["weight"] = "NO"
    assert not C.result_ok(forged, BARI, c)


def test_agreement_is_on_every_truth_not_on_passages():
    r1, c = judge(BARI, sample("dev-bari-06"))
    r2 = C.judge_raw(json.dumps(answer(BARI, c, facts={"C2": {"answer": "YES", "quote": "obstructive sleep apnea on CPAP"}})), BARI, c)
    assert C.agree(r1, r2)
    r3 = C.judge_raw(json.dumps(answer(BARI, c, values={"weight": "UNCLEAR"})), BARI, c)
    assert not C.agree(r1, r3)


def test_prompt_shows_typed_values_and_passages_but_no_threshold():
    c = C.normalise_case(sample("dev-bari-06"), BARI)
    p = C.build_prompt(BARI, c)
    assert "weight: 116.5 kg" in p and "<passage>weight 116.5 kg</passage>" in p
    assert "35" not in p.split("<note>")[0]


def test_unknown_policy_and_foreign_fields_are_refused():
    with pytest.raises(ValueError, match="policy"):
        C.get_policy("NCD-100.1-v2")
    with pytest.raises(ValueError, match="fields"):
        C.normalise_case(sample("dev-bari-06", fields={"age": f("53", "years", "x")}), BARI)


def test_an_impossible_smoking_history_goes_to_a_person():
    """v0.8.2: the v0.8.0 sample dev-lung-03 said a 50-year-old who quit in 2016 smoked for 40 years."""
    s = sample("dev-lung-03", swaps=[("1 pack per day for 22 years", "1 pack per day for 40 years")],
               fields={"smoking_amount": {"value": "1", "unit": "packs_per_day", "quote": "1 pack per day for 40 years"},
                       "smoking_years": {"value": "40", "unit": "years", "quote": "1 pack per day for 40 years"}})
    r, c = judge(LUNG, s, facts={"C5": {"answer": "NO", "quote": "quit in 2016"}})
    c4 = [i for i in r["items"] if i["id"] == "C4"][0]
    assert c4["truth"] is None and c4["code"] == "F_CONFLICT", c4
    assert r["verdict"] == "MISSING_INFO" and "C4" in r["reasons"]
    # the corrected sample (22 years, started at 18) is fine, and so is a history that only just fits
    r, _c = judge(LUNG, sample("dev-lung-03"), facts={"C5": {"answer": "NO", "quote": "quit in 2016"}})
    assert r["verdict"] == "COVERED"
    ok = sample("dev-lung-03", swaps=[("1 pack per day for 22 years", "1 pack per day for 33 years")],
                fields={"smoking_amount": {"value": "1", "unit": "packs_per_day", "quote": "1 pack per day for 33 years"},
                        "smoking_years": {"value": "33", "unit": "years", "quote": "1 pack per day for 33 years"}})
    r, _c = judge(LUNG, ok, facts={"C5": {"answer": "NO", "quote": "quit in 2016"}})
    assert r["verdict"] == "COVERED", r["items"]   # 50 + 1 - 9 - 33 = 9, at least 8
