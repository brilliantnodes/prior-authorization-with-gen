"""v0.5.1: the two weak spots of the live check of v0.5 (eval/RESULTS.md, 16 Dec 2026). Every note here is made up.

1. Criteria on the same measure must rest on one reading of it: a leader read "AHI 18 events per hour, to be rescored
   by the lab" as EXACT for "AHI >= 15" and as UNCLEAR for the other two AHI criteria, and proposed COVERED.
2. The year formula may write the visit year as that year itself ("2026 - 2014"), and only that year.
"""
import json
from pathlib import Path

import pytest

from tests.common import CPAP, CPAP_NOTE, LUNG, LUNG_NOTE, C, cpap_answer, cpap_case, judge, lung_answer, lung_case
from tests.test_v03 import NO_SYMPTOMS, items

ROOT = Path(__file__).resolve().parents[1]
C7_NO = {"status": "NOT_MET", "quote": "denies daytime sleepiness"}


def raw_judge(policy, raw_case, answer):
    """No agreeing_reads: the answer's own readings are used as given."""
    case = C.normalise_case(raw_case, policy)
    r = C.judge_raw(json.dumps(answer), policy, case)
    assert C.result_ok(r, policy, case)
    return r


def ahi(status="FOUND", quote="AHI 18 events per hour", value="18", reads="EXACT"):
    return {"status": status, "quote": quote, "value": value, "reads": reads}


# ------------------------------------------------------------------ one reading per measure


@pytest.mark.parametrize("text,c4,c5c6", [
    ("AHI 18 events per hour, to be rescored by the lab", ahi(), ahi(reads="UNCLEAR")),
    ("AHI 18 events per hour, corrected to 8", ahi(), ahi(quote="corrected to 8", value="8", reads="UNCLEAR")),
    ("AHI 18 events per hour", ahi(), ahi(status="CONFLICTING", quote="AHI 18 events per hour", value="", reads="")),
    ("AHI 18 events per hour", ahi(), ahi(reads="AT_LEAST")),            # the model reads it two ways
])
def test_one_number_read_two_ways_is_unknown_for_every_criterion_of_its_measure(text, c4, c5c6):
    note = NO_SYMPTOMS.replace("AHI 22 events per hour", text)
    r = raw_judge(CPAP, cpap_case(note), cpap_answer(C4=dict(c4), C5=dict(c5c6), C6=dict(c5c6), C7=C7_NO))
    assert r["verdict"] == "MISSING_INFO" and "C4" in r["reasons"]
    # v0.7.2 reads "rescored" and "corrected" as words that leave the number unknown in its own clause (V_AMBIGUOUS)
    assert items(r)["C4"]["code"] in ("V_SPLIT", "V_UNREAD") and items(r)["C4"]["interval"] is None


def test_one_plain_reading_for_all_criteria_still_pays():
    r = raw_judge(CPAP, cpap_case(), cpap_answer())
    assert r["verdict"] == "COVERED"
    r = raw_judge(CPAP, cpap_case(NO_SYMPTOMS), cpap_answer(C7=C7_NO))
    assert r["verdict"] == "COVERED"


def test_a_criterion_not_documented_beside_a_plain_reading_is_left_as_it_is():
    # the leader of dev-cpap-05 read the AHI for C4 only; that costs nothing
    r = raw_judge(CPAP, cpap_case(), cpap_answer(C5={"status": "NOT_DOCUMENTED", "quote": ""}, C6={"status": "NOT_DOCUMENTED", "quote": ""}))
    assert r["verdict"] == "COVERED"


def test_age_read_two_ways_is_unknown_for_both_age_criteria():
    r = raw_judge(LUNG, lung_case(), lung_answer(C2={"status": "FOUND", "quote": "67-year-old woman", "value": "67", "reads": "AT_LEAST"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C1", "C2"])
    assert (items(r)["C1"]["code"], items(r)["C2"]["code"]) == ("V_SPLIT", "V_UNREAD")


def test_measures_that_differ_are_not_tied():
    # pack-years and years since quitting are different measures: an unclear one does not touch the other
    r = raw_judge(LUNG, lung_case(), lung_answer(C6={"status": "FOUND", "quote": "quit in 2014", "value": "", "formula": "VISIT_YEAR - 2014",
                                                     "reads": "UNCLEAR"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"]) and items(r)["C4"]["code"] == ""


# ------------------------------------------------------------------ the visit year written as a number


@pytest.mark.parametrize("formula,ok", [
    ("VISIT_YEAR - 2014", True), ("2026 - 2014", True), ("2026-2014", True),
    ("2025 - 2014", False), ("2027 - 2014", False), ("2026 - 2014 + 1", False), ("YEAR - 2014", False),
])
def test_the_visit_year_may_be_written_as_that_year_only(formula, ok):
    r = raw_judge(LUNG, lung_case(), lung_answer(C6={"status": "FOUND", "quote": "quit in 2014", "value": "", "formula": formula, "reads": "EXACT"}))
    if ok:
        assert r["verdict"] == "COVERED" and items(r)["C6"]["interval"] == ["11.0", False, "13.0", False]
    else:
        assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"]) and items(r)["C6"]["code"] == "V_UNREAD" and items(r)["C6"]["formula"] == ""


def test_the_written_year_still_needs_a_plain_quit_year():
    note = LUNG_NOTE.replace("quit in 2014", "quit smoking <2012")
    r = raw_judge(LUNG, lung_case(note), lung_answer(C6={"status": "FOUND", "quote": "quit smoking <2012", "value": "", "formula": "2026 - 2012",
                                                         "reads": "EXACT"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"])


# ------------------------------------------------------------------ the live leaders' own answers


LEADERS = json.loads((ROOT / "eval" / "runs" / "check-v05-not-accepted-leaders.json").read_text())
POL = {"NCD-210.14-v1": LUNG, "NCD-240.4-v1": CPAP}


@pytest.mark.parametrize("ref,want", [
    ("probe-cpap-07", "MISSING_INFO"),    # was COVERED: "corrected to 8"
    ("probe-cpap-09", "MISSING_INFO"),    # was COVERED: "to be rescored by the lab"
    ("dev-lung-02", "COVERED"),           # was MISSING_INFO: "2026 - 2016"
    ("probe-lung-08", "COVERED"),         # was MISSING_INFO: "2026 - 2014"
])
def test_the_live_leaders_answers_now(ref, want):
    split = "dev" if ref.startswith("dev") else "probes-v05"
    case = next(c for c in json.loads((ROOT / "eval" / f"cases-{split}.json").read_text()) if c["id"] == ref)
    pol = POL[case["policy"]]
    ans = {"criteria": [{k: i[k] for k in ("id", "status", "quote", "value", "formula", "reads")} for i in LEADERS[ref]["leader_items_all"]]}
    r = raw_judge(pol, {"service": case["service"], "visit_date": case["visit_date"], "note": case["note"]}, ans)
    assert r["verdict"] == want, r["reasons"]
