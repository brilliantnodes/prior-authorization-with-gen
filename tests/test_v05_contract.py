"""v0.5 in direct mode (the real contract, a mocked model, nothing sent to any network): the third independent review's
money proofs (16 Dec 2026) no longer move money. Each runs twice: with a model that agrees with whatever code reads
(the worst case for code's own reader) and with the reading an honest model gives under the v0.5 prompt. Every note
here is made up."""
import json

import pytest

from tests.common import (BARI, BARI_ID, BARI_NOTE, CPAP, CPAP_ID, LUNG, LUNG_ID, C, agreeing_reads, bari_answer, bari_case,
                          cpap_answer, cpap_case, lung_case, policy_raw)
from tests.probes_review3 import C7_NO, NO_SYM, lung_ans, lung_note
from tests.test_contract import G, at, call, env, say, setup_plan  # noqa: F401  (env is a fixture)

POL = {CPAP_ID: CPAP, LUNG_ID: LUNG, BARI_ID: BARI}


def with_reads(answer, cid, reads):
    return dict(answer, criteria=[dict(e, reads=reads) if e["id"] == cid else e for e in answer["criteria"]])


def run(env, pid, raw, answer, honest=None):
    """honest: None = a model that agrees with code; else {criterion id: reads} given by an honest model."""
    if honest is None:
        answer = agreeing_reads(answer, POL[pid], C.normalise_case(raw, POL[pid]))
    else:
        for cid, reads in honest.items():
            answer = with_reads(answer, cid, reads)
    r = call(env, "open_case", "demo-plan", pid, str(2 * G), json.dumps(raw), who="doc")
    say(env, answer)
    out = call(env, "review", r["case_id"], who="doc")
    assert env.vm.run_validator() is True
    return r["case_id"], out


CASES = {
    "bound on the next line": (CPAP_ID, lambda: cpap_case(NO_SYM.replace("AHI 22 events per hour", "AHI 15 events per hour,\nor fewer")),
                               lambda: cpap_answer("15", "AHI 15 events per hour, or fewer", C7=C7_NO), {"C4": "AT_MOST", "C5": "AT_MOST", "C6": "AT_MOST"}),
    "lower bound on the next line": (CPAP_ID, lambda: cpap_case(NO_SYM.replace("AHI 22 events per hour", "AHI 12 events per hour\nor more")),
                                     lambda: cpap_answer("12", "AHI 12 events per hour or more", C7=C7_NO), {"C4": "AT_LEAST", "C5": "AT_LEAST", "C6": "AT_LEAST"}),
    "less than on the line before": (LUNG_ID, lambda: lung_case(lung_note(py="less than\n20 pack-years")),
                                     lambda: lung_ans(C4={"status": "FOUND", "quote": "less than 20 pack-years", "value": "20"}), {"C4": "LESS_THAN"}),
    "parenthesis approx": (CPAP_ID, lambda: cpap_case(NO_SYM.replace("AHI 22 events per hour", "AHI (approx) 15 events per hour")),
                           lambda: cpap_answer("15", "AHI (approx) 15 events per hour", C7=C7_NO), {"C4": "UNCLEAR", "C5": "UNCLEAR", "C6": "UNCLEAR"}),
    "parenthesis at least": (BARI_ID, lambda: bari_case(BARI_NOTE.replace("BMI 41.2 kg/m2", "BMI (at least) 34 kg/m2")),
                             lambda: bari_answer(C1={"status": "FOUND", "quote": "BMI (at least) 34 kg/m2", "value": "34"}), {"C1": "AT_LEAST"}),
    "turning 50 next month": (LUNG_ID, lambda: lung_case(lung_note(age="woman turning 50 years old next month")),
                              lambda: lung_ans(C1={"status": "FOUND", "quote": "woman turning 50 years old next month", "value": "50"},
                                               C2={"status": "FOUND", "quote": "woman turning 50 years old next month", "value": "50"}),
                              {"C1": "UNCLEAR", "C2": "UNCLEAR"}),
    "abt 20 pack-years": (LUNG_ID, lambda: lung_case(lung_note(py="abt 20 pack-years")),
                          lambda: lung_ans(C4={"status": "FOUND", "quote": "abt 20 pack-years", "value": "20"}), {"C4": "UNCLEAR"}),
    "two years ago, before the value": (BARI_ID, lambda: bari_case(BARI_NOTE.replace("BMI 41.2 kg/m2", "Two years ago, BMI 45 kg/m2")),
                                        lambda: bari_answer(C1={"status": "FOUND", "quote": "Two years ago, BMI 45 kg/m2", "value": "45"}), {"C1": "UNCLEAR"}),
    "quit before 2012": (LUNG_ID, lambda: lung_case(lung_note(quit_sentence="Former smoker, quit smoking <2012.")),
                         lambda: lung_ans(C6={"status": "FOUND", "quote": "quit smoking <2012", "value": "", "formula": "VISIT_YEAR - 2012"}), {"C6": "UNCLEAR"}),
    "quit after 2005": (LUNG_ID, lambda: lung_case(lung_note(quit_sentence="Former smoker, quit smoking >2005.")),
                        lambda: lung_ans(C6={"status": "FOUND", "quote": "quit smoking >2005", "value": "", "formula": "VISIT_YEAR - 2005"}), {"C6": "UNCLEAR"}),
}


@pytest.mark.parametrize("honest", [False, True], ids=["model agrees with code", "honest model"])
@pytest.mark.parametrize("name", list(CASES))
def test_third_reviews_money_proofs_move_no_money(env, name, honest):
    setup_plan(env)
    pid, raw, answer, reads = CASES[name]
    cid, out = run(env, pid, raw(), answer(), reads if honest else None)
    assert out["verdict"] == "MISSING_INFO" and out["state"] in ("AWAITING_INFO", "NEEDS_HUMAN"), out
    assert int(env.c.get_credit(env.hex["doc"])) == 0


def test_an_addendum_restating_the_quit_year_as_years_ago_does_not_pay(env):
    setup_plan(env)
    raw = lung_case(lung_note(quit_sentence="Former smoker who quit smoking in 2011."))
    cid, out = run(env, LUNG_ID, raw, lung_ans(C6={"status": "FOUND", "quote": "quit smoking in 2011", "value": "",
                                                   "formula": "VISIT_YEAR - 2011", "reads": "EXACT"}))
    assert (out["verdict"], out["reasons"], out["state"]) == ("MISSING_INFO", ["C6"], "AWAITING_INFO"), out
    at(env, 30)
    call(env, "add_addendum", cid, "Clarification: former smoker, quit smoking 15 years ago.", "2026-12-16", who="doc")
    a2 = lung_ans(C6={"status": "FOUND", "quote": "quit smoking 15 years ago", "value": "15", "reads": "EXACT"})
    say(env, agreeing_reads(a2, LUNG, C.normalise_case(raw, LUNG)))
    out = call(env, "review", cid, who="doc")
    assert out["verdict"] == "MISSING_INFO" and int(env.c.get_credit(env.hex["doc"])) == 0


def test_a_policy_quote_cut_short_keeps_the_bound_its_text_writes(env):
    setup_plan(env, policies=())
    raw = policy_raw("NCD-240.4-v2")
    c4 = next(c for c in raw["criteria"] if c["id"] == "C4")
    raw["id"], c4["op"], c4["policy_quote"] = "NCD-240.4-strict", ">", "15 events per hour"
    with env.vm.expect_revert("op must be the bound"):
        call(env, "add_policy", "demo-plan", json.dumps(raw))


def test_the_plain_case_still_pays(env):
    setup_plan(env)
    cid, out = run(env, CPAP_ID, cpap_case(), cpap_answer())
    assert (out["verdict"], out["state"]) == ("COVERED", "PAID") or pytest.fail(str(out))
