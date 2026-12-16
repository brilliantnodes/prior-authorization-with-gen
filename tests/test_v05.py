"""v0.5: two readers must agree on every number. The validator's model says how the note writes it ("reads": EXACT,
LESS_THAN, AT_MOST, MORE_THAN, AT_LEAST, RANGE or UNCLEAR) and code must have read it the same way; and the third
independent review's findings (16 Dec 2026). Every note here is made up."""
import contextlib
import io
import json

import pytest

from tests.common import (BARI, BARI_NOTE, CPAP, CPAP_NOTE, LUNG, LUNG_NOTE, C, bari_answer, bari_case, cpap_answer, cpap_case,
                          judge, lung_answer, lung_case, policy_raw)
from tests.test_v03 import NO_SYMPTOMS, items


def ahi(text, value, reads, symptoms=False):
    note = (CPAP_NOTE if symptoms else NO_SYMPTOMS).replace("AHI 22 events per hour", text)
    over = {} if symptoms else {"C7": {"status": "NOT_MET", "quote": "denies daytime sleepiness"}}
    r, case = judge(CPAP, cpap_case(note), cpap_answer(value, text, reads=reads, **over))
    assert C.result_ok(r, CPAP, case)
    return r


# ------------------------------------------------------------------ the second reader


@pytest.mark.parametrize("text,value,reads,want", [
    ("AHI 22 events per hour", "22", "EXACT", ("COVERED", [])),
    ("AHI <5 events per hour", "5", "LESS_THAN", ("NOT_COVERED", ["C4", "C5"])),
    ("AHI >30 events per hour", "30", "MORE_THAN", ("COVERED", [])),
    ("AHI ≥15 events per hour", "15", "AT_LEAST", ("COVERED", [])),
    ("AHI 12-18 events per hour", "12", "RANGE", ("MISSING_INFO", ["C4", "C6"])),
])
def test_when_both_readers_agree_the_value_is_read(text, value, reads, want):
    r = ahi(text, value, reads, symptoms=True)
    assert (r["verdict"], r["reasons"]) == want


@pytest.mark.parametrize("text,value,reads", [
    ("AHI 22 events per hour", "22", "UNCLEAR"),         # the model sees something code does not
    ("AHI 22 events per hour", "22", "AT_LEAST"),        # the model reads a bound, code reads a value
    ("AHI <5 events per hour", "5", "EXACT"),            # the model dropped the sign
    ("AHI 12-18 events per hour", "12", "EXACT"),
    ("AHI 22 events per hour", "22", ""),                # no reading given
    ("AHI 22 events per hour", "22", "SURE"),            # not a reading
])
def test_when_the_readers_differ_the_value_is_unknown(text, value, reads):
    r = ahi(text, value, reads, symptoms=True)
    assert r["verdict"] == "MISSING_INFO" and {items(r)[k]["code"] for k in ("C4", "C5", "C6")} <= {"V_UNCLEAR", "V_DISAGREE"}
    assert all(items(r)[k]["interval"] is None for k in ("C4", "C5", "C6"))


def test_a_formula_needs_the_model_to_call_it_exact():
    r, _ = judge(LUNG, lung_case(), lung_answer(C4={"status": "FOUND", "quote": "smoked 1.5 packs per day for 30 years",
                                                    "formula": "1.5 * 30", "reads": "UNCLEAR"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C4"])


def test_the_stored_reading_is_part_of_the_record():
    r, case = judge(CPAP, cpap_case(), cpap_answer())
    assert items(r)["C4"]["reads"] == "EXACT" and C.result_ok(r, CPAP, case)
    bad = json.loads(json.dumps(r))
    for i in bad["items"]:
        if i["id"] == "C4":
            i["reads"] = "UNCLEAR"
    assert not C.result_ok(bad, CPAP, case)


def test_a_validator_whose_model_reads_unclear_does_not_accept_a_paying_leader():
    leader, case = judge(CPAP, cpap_case(), cpap_answer())
    mine, _ = judge(CPAP, cpap_case(), cpap_answer(reads="UNCLEAR"))
    assert leader["verdict"] == "COVERED" and not C.agree(mine, leader)


def test_the_prompt_asks_for_the_reading():
    p = C.build_prompt(CPAP, C.normalise_case(cpap_case(), CPAP))
    for w in ("EXACT", "LESS_THAN", "AT_MOST", "MORE_THAN", "AT_LEAST", "RANGE", "UNCLEAR", '"reads"'):
        assert w in p


# ------------------------------------------------------------------ code's own reader: the third review's probes


def test_none_of_the_third_reviews_probes_pays_or_denies_wrongly_even_when_the_model_agrees_with_code():
    import tests.probes_review3 as P
    with contextlib.redirect_stdout(io.StringIO()):
        rows = P.main()
    assert len(rows) == 103 and all(r[6] for r in rows)
    wrong = [r[:4] for r in rows if r[0].startswith("WRONG")]
    # the one left: a date in the NEXT sentence. Code's reader does not look past the sentence; a model that calls this
    # value EXACT is not following the prompt ("a past or other-time value ... UNCLEAR"), so the second reader holds.
    assert wrong == [("WRONG_PAY", "SLOPPY", "G_lists", "AHI 18 events per hour. That study was done in 2019.")]


@pytest.mark.parametrize("text", [
    "AHI 15 events per hour,\nor fewer", "AHI 15 events per hour\nor less", "never had an\nAHI of 15 events per hour",
    "AHI >= 15 events per hour:\nno", "AHI 15... or less", "AHI 15… maybe lower", "?AHI 15 events per hour",
    "AHI (approx) 15 events per hour", "AHI (at most) 15 events per hour", "AHI 15 events per hour at best",
    "AHI 15 events per hour on the home study or so", "AHI 15 events per hour (4% rule) or less",
    "At most, per the lab, AHI 15 events per hour", "AHI 15 events per hour, and the true value is probably lower",
    "AHI 15 events per hour wasnt reached", "AHI 15 events per hour wasn`t reached", "AHI 15 events per hour on AutoPAP",
    "If the rescoring holds,\nAHI 15 events per hour", "Unconfirmed, AHI 15 events per hour", "Her mom: AHI 15 events per hour",
    "REM AHI 15 events per hour, in REM sleep", "AHI 15 events per hour, nót confirmed",
])
def test_ahi_wordings_code_does_not_read_even_if_the_model_agrees(text):
    note = NO_SYMPTOMS.replace("AHI 22 events per hour", text)
    try:
        r, _ = judge(CPAP, cpap_case(note), cpap_answer("15", text, C7={"status": "NOT_MET", "quote": "denies daytime sleepiness"}))
    except ValueError:
        return
    assert r["verdict"] == "MISSING_INFO", (text, [(i["id"], i["code"]) for i in r["items"]])


@pytest.mark.parametrize("text,value", [
    ("abt. 20 pack-years", "20"), ("prob. 20 pack-years", "20"), ("c. 20 pack-years", "20"), ("less than\n20 pack-years", "20"),
    ("approaching a 20 pack-year history", "20"), ("shy of 20 pack-years", "20"), ("abt 20 pack-years", "20"),
    ("appx 20 pack-years", "20"), ("near 20 pack-years", "20"), ("doesnt have 20 pack-years", "20"),
    ("20 pack-years (1 ppd) at most", "20"), ("at most, by her own count, 20 pack-years", "20"),
    ("smoked marijuana, 20 pack-years", "20"),
])
def test_pack_year_wordings_code_does_not_read(text, value):
    note = LUNG_NOTE.replace("smoked 1.5 packs per day for 30 years", text)
    r, _ = judge(LUNG, lung_case(note), lung_answer(C4={"status": "FOUND", "quote": text.replace("\n", " "), "value": value}))
    assert r["verdict"] == "MISSING_INFO", text


@pytest.mark.parametrize("text", ["smoked 1 ppd for 30 years on and off", "smoked 1 ppd for 30 years, intermittently",
                                  "sometimes 2 ppd for 10 years", "smoked 1 ppd for 15 years. Then 2 ppd for 10 years"])
def test_the_pack_year_formula_needs_one_steady_rate_in_the_whole_note(text):
    note = LUNG_NOTE.replace("smoked 1.5 packs per day for 30 years", text)
    f = "2 * 10" if "sometimes" in text else ("1 * 15" if "Then" in text else "1 * 30")
    r, _ = judge(LUNG, lung_case(note), lung_answer(C4={"status": "FOUND", "quote": text.split(". Then")[0], "formula": f}))
    assert r["verdict"] == "MISSING_INFO", text


@pytest.mark.parametrize("text,value", [
    ("woman turning 50 years old next month", "50"), ("woman who will be 50 years old next week", "50"),
    ("woman, soon to be 50 years old", "50"), ("woman nearing 50 years of age", "50"), ("man upwards of 77 years old", "77"),
    ("woman who isnt 50 years old yet", "50"), ("woman, not yet\n50 years old,", "50"), ("woman, age (approx) 50,", "50"),
])
def test_age_wordings_code_does_not_read(text, value):
    note = LUNG_NOTE.replace("67-year-old woman", text)
    a = {"status": "FOUND", "quote": text.replace("\n", " ").rstrip(","), "value": value}
    r, _ = judge(LUNG, lung_case(note), lung_answer(C1=a, C2=a))
    assert r["verdict"] == "MISSING_INFO", text


@pytest.mark.parametrize("text,value", [
    ("BMI (approximately) 35 kg/m2", "35"), ("BMI (at least) 34 kg/m2", "34"), ("BMI 35 kg/m2 (rounded)", "35"),
    ("ballpark BMI 35 kg/m2", "35"), ("BMI 34 kg/m2 (an underestimate)", "34"), ("Didnt reach BMI 35 kg/m2", "35"),
    ("In 2019, BMI 45 kg/m2", "45"), ("Two years ago, BMI 45 kg/m2", "45"), ("Before the diet, BMI 45 kg/m2", "45"),
    ("Prev. BMI 45 kg/m2", "45"), ("prepregnancy BMI 45 kg/m2", "45"), ("BMI 35 kg/m2\nor lower", "35"),
    ("BMI 34 kg/m2 on 2 scales or higher", "34"), ("BMI (goal) 34 kg/m2", "34"), ("BMI (last year) 45 kg/m2", "45"),
])
def test_bmi_wordings_code_does_not_read(text, value):
    r, _ = judge(BARI, bari_case(BARI_NOTE.replace("BMI 41.2 kg/m2", text)),
                 bari_answer(C1={"status": "FOUND", "quote": text.replace("\n", " "), "value": value}))
    assert r["verdict"] == "MISSING_INFO", text


# ------------------------------------------------------------------ years since quitting


@pytest.mark.parametrize("phrase,formula,value", [
    ("quit smoking <2012", "VISIT_YEAR - 2012", ""), ("quit smoking ≤2012", "VISIT_YEAR - 2012", ""),
    ("quit smoking >2005", "VISIT_YEAR - 2005", ""), ("quit smoking (before) 2012", "VISIT_YEAR - 2012", ""),
    ("quit smoking (at least) 10 years ago", "", "10"), ("quit smoking (about) 16 years ago", "", "16"),
    ("quit smoking 10 years ago\nor more", "", "10"),
])
def test_a_quit_year_or_years_ago_with_a_bound_is_not_read(phrase, formula, value):
    r, case = judge(LUNG, lung_case(LUNG_NOTE.replace("quit in 2014", phrase)),
                    lung_answer(C6={"status": "FOUND", "quote": phrase.replace("\n", " "), "value": value, "formula": formula}))
    # C6 is never read; a bound word right after the pack-years may also (safely) stop C4 from being read
    assert r["verdict"] == "MISSING_INFO" and "C6" in r["reasons"] and set(r["reasons"]) <= {"C4", "C6"}, phrase


def test_years_ago_is_read_as_a_year_long_interval():
    r, _ = judge(LUNG, lung_case(LUNG_NOTE.replace("quit in 2014", "quit 8 years ago")),
                 lung_answer(C6={"status": "FOUND", "quote": "quit 8 years ago", "value": "8"}))
    assert items(r)["C6"]["interval"] == ["8.0", True, "9.0", False] and r["verdict"] == "COVERED"
    r, _ = judge(LUNG, lung_case(LUNG_NOTE.replace("quit in 2014", "quit 15 years ago")),
                 lung_answer(C6={"status": "FOUND", "quote": "quit 15 years ago", "value": "15"}))
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"])     # 15 years and some months is more than 15


# ------------------------------------------------------------------ policy registration (plan role)


@pytest.mark.parametrize("name,cid,over", [
    ("NCD-240.4-v2", "C4", {"op": ">", "policy_quote": "15 events per hour"}),
    ("NCD-240.4-v2", "C4", {"op": "<", "policy_quote": "15 events per hour"}),
    ("NCD-210.14-v2", "C4", {"op": ">", "policy_quote": "20 pack-years"}),
    ("NCD-210.14-v2", "C2", {"op": "<", "policy_quote": "77 years"}),
    ("NCD-210.14-v2", "C6", {"op": "<", "policy_quote": "the last 15 years"}),
    ("NCD-100.1-v2", "C1", {"op": ">", "policy_quote": "35, have at least one co-morbidity"}),
    ("NCD-210.14-v2", "C4", {"threshold": 77, "policy_quote": "77 years"}),
])
def test_a_quote_cut_short_keeps_the_bound_the_policy_writes(name, cid, over):
    raw = policy_raw(name)
    next(c for c in raw["criteria"] if c["id"] == cid).update(over)
    with pytest.raises(ValueError):
        C.normalise_policy(raw)


# ------------------------------------------------------------------ line breaks


def test_a_wrapped_line_is_one_line_but_a_labelled_line_starts_anew():
    t = C.join_soft_lines(C.fold_lines("AHI 15 events per hour,\nor fewer\nPlan: start CPAP\n- APAP if needed"))
    assert t == "ahi 15 events per hour, or fewer\nplan: start cpap\n- apap if needed"
