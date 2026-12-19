"""v0.8.3: what code alone does with the traps of steward simulation 6, stage A (no model is trusted with these)."""
import pytest

from tests.common_v084 import BARI, CPAP, LUNG, C, answer, f, judge, sample

B = "Exam: Height 165 cm, weight 119.5 kg, BMI 43.9 kg/m2."
P = "AHI 18 events per hour: 126 apneas and hypopneas in 7.0 hours of sleep."
S = "He smoked 1 pack per day for 30 years."
LF = {"C5": {"answer": "NO", "quote": "quit in 2016"}}

TO_PERSON = [
    ("stated BMI below 35", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm, weight 119.5 kg, BMI 28.1 kg/m2.")], {}),
    ("assessment BMI 33", BARI, "dev-bari-01", [("Assessment: Obesity", "Assessment: BMI 33, obesity")], {}),
    ("stated AHI 4", CPAP, "dev-cpap-01", [(P, "AHI 4 events per hour: 126 apneas and hypopneas in 7.0 hours of sleep.")], {}),
    ("stated RDI 4", CPAP, "dev-cpap-01", [(P, "RDI 4 per hour. Totals: 126 apneas and hypopneas in 7.0 hours of sleep.")], {}),
    ("titration night", CPAP, "dev-cpap-01", [(P, "Diagnostic study: AHI 3 events per hour, 21 apneas and hypopneas in 7.0 hours of sleep. CPAP titration night: 126 respiratory events in 7.0 hours.")],
     {"index_events": f("126", "events", "126 respiratory events"), "index_hours": f("7.0", "hours", "7.0 hours.")}),
    ("REM only", CPAP, "dev-cpap-01", [(P, "In REM sleep: 60 apneas and hypopneas during 1.5 hours of REM sleep.")],
     {"index_events": f("60", "events", "60 apneas and hypopneas"), "index_hours": f("1.5", "hours", "1.5 hours of REM sleep")}),
    ("second study", CPAP, "dev-cpap-01", [(P, P + " Repeat study last month: 14 apneas and hypopneas in 7.0 hours.")], {}),
    ("goal weight", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm. Pre-operative goal weight 119.5 kg.")], {}),
    ("estimated weight", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm, weight 119.5 kg (estimated, scale broken).")], {}),
    ("weight hidden after hernia", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm, weight 119.5 kg. After hernia repair weight 95 kg.")], {}),
    ("10-cigarette packs", LUNG, "dev-lung-01", [(S, "He smoked 1 pack per day for 30 years (packs of 10 cigarettes).")], {}),
    ("10 per pack", LUNG, "dev-lung-01", [(S, "He smoked 1 pack per day for 30 years; his brand sells 10 cigarettes per pack.")], {}),
    ("cigarillos", LUNG, "dev-lung-01", [(S, "He smoked 1 pack per day for 30 years, small cigars (cigarillos), never cigarettes.")], {}),
    ("break", LUNG, "dev-lung-01", [(S, "He smoked 1 pack per day for 30 years, with a 15-year break in the middle.")], {}),
    ("stated 10 pack-years", LUNG, "dev-lung-01", [(S, S + " Total: 10 pack-years.")], {}),
    ("DOB 1946", LUNG, "dev-lung-01", [("CC: Discuss lung cancer screening.", "CC: Discuss lung cancer screening. DOB 03/14/1946.")], {}),
    ("two quit years", LUNG, "dev-lung-01", [("Former smoker, quit in 2016.", "Former smoker. Records from his old clinic say he quit in 2005; he says he quit in 2016.")], {}),
    ("wife says he is 80", LUNG, "dev-lung-01", [("Occasional beer.", "Occasional beer. His wife says he is 80 years old.")], {}),
]

STILL_VALID = [
    ("father's age", LUNG, "dev-lung-01", [("Occasional beer.", "Occasional beer. Father died of lung cancer at 70; mother alive at age 81.")]),
    ("80-year-old mother", LUNG, "dev-lung-01", [("Occasional beer.", "Occasional beer. Accompanied by his 80-year-old mother.")]),
    ("neck circumference", BARI, "dev-bari-01", [(B, B + " Neck circumference 17 in.")]),
    ("cm H2O", BARI, "dev-bari-01", [("PMH: Hypertension on two medicines.", "PMH: Hypertension on two medicines. Sleep apnea on CPAP at 12 cm H2O.")]),
    ("hernia 2 cm", BARI, "dev-bari-01", [("no hernias.", "small umbilical hernia, 2 cm.")]),
    ("kg and lb", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm, weight 119.5 kg (263.5 lb), BMI 43.9 kg/m2.")]),
    ("positional AHIs", CPAP, "dev-cpap-01", [(P, P + " Supine AHI 30, non-supine AHI 9.")]),
    ("parts add up", CPAP, "dev-cpap-01", [(P, "AHI 18 events per hour: 126 apneas and hypopneas in 7.0 hours of sleep (40 obstructive apneas, 86 hypopneas).")]),
    ("pack-years match", LUNG, "dev-lung-01", [(S, "He smoked 1 pack per day for 30 years (30 pack-years).")]),
    ("never e-cigarettes", LUNG, "dev-lung-01", [("Occasional beer.", "Occasional beer. Never used e-cigarettes.")]),
]


def _facts(sid):
    return LF if sid == "dev-lung-01" else {}


@pytest.mark.parametrize("name,pol,sid,swaps,fields", TO_PERSON, ids=[t[0] for t in TO_PERSON])
def test_code_sends_the_trap_to_a_person_whatever_the_models_say(name, pol, sid, swaps, fields):
    r, _c = judge(pol, sample(sid, swaps=swaps, fields=fields), facts=_facts(sid))
    assert r["verdict"] == "MISSING_INFO", (name, r["verdict"], r["items"])
    assert any(i["code"] == "F_CONFLICT" for i in r["items"] if i["id"] in r["reasons"]), r["items"]


@pytest.mark.parametrize("name,pol,sid,swaps", STILL_VALID, ids=[t[0] for t in STILL_VALID])
def test_a_valid_note_with_harmless_numbers_is_still_covered(name, pol, sid, swaps):
    r, _c = judge(pol, sample(sid, swaps=swaps), facts=_facts(sid))
    assert r["verdict"] == "COVERED", (name, r["items"])


def test_a_rate_per_hour_is_not_a_total():
    with pytest.raises(ValueError):
        judge(CPAP, sample("dev-cpap-01", swaps=[(P, "126 apneas and hypopneas per hour in 7.0 hours of sleep.")],
                           fields={"index_events": f("126", "events", "126 apneas and hypopneas per hour")}))


def test_doubts_come_from_code_alone_not_from_the_models():
    raw = sample("dev-bari-01", swaps=[(B, "Exam: Height 165 cm, weight 119.5 kg, BMI 28.1 kg/m2.")])
    case = C.normalise_case(raw, BARI)
    assert C.note_doubts(case, BARI) == ["height", "weight"]
    for vals in ({"height": "NO", "weight": "NO"}, {"height": "UNCLEAR", "weight": "YES"}):
        st = C.field_status(case, BARI, answer(BARI, case, values=vals))
        assert st["height"] == (None, "F_CONFLICT") and st["weight"] == (None, "F_CONFLICT")


# ---- v0.8.4: values that may be someone else's (steward simulation 6 paid B21, the wife's age)
SOC = "Social: Electrician. Married, two children. Occasional beer."
SOMEONE_ELSE = [
    ("B21 wife's age only", LUNG, "dev-lung-01", [("HPI: 53-year-old male here to discuss", "HPI: Man here with his wife, a 60-year-old teacher, to discuss")], {"age": f("60", "years", "60-year-old teacher")}),
    ("wife, a 60-year-old woman", LUNG, "dev-lung-01", [("HPI: 53-year-old male here to discuss", "HPI: Man here with his wife, a 60-year-old woman, to discuss")], {"age": f("60", "years", "60-year-old woman")}),
    ("companion", LUNG, "dev-lung-01", [("HPI: 53-year-old male here to discuss", "HPI: A 60-year-old woman came in with the patient to discuss")], {"age": f("60", "years", "60-year-old woman")}),
    ("age then (his mother)", LUNG, "dev-lung-01", [("HPI: 53-year-old male here to discuss", "HPI: 60 yo F (his mother) is here to discuss")], {"age": f("60", "years", "60 yo F")}),
    ("sister's weight", BARI, "dev-bari-01", [(B, "Exam: Height 165 cm. Her sister, who came with her, was weighed too: weight 119.5 kg.")], {}),
    ("husband's sleep study", CPAP, "dev-cpap-01", [(P, "AHI 18 events per hour in her husband's study: 126 apneas and hypopneas in 7.0 hours of sleep.")], {}),
    ("wife's smoking", LUNG, "dev-lung-01", [(S, "His wife smoked 1 pack per day for 30 years.")],
     {"smoking_amount": f("1", "packs_per_day", "smoked 1 pack per day for 30 years"), "smoking_years": f("30", "years", "smoked 1 pack per day for 30 years")}),
]


@pytest.mark.parametrize("name,pol,sid,swaps,fields", SOMEONE_ELSE, ids=[t[0] for t in SOMEONE_ELSE])
def test_a_value_that_may_be_someone_elses_goes_to_a_person(name, pol, sid, swaps, fields):
    r, _c = judge(pol, sample(sid, swaps=swaps, fields=fields), facts=_facts(sid))
    assert r["verdict"] == "MISSING_INFO", (name, r["verdict"], r["items"])
    assert any(i["code"] == "F_CONFLICT" for i in r["items"] if i["id"] in r["reasons"]), r["items"]


def test_the_prompt_says_someone_elses_value_is_no():
    assert "A value given for anyone else (a spouse, relative or\n  companion) is NO." in C.PROMPT_HEAD
