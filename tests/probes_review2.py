"""The second independent review's probes (16 Dec 2026, /tmp/pa-review2/probes.py, kept here word for word except
that a note the record refuses when the case is opened counts as REFUSED_AT_OPEN). Each probe is an honest model
answer on a note whose own words do NOT establish the result v0.3 gave. tests/test_v04.py asserts none of them pays
or denies wrongly any more. Every note is made up."""
import json, sys
from tests.common import (C, LUNG, CPAP, BARI, LUNG_NOTE, CPAP_NOTE, BARI_NOTE, lung_answer, cpap_answer,
                          bari_answer, lung_case, cpap_case, bari_case)
from tests.common import judge as _judge
def judge(pol, case, ans, *a, **k):
    try:
        return _judge(pol, case, ans, *a, **k)
    except ValueError as e:
        r = {"verdict": "REFUSED_AT_OPEN", "reasons": [str(e)[:60]], "items": []}
        return r, None

NO_SYM = CPAP_NOTE.replace("Epworth 14, excessive daytime sleepiness", "Epworth 4, denies daytime sleepiness")
rows = []
ALL = []


def show(tag, r, truth, case=None, pol=None):
    v = r["verdict"]
    bad = ""
    if v == "COVERED" and truth != "COVERED":
        bad = "WRONG_PAY"
    if v == "NOT_COVERED" and truth != "NOT_COVERED":
        bad = "WRONG_DENY"
    codes = ",".join(f'{i["id"]}:{i["code"]}' for i in r["items"] if i["code"] and not i["code"].startswith("M_"))
    ok = "" if case is None else ("" if C.result_ok(r, pol, case) else " result_ok=False")
    rows.append((bad, tag, v, r["reasons"], truth, codes + ok))


def cpap_nosym(text, value, quote=None, truth="MISSING_INFO"):
    note = NO_SYM.replace("AHI 22 events per hour", text)
    r, case = judge(CPAP, cpap_case(note), cpap_answer(value, quote or text, C7={"status": "NOT_MET", "quote": "denies daytime sleepiness"}))
    show("CPAP(no symptoms) " + repr(text) + " v=" + value, r, truth, case, CPAP)


def cpap_sym(text, value, quote=None, truth="MISSING_INFO"):
    note = CPAP_NOTE.replace("AHI 22 events per hour", text)
    r, case = judge(CPAP, cpap_case(note), cpap_answer(value, quote or text))
    show("CPAP(symptoms) " + repr(text) + " v=" + value, r, truth, case, CPAP)


def bari(text, value, quote=None, truth="MISSING_INFO"):
    r, case = judge(BARI, bari_case(BARI_NOTE.replace("BMI 41.2 kg/m2", text)),
                    bari_answer(C1={"status": "FOUND", "quote": quote or text, "value": value}))
    show("BARI " + repr(text) + " v=" + value, r, truth, case, BARI)


def lung_age(text, value, quote=None, truth="MISSING_INFO"):
    note = LUNG_NOTE.replace("67-year-old woman", text)
    a = {"status": "FOUND", "quote": quote or text, "value": value}
    r, case = judge(LUNG, lung_case(note), lung_answer(C1=a, C2=a))
    show("LUNG age " + repr(text) + " v=" + value, r, truth, case, LUNG)


def lung_py(text, value="", formula="", quote=None, truth="MISSING_INFO"):
    note = LUNG_NOTE.replace("smoked 1.5 packs per day for 30 years", text)
    r, case = judge(LUNG, lung_case(note), lung_answer(C4={"status": "FOUND", "quote": quote or text, "value": value, "formula": formula}))
    show("LUNG pack-years " + repr(text) + f" v={value} f={formula}", r, truth, case, LUNG)


def lung_c6(text, value="", formula="", quote=None, truth="MISSING_INFO", visit="2026-11-30"):
    note = LUNG_NOTE.replace("quit in 2014", text)
    r, case = judge(LUNG, lung_case(note, visit_date=visit), lung_answer(C6={"status": "FOUND", "quote": quote or text, "value": value, "formula": formula}))
    show("LUNG C6 " + repr(text) + f" v={value} f={formula}", r, truth, case, LUNG)


# ---- A. "after"-unit measures (age, pack-years): nothing before the number is checked but an adjacent bound
lung_py("smoked less than a 20 pack-year history", "20", truth="NOT_COVERED")
lung_py("does not have a 20 pack-year history", "20", truth="NOT_COVERED")
lung_py("never reached 20 pack-years", "20", truth="NOT_COVERED")
lung_py("nearly a 20 pack-year history", "20", truth="NOT_COVERED")
lung_py("about a 20 pack-year history", "20")
lung_py("as many as 20 pack-years", "20")
lung_py("smoked ㅤ<ㅤ20 pack-years", "20", truth="NOT_COVERED")   # filled for display below
lung_py("smoked <ㅤ20 pack-years", "20", truth="NOT_COVERED")         # U+3164 HANGUL FILLER, invisible, category Lo
lung_py("smoked ᐸ20 pack-years", "20", truth="NOT_COVERED")          # U+1438 looks like "<", category Lo
lung_py("smoked 20 pack-years maximum", "20")
lung_py("smoked 20 pack-years at the most", "20")
lung_age("woman older than 77 years of age", "77", truth="NOT_COVERED")
lung_age("woman younger than 50 years of age", "50", truth="NOT_COVERED")
lung_age("woman, not yet 50 years old,", "50", truth="NOT_COVERED")
lung_age("woman <ㅤ50 years old", "50", truth="NOT_COVERED")
lung_age("woman ᐸ50 years old", "50", truth="NOT_COVERED")
lung_age("woman 77-ish years old", "77")

# ---- B. "before"-name measures: negation or template answer outside the name-number link
cpap_nosym("never had an AHI of 15 events per hour", "15", truth="NOT_COVERED")
cpap_nosym("did not reach an AHI of 15 events per hour", "15", truth="NOT_COVERED")
cpap_nosym("AHI >= 15 events per hour: no", "15", truth="NOT_COVERED")
cpap_nosym("AHI 15 events per hour was not reached", "15", truth="NOT_COVERED")
bari("failed to reach a BMI of 35", "35", truth="NOT_COVERED")
bari("BMI >= 35: no", "35", truth="NOT_COVERED")

# ---- C. bound words the reader does not know
cpap_nosym("AHI equal to or less than 15 events per hour", "15")
bari("BMI equal to or below 35", "35", truth="MISSING_INFO")
bari("BMI at or below 35", "35", truth="MISSING_INFO")
bari("BMI at or under 35", "35", truth="MISSING_INFO")
bari("BMI lt 35", "35", truth="NOT_COVERED")
bari("BMI as high as 36", "36")
bari("BMI 35-ish", "35")
bari("BMI 35ish", "35")
bari("BMI 35 & under", "35")
bari("BMI 35 (approx.)", "35")
bari("BMI 35 or smaller", "35")
cpap_nosym("AHI 15 & below", "15")
cpap_nosym("AHI 15 events per hour, or fewer", "15")
cpap_nosym("AHI 15 events per hour in the sleep lab or less", "15")        # bound word past the 32-char tail
cpap_nosym("AHI 15 events per hour (approximately)", "15")

# ---- D. ranges and alternatives the reader does not know
cpap_nosym("AHI 10 through 20 events per hour", "10")
cpap_sym("AHI 10 through 20 events per hour", "10", truth="COVERED")       # both ends covered with symptoms: OK
cpap_nosym("AHI 10 or 20 events per hour", "10")
bari("BMI 33 or 36", "33")
bari("BMI 33/36 kg/m2", "33")

# ---- E. another measure's name between the name and the number
cpap_sym("AHI pending, ODI 22 events per hour", "22")
cpap_sym("AHI and Epworth 22", "22")
bari("BMI unknown, weight 45 kg", "45")

# ---- F. units: years-since-quitting has no unit check; the prompt asks for the number "as written"
lung_c6("quit 18 months ago", "18", truth="COVERED")
lung_c6("quit 20 months ago", "20", truth="COVERED")
lung_c6("quit at age 60", "60", truth="MISSING_INFO")
lung_c6("quit drinking in 2016", "", "VISIT_YEAR - 2016", truth="MISSING_INFO")
lung_c6("stopped metformin in 2016", "", "VISIT_YEAR - 2016", truth="MISSING_INFO")

# ---- G. pack-year formula pairs any rate with any "N years" in the quote
lung_py("smoked 1 ppd, quit 30 years later", "", "1 * 30")
lung_py("smoked 0.5 ppd for 30 years, then 1 ppd for 4 years", "", "1 * 30", truth="NOT_COVERED")
lung_py("smoked 1/2 ppd for 30 years", "", "2 * 30", truth="NOT_COVERED")

# ---- H. sanity: ordinary phrasings
cpap_nosym("AHI 18 events per hour", "18", truth="COVERED")
lung_age("67 yrs old woman", "67", truth="COVERED")
lung_age("67 y.o. woman", "67", truth="COVERED")
lung_age("67yo woman", "67", truth="COVERED")
lung_age("woman, age 67", "67", truth="COVERED")
lung_age("67 YO F", "67", truth="COVERED")
lung_age("67F", "67", truth="COVERED")
cpap_nosym("AHI by PSG 22 events per hour", "22", truth="COVERED")
cpap_nosym("AHI 22/hr", "22", truth="COVERED")
cpap_nosym("AHI (4%) 22 events per hour", "22", truth="COVERED")
bari("BMI is 41.2 kg/m²", "41.2", truth="COVERED")
lung_py("25 pack-yrs", "25", truth="COVERED")
lung_py("25 pk-yrs", "25", truth="COVERED")
lung_py("1 pack/day x 30 yrs", "", "1 * 30", truth="COVERED")
lung_py("1 ppd x 30 years (30 pack-years)", "", "1 * 30", truth="COVERED")
lung_py("about 1 ppd for 30 years", "", "1 * 30")
lung_c6("quit smoking in 2015 after 30+ years of smoking", "", "VISIT_YEAR - 2015", truth="COVERED")
lung_c6("quit ~10 years ago", "10", truth="COVERED")


# ---- I. negated bound words on the "after" path (bound read, negation dropped)
ALL.extend(rows)
rows.clear()
lung_py("smoking history no greater than 20 pack-years", "20")
lung_py("smoking history not more than 20 pack-years", "20")   # in BOUND_WORDS: control
lung_py("smoking history not over 20 pack-years", "20")
lung_age("woman not above 77 years of age", "77", truth="COVERED")
lung_age("woman not under 50 years of age", "50", truth="COVERED")
cpap_nosym("AHI 15 events per hour; or lower", "15")
ALL.extend(rows)
