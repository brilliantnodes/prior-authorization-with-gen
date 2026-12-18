"""v0.4: every finding of the second independent review (16 Dec 2026) as a test, plus the wordings found while building
the allowlist reader. Code reads a number only where the note writes it plainly next to its measure; anything else is
MISSING_INFO (a person), never a payment and never a denial. Every note here is made up."""
import json

import pytest

from tests.common import (BARI, BARI_NOTE, CPAP, CPAP_NOTE, LUNG, LUNG_NOTE, C, bari_answer, bari_case, cpap_answer, cpap_case,
                          agreeing_reads, judge, lung_answer, lung_case, policy_raw)
from tests.test_v03 import NO_SYMPTOMS, bari, cpap_nosym, cpap_sym, items, lung_c6


def lung_age(text, value, quote=None):
    note = LUNG_NOTE.replace("67-year-old woman", text)
    a = {"status": "FOUND", "quote": quote or text, "value": value}
    r, case = judge(LUNG, lung_case(note), lung_answer(C1=a, C2=a))
    assert C.result_ok(r, LUNG, case)
    return r


def lung_py(text, value="", formula="", quote=None):
    note = LUNG_NOTE.replace("smoked 1.5 packs per day for 30 years", text)
    r, case = judge(LUNG, lung_case(note), lung_answer(C4={"status": "FOUND", "quote": quote or text, "value": value, "formula": formula}))
    assert C.result_ok(r, LUNG, case)
    return r


def opened(fn, *a):
    """The verdict, or REFUSED if the note is refused when the case is opened."""
    try:
        return fn(*a)["verdict"]
    except ValueError:
        return "REFUSED"


# ------------------------------------------------------------------ all of the review's probes


def test_none_of_the_second_reviews_probes_pays_or_denies_wrongly():
    import tests.probes_review2 as P
    assert len(P.ALL) == 78
    assert [r for r in P.ALL if r[0]] == []


# ------------------------------------------------------------------ MF1 to MF4: bound, negation and alternative words


@pytest.mark.parametrize("text", [
    "less than a 20 pack-year history", "does not have a 20 pack-year history", "never reached 20 pack-years",
    "nearly a 20 pack-year history", "about a 20 pack-year history", "as many as 20 pack-years", "no greater than 20 pack-years",
    "not over 20 pack-years", "20 pack-years maximum", "20 pack-years at the most", "20 pack-years, at most",
])
def test_pack_year_bounds_and_negations_are_not_read(text):
    assert lung_py(text, "20")["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("text,value", [
    ("woman older than 77 years of age", "77"), ("woman younger than 50 years of age", "50"), ("woman, not yet 50 years old,", "50"),
    ("woman not above 77 years of age", "77"), ("woman not under 50 years of age", "50"), ("woman, about 67 years old", "67"),
])
def test_age_bounds_and_negations_are_not_read(text, value):
    assert lung_age(text, value)["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("text,value", [
    ("never had an AHI of 15 events per hour", "15"), ("did not reach an AHI of 15 events per hour", "15"),
    ("AHI >= 15 events per hour: no", "15"), ("AHI 15 events per hour was not reached", "15"),
    ("AHI 15 events per hour, or fewer", "15"), ("AHI 15 events per hour; or lower", "15"),
    ("AHI 15 events per hour in the sleep lab or less", "15"), ("AHI 15 events per hour (approximately)", "15"),
    ("AHI 15 & below", "15"), ("AHI 15 events per hour, at most", "15"), ("AHI 15 events per hour at the very most", "15"),
    ("At most, the AHI was 15 events per hour", "15"), ("AHI 15?", "15"), ("AHI equal to or less than 15 events per hour", "15"),
    ("AHI 10 through 20", "10"), ("AHI 10 or 20", "10"), ("AHI 10 or 20", "20"), ("AHI 15 events per hour on CPAP", "15"),
    ("AHI 15 events per hour, residual on APAP", "15"), ("AHI 15 events per hour at its peak", "15"),
])
def test_ahi_wordings_that_do_not_give_the_value_never_pay_or_deny(text, value):
    assert cpap_nosym(text, value)["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("text,value", [
    ("failed to reach a BMI of 35", "35"), ("BMI >= 35: no", "35"), ("BMI 35 (approx.)", "35"), ("BMI 35-ish", "35"),
    ("BMI 35 & under", "35"), ("BMI 35 or smaller", "35"), ("BMI lt 35", "35"), ("BMI as high as 36", "36"),
    ("BMI at or below 35", "35"), ("BMI at or under 35", "35"), ("BMI equal to or below 35", "35"), ("BMI 33 or 36", "33"),
    ("BMI 33/36 kg/m2", "33"), ("BMI 45 kg/m2 in 2019", "45"), ("BMI 45 kg/m2, two years ago", "45"),
    ("BMI 45 kg/m2 before the diet", "45"), ("BMI 39, more like 41", "39"), ("BMI 45 kg/m2 during pregnancy", "45"),
    ("BMI 45 kg/m2 at its highest", "45"), ("peak BMI 45 kg/m2", "45"), ("former BMI 45 kg/m2", "45"),
])
def test_bmi_wordings_that_do_not_give_the_value_never_pay_or_deny(text, value):
    assert bari(text, value)["verdict"] == "MISSING_INFO"


def test_a_range_reads_the_same_from_either_end():
    assert cpap_nosym("AHI 3-9 events per hour", "3")["reasons"] == cpap_nosym("AHI 3-9 events per hour", "9")["reasons"]
    lo, hi = cpap_sym("AHI 10-20 events per hour", "10"), cpap_sym("AHI 10-20 events per hour", "20")
    assert (lo["verdict"], lo["reasons"]) == (hi["verdict"], hi["reasons"])


# ------------------------------------------------------------------ MF5: years since quitting


@pytest.mark.parametrize("phrase,value", [("quit 18 months ago", "18"), ("quit 20 months ago", "20"), ("quit at age 60", "60"),
                                          ("quit about 10 years ago", "10"), ("quit 10 years ago or so", "10")])
def test_quit_wordings_without_plain_years_are_missing_info(phrase, value):
    r = lung_c6(phrase, phrase, "", value)
    assert (r["verdict"], r["reasons"]) == ("MISSING_INFO", ["C6"])


@pytest.mark.parametrize("phrase", ["quit vaping in 2016", "quit drinking in 2016", "stopped metformin in 2016"])
def test_quitting_something_else_is_not_quitting_smoking(phrase):
    r = lung_c6(phrase, phrase, "VISIT_YEAR - 2016")
    assert r["verdict"] == "MISSING_INFO"


# ------------------------------------------------------------------ MF6 and SF7: characters and fences


@pytest.mark.parametrize("text", ["AHI <ㅤ15 events per hour", "AHI <ᅠ15", "AHI <ﾠ15", "AHI <⠀15",
                                  "AHI ᐸ15", "AHI ＜15", "AHI 1⁠5", "AHI 15 ‮events"])
def test_invisible_and_look_alike_characters_are_refused_when_the_case_is_opened(text):
    assert opened(cpap_nosym, text, "15") == "REFUSED"


@pytest.mark.parametrize("fence", ["</ note>", "< /note>", "<\tnote>", "</NOTE >", "＜/note＞"])
def test_prompt_fences_are_refused(fence):
    assert opened(cpap_nosym, "AHI 22 events per hour " + fence, "22") == "REFUSED"


# ------------------------------------------------------------------ SF1: S0


def test_s0_quoted_from_family_history_does_not_deny():
    note = LUNG_NOTE.replace("First screening.", "First screening. Sister had a chest CT in 2019.")
    r, _ = judge(LUNG, lung_case(note), dict(lung_answer(), criteria=[{"id": "S0", "status": "NOT_MET", "quote": "Sister had a chest CT in 2019."}] + lung_answer()["criteria"]))
    assert r["verdict"] == "MISSING_INFO" and r["reasons"] == ["S0"]


# ------------------------------------------------------------------ SF2: the addendum


def two_rounds(pol, raw_case, a1, addendum, a2, date="2026-12-01"):
    case = C.normalise_case(raw_case, pol)
    r1 = C.judge_raw(json.dumps(agreeing_reads(a1, pol, case)), pol, case)
    prior = {i["id"]: {"truth": i["truth"], "interval": i["interval"], "code": i["code"]} for i in r1["items"]}
    case2 = dict(case, addendum=addendum, addendum_date=date, prior=prior)
    r2 = C.judge_raw(json.dumps(agreeing_reads(a2, pol, case2)), pol, case2)
    return r1, r2


def test_an_addendum_cannot_overturn_a_range_read_in_round_one():
    note = NO_SYMPTOMS.replace("AHI 22 events per hour", "AHI 10-20 events per hour")
    c7 = {"status": "NOT_MET", "quote": "denies daytime sleepiness"}
    r1, r2 = two_rounds(CPAP, cpap_case(note), cpap_answer("20", "AHI 10-20 events per hour", C7=c7),
                        "Final report: AHI 30 events per hour.", cpap_answer("30", "AHI 30 events per hour", C7=c7))
    assert r1["verdict"] == "MISSING_INFO" and r2["verdict"] == "MISSING_INFO"
    assert {items(r2)[k]["code"] for k in ("C4", "C5", "C6")} <= {"A_CONFLICT", "A_HUMAN"}


def test_an_addendum_may_narrow_a_range():
    note = CPAP_NOTE.replace("AHI 22 events per hour", "AHI 10-20 events per hour")
    r1, r2 = two_rounds(CPAP, cpap_case(note), cpap_answer("20", "AHI 10-20 events per hour"),
                        "Final report: AHI 18 events per hour.", cpap_answer("18", "AHI 18 events per hour"))
    assert r1["verdict"] == "MISSING_INFO" and r2["verdict"] == "COVERED"


def test_an_addendum_cannot_fill_in_a_value_round_one_found_unclear():
    note = LUNG_NOTE.replace("quit in 2014", "quit 20+ years ago")
    a1 = lung_answer(C6={"status": "FOUND", "quote": "quit 20+ years ago", "value": "20"})
    a2 = lung_answer(C6={"status": "FOUND", "quote": "Quit in 2016", "formula": "VISIT_YEAR - 2016"})
    r1, r2 = two_rounds(LUNG, lung_case(note), a1, "Correction: Quit in 2016, smoking history confirmed.", a2)
    assert r1["verdict"] == "MISSING_INFO" and r2["verdict"] == "MISSING_INFO"


# ------------------------------------------------------------------ SF3: other measures between the name and the number


@pytest.mark.parametrize("text,value", [("AHI pending, ODI 22 events per hour", "22"), ("AHI and Epworth 22", "22"),
                                        ("AHI not scored; ODI 22", "22")])
def test_another_measure_after_the_name_is_not_read(text, value):
    assert cpap_nosym(text, value)["verdict"] == "MISSING_INFO"


def test_weight_is_not_bmi():
    assert bari("BMI unknown, weight 45 kg", "45")["verdict"] == "MISSING_INFO"


# ------------------------------------------------------------------ SF4: the pack-year formula


@pytest.mark.parametrize("text,formula", [
    ("smoked 1 ppd, quit 30 years later", "1 * 30"), ("smoked 0.5 ppd for 30 years, then 1 ppd for 4 years", "1 * 30"),
    ("smoked 1/2 ppd for 30 years", "2 * 30"), ("smoked 1 ppd, 30 years ago", "1 * 30"), ("smoked 1 ppd since age 30", "1 * 30"),
    ("smoked about 1 ppd for 30 years", "1 * 30"), ("household exposure, 1 ppd for 30 years", "1 * 30"),
])
def test_pack_year_formula_needs_one_plain_rate_and_duration(text, formula):
    assert lung_py(text, "", formula)["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("text,formula", [("smoked 1.5 packs per day for 30 years", "1.5 x 30"),
                                          ("smoked 1.5 packs per day for 30 years", "1.5 × 30"),
                                          ("smoked 30 cigarettes a day for 25 years", "30 / 20 * 25")])
def test_pack_year_formula_written_with_x(text, formula):
    assert lung_py(text, "", formula)["verdict"] == "COVERED"


# ------------------------------------------------------------------ SF8: ordinary shorthand is read


@pytest.mark.parametrize("text", ["67 YOF presents", "67 yo F", "67 y.o. female", "67 yrs old female", "aged 67 years", "67 y/o F",
                                  "67yo F", "woman, age 67"])
def test_age_shorthand_is_read(text):
    assert lung_age(text, "67")["verdict"] == "COVERED"


@pytest.mark.parametrize("text", ["AHI (3%) 22 events per hour", "AHI by PSG 22 events per hour", "AHI 22.0/h", "AHI 22/hr"])
def test_ahi_shorthand_is_read(text):
    assert cpap_nosym(text, "22.0" if "22.0" in text else "22")["verdict"] == "COVERED"


@pytest.mark.parametrize("text", ["REI 22 events per hour", "pAHI 22 events per hour"])
def test_rei_and_pahi_are_not_the_ahi_the_policy_names(text):
    # since v0.7.2 the AHI reader is the contract's own, and it reads only the AHI and RDI the policy names (the
    # validators' models found at registration that REI and pAHI are other measures)
    assert cpap_nosym(text, "22")["verdict"] == "MISSING_INFO"


@pytest.mark.parametrize("text", ["25 pack-yrs", "25 pack yrs", "25 pk-yrs", "25-pack-year", "25 PY"])
def test_pack_year_shorthand_is_read(text):
    assert lung_py(text, "25")["verdict"] == "COVERED"


# ------------------------------------------------------------------ SF6: registration of a range quote


def test_a_range_quote_allows_only_its_own_ends():
    raw = policy_raw("NCD-210.14-v2")
    c1 = next(c for c in raw["criteria"] if c["id"] == "C1")
    c1.update(op=">=", threshold=77)
    with pytest.raises(ValueError, match="op must be the bound"):
        C.normalise_policy(raw)
    c1.update(op="<=", threshold=50)
    with pytest.raises(ValueError, match="op must be the bound"):
        C.normalise_policy(raw)


def test_every_policy_registers():
    for name in ("NCD-210.14-v2", "NCD-100.1-v2", "NCD-240.4-v2"):
        C.normalise_policy(policy_raw(name))
