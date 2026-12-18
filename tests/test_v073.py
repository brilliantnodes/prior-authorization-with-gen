"""v0.7.3: what the third simulated steward review (18 Dec 2026, on v0.7.2) found. Notes and policy variants are made
up; the CMS texts are public."""
import copy
import json

import pytest

from tests.common import BARI_ID, CPAP_NOTE, C, bari_answer, bari_case, cpap_answer, cpap_case, judge, policy_raw
from tests.test_contract import call, env, open_case, say, setup_plan  # noqa: F401  (env is a fixture)
from tests.test_v07 import bari, refused

CPAP3 = C.normalise_policy(policy_raw("NCD-240.4-v3"))
BARI = C.normalise_policy(policy_raw(BARI_ID))


def items(r):
    return {i["id"]: i for i in r["items"]}


# ------------------------------------------------------------------ M1: the evidence for a finding is its whole sentence


@pytest.mark.parametrize("line,quote", [
    ("Hypertension: no. Stroke: no.", "Hypertension"), ("Hypertension: neg.", "Hypertension"),
    ("Hypertension (-).", "Hypertension"), ("Hypertension has never been diagnosed.", "Hypertension"),
    ("His roommate has hypertension.", "hypertension"), ("Non-diabetic.", "diabetic"),
])
def test_the_stored_evidence_keeps_the_words_around_the_finding(line, quote):
    note = ("44-year-old woman, BMI 41.2 kg/m2. " + line + " Completed a 6-month medically supervised weight loss "
            "program without lasting weight loss. Requests laparoscopic Roux-en-Y gastric bypass.")
    r = judge(BARI, bari_case(note), bari_answer(C2={"status": "MET", "quote": quote}))[0]
    stored = items(r)["C2"]["quote"]
    assert stored.startswith(C.fold(line.split(".")[0])[:6]) and len(stored) > len(quote)


def test_validators_check_evidence_from_another_sentence(env):
    """Two readers quote the same finding from different sentences: the validator's own model must say the leader's
    sentence shows it, or the leader is refused."""
    note = bari_case()["note"].replace("hypertension.", "hypertension. Sleep apnea treated with CPAP.")
    setup_plan(env)
    r = open_case(env, raw=bari_case(note))
    say(env, bari_answer(C2={"status": "MET", "quote": "Sleep apnea treated with CPAP"}))
    call(env, "review", r["case_id"], who="doc")
    say(env, bari_answer())
    env.vm.mock_llm(r"(?s)You check evidence", json.dumps({"items": [{"id": "C2", "answer": "SHOWS"}]}))
    assert env.vm.run_validator() is True
    say(env, bari_answer())
    env.vm.mock_llm(r"(?s)You check evidence", json.dumps({"items": [{"id": "C2", "answer": "DOES_NOT_SHOW"}]}))
    assert env.vm.run_validator() is False


# ------------------------------------------------------------------ M2: an unknown number is stored blank


def test_an_unknown_number_keeps_no_digits_from_the_model():
    note = CPAP_NOTE.replace("AHI 22 events per hour.", "AHI <5 events per hour.")
    case = C.normalise_case(cpap_case(note), CPAP3)
    for value, reads in (("55", "EXACT"), ("18", "EXACT"), ("5", "MORE_THAN")):
        r = C.judge_raw(json.dumps(cpap_answer(value, "AHI <5 events per hour", reads=reads,
                                                C8={"status": "MET", "quote": "ordered by Dr. Lee"})), CPAP3, case)
        c4 = items(r)["C4"]
        assert (c4["value"], c4["reads"], c4["formula"], c4["truth"]) == ("", "", "", None)
        assert C.result_ok(r, CPAP3, case)


# ------------------------------------------------------------------ S1: the logic is held to the words


def lung3(logic):
    raw = policy_raw("NCD-210.14-v3")
    raw["id"], raw["logic"] = "lung-logic-test", logic
    return raw


@pytest.mark.parametrize("logic", [
    {"all": ["C1", "C2", "C3", {"any": [{"all": ["C4", "C5"]}, "C6"]}, "C7", "C8"]},   # pack-years only for smokers
    {"all": ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"]},                         # "or" joined as "and"
    {"all": ["C1", "C2", "C3", "C4", {"any": ["C5", {"all": ["C6", "C7", "C8"]}]}]},   # order needed by quitters only
    {"all": ["C1", "C2", "C3", "C4", {"any": ["C5", {"all": ["C6", "C7"]}]}, "C8"]},
])
def test_a_logic_the_words_do_not_write_is_refused(logic):
    refused(lung3(logic))


def test_the_real_logics_still_register():
    for pid in ("NCD-210.14-v3", "NCD-240.4-v3", BARI_ID):
        C.normalise_policy(policy_raw(pid))


def test_an_alternative_cannot_absorb_the_rules_after_it():
    raw = policy_raw("NCD-240.4-v3")
    raw["id"] = "cpap-regroup-test"
    raw["criteria"].append({"id": "C9", "kind": "FACT", "ask": "Was the test an unattended HST with a Type II device?",
                            "policy_quote": "unattended HST with a Type II home sleep monitoring device"})
    raw["logic"] = {"all": ["C1", "C2", {"any": ["C3", {"all": ["C9", "C8", {"any": ["C4", {"all": ["C5", "C6", "C7"]}]}]}]}]}
    refused(raw)


# ------------------------------------------------------------------ S2: rules of another time, or that end coverage


@pytest.mark.parametrize("sentence", [
    "Previously, coverage required a body-mass index ≥ 30.", "Formerly, a body-mass index ≥ 30 was covered.",
    "Before 2006, coverage required a body-mass index ≥ 30.", "In the past, coverage required a body-mass index ≥ 30.",
    "Until the 2006 update, coverage required a body-mass index ≥ 30.", "Historically, coverage required a body-mass index ≥ 30.",
    "Beneficiaries with a body-mass index ≥ 30 are non-eligible.", "Coverage ends at a body-mass index ≥ 30.",
    "Coverage is declined for a body-mass index ≥ 30.", "Coverage lapses for beneficiaries with a body-mass index ≥ 30.",
    "A body-mass index ≥ 30 voids coverage.", "Coverage required a body-mass index ≥ 30.",
])
def test_a_retired_or_ending_rule_is_not_registered(sentence):
    raw = bari(extra=("is a co-morbidity for purposes of this NCD.", "is a co-morbidity for purposes of this NCD. " + sentence),
               quote="body-mass index ≥ 30", th=30)
    refused(raw)


# ------------------------------------------------------------------ S3: a reader reads only its own measure and unit


@pytest.mark.parametrize("sentence,quote,th,op,reader", [
    ("Coverage also requires an oxygen desaturation index of at least 10 per hour.", "oxygen desaturation index of at least 10 per hour", 10, ">=", "ahi"),
    ("Coverage also requires a periodic limb movement index under 15 per hour.", "periodic limb movement index under 15 per hour", 15, "<", "ahi"),
    ("Coverage requires beneficiaries aged under 18 months to have a pediatric review.", "aged under 18 months", 18, "<", "age"),
])
def test_another_measure_or_unit_is_refused(sentence, quote, th, op, reader):
    raw = policy_raw("NCD-240.4-v3")
    raw["id"] = "measure-test"
    raw["text"] = raw["text"].rstrip() + "\n\n" + sentence + "\n"
    raw["criteria"].append({"id": "C9", "kind": "NUMBER", "ask": "The value.", "policy_quote": quote, "op": op,
                            "threshold": th, "reader": reader})
    raw["logic"]["all"].append("C9")
    refused(raw)


# ------------------------------------------------------------------ S4: the note around the number


@pytest.mark.parametrize("line", [
    "AHI 17 events per hour.\nReport status: preliminary.", "AHI 17 events per hour. Preliminary read.",
    "AHI 17 events per hour (unsigned report).", "AHI 17 events per hour, auto-scored.", "AHI 17 events per hour, tentative.",
    "His roommate's AHI is 17 events per hour.", "AHI 17 events per hour (REM-related).", "AHI 17 events per hour in his 30s.",
    "AHI 17 events per hour in the second half of the night.", "Preliminary results:\n- AHI 17 events per hour",
    "Prior sleep study (2019):\n- AHI 17 events per hour", "Brother's sleep study:\n- AHI 17 events per hour",
    "AHI 4 events per hour.\nNote: titration night.", "Titration night on CPAP:\n- AHI 4 events per hour",
])
def test_a_number_that_is_not_the_patients_final_value_now_is_unknown(line):
    note = CPAP_NOTE.replace("AHI 22 events per hour.", line)
    n = next(t for t in line.replace("'s", " ").split() if t.isdigit())
    r = judge(CPAP3, cpap_case(note), cpap_answer(n, "AHI " + n + " events per hour" if "AHI " + n in line else "AHI is " + n + " events per hour",
                                                  reads="EXACT", C8={"status": "MET", "quote": "ordered by Dr. Lee"}))[0]
    assert items(r)["C4"]["truth"] is None


def test_the_plan_after_the_result_does_not_hide_it():
    note = CPAP_NOTE.replace("AHI 22 events per hour.", "AHI 22 events per hour.\nPlan: CPAP with auto-titrating pressure.")
    r = judge(CPAP3, cpap_case(note), cpap_answer("22", "AHI 22 events per hour", reads="EXACT",
                                                  C8={"status": "MET", "quote": "ordered by Dr. Lee"}))[0]
    assert items(r)["C4"]["truth"] is True


# ------------------------------------------------------------------ steward simulation 4 (v0.7.5): a split list of rules

SYM = "documented symptoms of excessive daytime sleepiness, impaired cognition, mood disorders or insomnia"
CV = "documented hypertension, ischemic heart disease, or history of stroke"


def cpap_split(logic, parts=(CV,)):
    raw = copy.deepcopy(policy_raw("NCD-240.4-v3"))
    raw["id"] = "cpap-split-test"
    next(c for c in raw["criteria"] if c["id"] == "C7").update(policy_quote=SYM)
    for k, q in enumerate(parts):
        raw["criteria"].append({"id": f"C{9 + k}", "kind": "FACT", "policy_quote": q, "ask": "The note documents it."})
    raw["logic"] = logic
    return raw


def test_a_rule_after_with_cannot_become_its_own_alternative():
    refused(cpap_split({"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": ["C5", "C6", "C7"]}, "C9"]}]}))


def test_a_list_ending_in_or_is_one_set_of_alternatives():
    parts = ("documented hypertension", "ischemic heart disease", "history of stroke")
    for inner in ({"all": ["C9", {"any": ["C10", "C11"]}]}, {"any": [{"all": ["C9", "C10"]}, "C11"]}):
        refused(cpap_split({"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": ["C5", "C6", {"any": ["C7", inner]}]}]}]},
                           parts))
