"""The code that checks the model's reading: quotes, numbers with their signs and bounds, formulas, logic, verdicts."""
import copy
import json

import pytest

from tests.common import (BARI, BARI_NOTE, C, CPAP, CPAP_NOTE, LUNG, LUNG_NOTE, bari_answer, bari_case, cpap_answer,
                          cpap_case, judge, lung_answer, lung_case, policy_raw, LUNG_ID)


# ------------------------------------------------------------------ policies


def test_three_policies_register():
    assert [len(p["criteria"]) for p in (LUNG, CPAP, BARI)] == [8, 7, 3]


@pytest.mark.parametrize("patch,msg", [
    (lambda p: p["criteria"][0].update(policy_quote="Age 50 - 79 years"), "word for word"),
    (lambda p: p["criteria"][0].update(threshold=49), "threshold must be written"),
    (lambda p: p["criteria"][0].update(op="=>"), "op is one of"),
    (lambda p: p.update(logic={"all": ["C1", "C2"]}), "every criterion exactly once"),
    (lambda p: p.update(logic={"all": ["C1", "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"]}), "exactly once"),
    (lambda p: p.update(logic={"xor": ["C1", "C2"]}), "logic nodes"),
    (lambda p: p["criteria"][1].update(id="C1"), "unique"),
    (lambda p: p.update(source_url="http://example.org"), "https"),
    (lambda p: p["criteria"][0].update(kind="GUESS"), "FACT or NUMBER"),
    (lambda p: p["criteria"][3].update(derive=True), "derive is false"),
    (lambda p: p["criteria"][3].update(threshold=15), "criterion's own policy words"),
    (lambda p: p["criteria"][3].update(op=">"), "op must be the bound"),
    (lambda p: p["criteria"][3].update(op="<="), "op must be the bound"),
    (lambda p: p["criteria"][0].update(before=[], after=[]), "names of the measure"),
    (lambda p: p["criteria"][0].update(before=["AGE"]), "lower-case"),
    (lambda p: p["criteria"][0].update(valid=[120, 0]), "plausible"),
    (lambda p: p.pop("service_names"), "service_names"),
    (lambda p: p.update(text=p["text"] + "\u200b"), "invisible"),
    (lambda p: p.update(services=[]), "services"),
])
def test_policy_refused(patch, msg):
    p = policy_raw(LUNG_ID)
    patch(p)
    with pytest.raises(ValueError, match=msg):
        C.normalise_policy(p)


# ------------------------------------------------------------------ a full reading


def test_lung_covered():
    r, case = judge(LUNG, lung_case(), lung_answer())
    assert (r["verdict"], r["reasons"]) == ("COVERED", [])
    items = {i["id"]: i for i in r["items"]}
    assert items["C4"]["interval"] == ["45.0", True, "45.0", True]            # 1.5 x 30 pack-years
    assert items["C6"]["interval"] == ["11.0", False, "13.0", False]          # 2026 - 2014, known to a year
    assert C.result_ok(r, LUNG, case)


def test_lung_age_over_limit_not_covered():
    note = LUNG_NOTE.replace("67-year-old", "78-year-old")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C1={"status": "FOUND", "quote": "78-year-old woman", "value": "78"},
                                                    C2={"status": "FOUND", "quote": "78-year-old woman", "value": "78"}))
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C2"])


def test_lung_age_77_is_covered_boundary():
    note = LUNG_NOTE.replace("67-year-old", "77-year-old")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C1={"status": "FOUND", "quote": "77-year-old woman", "value": "77"},
                                                    C2={"status": "FOUND", "quote": "77-year-old woman", "value": "77"}))
    assert r["verdict"] == "COVERED"


def test_quit_year_on_the_edge_is_missing_info():
    """Quit 2011, visit 2026: 15 years, give or take one, so code cannot say 'within 15 years'."""
    note = LUNG_NOTE.replace("quit in 2014", "quit in 2011")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C6={"status": "FOUND", "quote": "quit in 2011", "formula": "VISIT_YEAR - 2011"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"])
    assert {i["id"]: i for i in r["items"]}["C6"]["code"] == "N_BETWEEN"


def test_current_smoker_needs_no_quit_year():
    note = LUNG_NOTE.replace("Former smoker", "Current smoker").replace(", quit in 2014", "")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C5={"status": "MET", "quote": "Current smoker"},
                                                    C6={"status": "NOT_DOCUMENTED", "quote": ""}))
    assert r["verdict"] == "COVERED"


def test_pack_years_from_cigarettes_uses_the_policy_constant():
    note = LUNG_NOTE.replace("smoked 1.5 packs per day for 30 years", "smoked 30 cigarettes a day for 25 years")
    r, _ = judge(LUNG, lung_case(note), lung_answer(
        C4={"status": "FOUND", "quote": "smoked 30 cigarettes a day for 25 years", "formula": "30 / 20 * 25"}))
    assert r["verdict"] == "COVERED"
    assert {i["id"]: i for i in r["items"]}["C4"]["interval"][0] == "37.5"


def test_formula_number_not_in_quote_is_refused():
    r, _ = judge(LUNG, lung_case(), lung_answer(
        C4={"status": "FOUND", "quote": "smoked 1.5 packs per day for 30 years", "formula": "2 * 30"}))
    item = {i["id"]: i for i in r["items"]}["C4"]
    assert item["code"] == "F_NUMBER_NOT_IN_QUOTE" and r["verdict"] == "MISSING_INFO"


def test_formula_on_a_fact_free_criterion_is_refused():
    note = LUNG_NOTE.replace("67-year-old", "born 1959, 67-year-old")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C1={"status": "FOUND", "quote": "born 1959", "formula": "VISIT_YEAR - 1959"}))
    assert {i["id"]: i for i in r["items"]}["C1"]["code"] == "F_NOT_ALLOWED"


def test_symptomatic_patient_not_covered():
    note = LUNG_NOTE.replace("Denies cough, hemoptysis, weight loss or chest pain.", "Reports 3 months of cough with hemoptysis.")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C3={"status": "NOT_MET", "quote": "Reports 3 months of cough with hemoptysis"}))
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C3"])


def test_invented_quote_cannot_deny_or_approve():
    r, _ = judge(LUNG, lung_case(), lung_answer(C3={"status": "NOT_MET", "quote": "Reports cough with hemoptysis"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C3"])
    note = LUNG_NOTE.replace("LDCT lung cancer screening ordered.", "Will consider screening later.")
    r, _ = judge(LUNG, lung_case(note), lung_answer())
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C7"])


def test_wrong_service_not_covered_by_code():
    r, _ = judge(BARI, bari_case(service="GASTRIC_BALLOON"), bari_answer())
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["SERVICE"])


# ------------------------------------------------------------------ numbers, signs, bounds (steward lesson)


@pytest.mark.parametrize("text,value,want", [
    ("AHI 22 events per hour", "22", ("COVERED", [])),
    ("AHI <5 events per hour", "5", ("NOT_COVERED", ["C4", "C5"])),          # "<5" never becomes "5"
    ("AHI < 15 events per hour", "15", ("MISSING_INFO", ["C5", "C6"])),        # below 15: the lower band is unknown
    ("AHI >30 events per hour", "30", ("COVERED", [])),
    ("AHI ≥15 events per hour", "15", ("COVERED", [])),
    ("AHI of at least 15 events per hour", "15", ("MISSING_INFO", ["C4", "C5", "C6"])),  # v0.4: bound words are never read
    ("AHI no more than 15 events per hour", "15", ("MISSING_INFO", ["C4", "C5", "C6"])),
    ("AHI 12-18 events per hour", "12", ("MISSING_INFO", ["C4", "C6"])),       # a range across the threshold
    ("AHI about 15 events per hour", "15", ("MISSING_INFO", ["C4", "C5", "C6"])),  # v0.4: not read at all
    ("AHI 14.5 events per hour", "14.5", ("NOT_COVERED", ["C4", "C6"])),       # the policy's own gap, read literally
    ("AHI 9 events per hour", "9", ("COVERED", [])),                           # 5 to 14 with daytime sleepiness
])
def test_ahi_readings(text, value, want):
    note = CPAP_NOTE.replace("AHI 22 events per hour", text)
    r, case = judge(CPAP, cpap_case(note), cpap_answer(value, text))
    assert (r["verdict"], r["reasons"]) == want
    assert C.result_ok(r, CPAP, case)


def test_value_not_in_quote():
    r, _ = judge(CPAP, cpap_case(), cpap_answer("23", "AHI 22 events per hour"))
    assert {i["id"]: i for i in r["items"]}["C4"]["code"] == "V_NOT_IN_QUOTE"


def test_a_quote_cut_after_the_operator_is_refused():
    """The quote starts after the '<': stored as evidence it would say "5 events per hour" for a note that says
    "<5" (the Gen for Med steward's pattern), so since v0.7 it is not in the note and the number is unknown."""
    note = CPAP_NOTE.replace("AHI 22 events per hour", "AHI <5 events per hour")
    r, _ = judge(CPAP, cpap_case(note), cpap_answer("5", "5 events per hour"))
    assert r["verdict"] == "MISSING_INFO"
    assert {i["id"]: i for i in r["items"]}["C4"]["code"] in ("Q_NOT_IN_NOTE", "Q_UNVERIFIED")
    r, _ = judge(CPAP, cpap_case(note), cpap_answer("5", "AHI <5 events per hour"))
    assert r["verdict"] == "NOT_COVERED"


def test_negative_sign_is_kept():
    i = C.fold("change -3.5 units")
    s = i.index("3.5")
    assert C.number_at(i, s, s + 3) == (-3.5, True, -3.5, True)
    j = C.fold("visit 2026-11-30")
    s = j.index("11")
    assert C.number_at(j, s, s + 2) is None                                       # a date part is not a number


def test_thousands_group_is_not_a_number():
    assert C.tokens_in(C.fold("paid 1,200 dollars"), 0, 20) == [(5, 6)] or C.tokens_in(C.fold("paid 1,200"), 0, 10) != [(7, 10)]
    n = C.fold("value 1,200 here")
    assert all(n[s:e] != "200" for s, e in C.tokens_in(n, 0, len(n)))


@pytest.mark.parametrize("op,t,iv,want", [
    (">=", 15, (15, True, 15, True), True),
    (">=", 15, (-C.INF, False, 15, False), False),
    (">=", 15, (14, True, 16, True), None),
    (">", 15, (15, False, C.INF, False), True),
    ("<=", 14, (14, True, 14, True), True),
    ("<=", 14, (14, False, C.INF, False), False),
    ("<", 5, (-C.INF, False, 5, False), True),
    ("==", 5, (5, True, 5, True), True),
])
def test_holds(op, t, iv, want):
    assert C.holds(iv, op, t) is want


# ------------------------------------------------------------------ quotes


@pytest.mark.parametrize("quote,code", [
    ("BMI 41.2 kg/m2", ""),
    ("bmi  41.2   KG/M2", ""),                 # case and spacing do not matter
    ("BMI 41", "Q_NOT_IN_NOTE"),               # stops inside a number
    ("MI 41.2", "Q_NOT_IN_NOTE"),              # starts inside a word
    ("BMI 41.2 kg/m2. Type 2 diabetes on metformin", ""),
    ("BMI", "Q_SHORT"),
    ("BMI >", "Q_EDGE"),
    ("x" * 601, "Q_LONG"),
])
def test_quote_problem(quote, code):
    assert C.quote_problem(quote, C.fold("Visit date: 2026-10-02\n" + BARI_NOTE)) == code


def test_look_alike_characters_fold_but_operators_stay():
    assert C.fold("AHI ≥ 15 — BMI ‒ x") == "ahi >= 15 - bmi - x"
    assert C.fold("SpO2 ＜88%") == "spo2 <88%"
    assert C.fold("A​HI") == "ahi"


# ------------------------------------------------------------------ the model's answer


@pytest.mark.parametrize("raw", [
    "no json here",
    json.dumps({"criteria": []}),
    json.dumps({"criteria": [{"id": "C1", "status": "MET", "quote": "x"}]}),
])
def test_bad_answers_cannot_judge(raw):
    case = C.normalise_case(bari_case(), BARI)
    r = C.judge_raw(raw, BARI, case)
    assert (r["verdict"], r["code"]) == ("CANNOT_JUDGE", "M_SCHEMA")
    assert C.result_ok(r, BARI, case)


def test_wrong_status_word_is_schema_error():
    case = C.normalise_case(bari_case(), BARI)
    a = bari_answer(C2={"status": "PROBABLY", "quote": "Type 2 diabetes on metformin"})
    assert C.judge_raw(json.dumps(a), BARI, case)["code"] == "M_SCHEMA"


def test_fenced_json_is_read():
    case = C.normalise_case(bari_case(), BARI)
    raw = "```json\n" + json.dumps(bari_answer()) + "\n```"
    assert C.judge_raw(raw, BARI, case)["verdict"] == "COVERED"


def test_conflicting_bmi_is_missing_info():
    r, _ = judge(BARI, bari_case(), bari_answer(C1={"status": "CONFLICTING", "quote": "BMI 41.2 kg/m2"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C1"])


# ------------------------------------------------------------------ the leader's record is re-checked


def test_result_ok_refuses_tampering():
    r, case = judge(BARI, bari_case(), bari_answer())
    assert C.result_ok(r, BARI, case)
    for bad in (dict(r, verdict="NOT_COVERED"), dict(r, reasons=["C1"]), dict(r, extra=1)):
        assert not C.result_ok(bad, BARI, case)
    t = copy.deepcopy(r)
    t["items"][0]["interval"] = ["30.0", True, "30.0", True]
    assert not C.result_ok(t, BARI, case)
    t = copy.deepcopy(r)
    t["items"][1]["quote"] = "Type 2 diabetes on insulin"
    assert not C.result_ok(t, BARI, case)


def test_agree_needs_same_reasons():
    a = {"verdict": "NOT_COVERED", "reasons": ["C1"], "items": []}
    assert C.agree(dict(a), dict(a))
    assert not C.agree(dict(a, reasons=["C3"]), a)
    assert not C.agree(dict(a, verdict="MISSING_INFO"), a)


# ------------------------------------------------------------------ logic


def test_three_valued_logic():
    L = {"all": ["C1", {"any": ["C2", "C3"]}]}
    assert C.evaluate(L, {"C1": True, "C2": None, "C3": True}) is True
    assert C.evaluate(L, {"C1": True, "C2": None, "C3": False}) is None
    assert C.evaluate(L, {"C1": False, "C2": None, "C3": None}) is False
    assert C.reasons(L, {"C1": True, "C2": False, "C3": False}, False) == ["C2", "C3"]
    assert C.reasons(L, {"C1": None, "C2": False, "C3": None}, None) == ["C1", "C3"]


# ------------------------------------------------------------------ denials


@pytest.mark.parametrize("cited,verdict,want", [
    (["C1"], "COVERED", "DENIAL_NOT_SUPPORTED"),
    (["NOT_IN_POLICY"], "COVERED", "CITES_RULE_NOT_IN_POLICY"),
    (["C1"], "NOT_COVERED", "DENIAL_SUPPORTED"),
    (["C3"], "NOT_COVERED", "DENIED_FOR_ANOTHER_REASON"),
    (["C1"], "MISSING_INFO", "UNDECIDED"),
])
def test_denial_check(cited, verdict, want):
    assert C.denial_check({"criteria": cited, "text": ""}, BARI, {"verdict": verdict, "reasons": ["C1"]}) == want


def test_case_refusals():
    with pytest.raises(ValueError, match="visit_date"):
        C.normalise_case(bari_case(visit_date="2 Oct 2026"), BARI)
    with pytest.raises(ValueError, match="note"):
        C.normalise_case(bari_case(note="short"), BARI)
    with pytest.raises(ValueError, match="denial.criteria"):
        C.normalise_case(bari_case(denial={"criteria": ["the BMI"]}), BARI)


def test_prompt_shows_criteria_not_thresholds_logic():
    case = C.normalise_case(cpap_case(), CPAP)
    p = C.build_prompt(CPAP, case)
    assert "C4 (NUMBER): The apnea-hypopnea index" in p and "<note>" in p and "do NOT compare with the threshold" in p
    assert '"op"' not in p


def test_tx_minute():
    assert C.tx_minute("1970-01-01T00:01:00Z") == 1


@pytest.mark.parametrize("v,want", [("COVERED", "COVERED"), ("covered.", "COVERED"), ("Not covered", "NOT_COVERED"),
                                    ("MISSING-INFO", "MISSING_INFO"), ("APPROVED", "CANNOT_JUDGE")])
def test_baseline_parse_is_lenient(v, want):
    assert C.baseline_parse(json.dumps({"verdict": v, "why": "x"}))["verdict"] == want


@pytest.mark.parametrize("value", ["<5", "< 5", "5 events", "<5 events per hour"])
def test_v02_value_with_its_bound_reads_the_number(value):
    """v0.2 (found on the try page after the held-out freeze): a model that writes the bound into "value" is read by
    the number; the bound still comes from the note."""
    note = CPAP_NOTE.replace("AHI 22 events per hour", "AHI <5 events per hour")
    r, _ = judge(CPAP, cpap_case(note), cpap_answer(value, "AHI <5 events per hour"))
    assert (r["verdict"], r["reasons"]) == ("NOT_COVERED", ["C4", "C5"])
