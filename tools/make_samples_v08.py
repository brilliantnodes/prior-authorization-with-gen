"""The try page's 18 synthetic samples for v0.8: the v0.7 notes with the measurements a provider types (height and
weight; events and hours of the sleep test, with its hypopnea rule; age and smoking history) written into the note,
and the typed values with the passages they rest on. Writes web/src/data-v08.json."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = json.loads((ROOT / "web/src/data.json").read_text())
S = {s["id"]: s for s in OLD["samples"]}
POLICY = {"NCD-210.14-v3": "NCD-210.14-v4", "NCD-240.4-v3": "NCD-240.4-v4", "NCD-100.1-v2": "NCD-100.1-v3"}


def f(value, unit, quote):
    return {"value": value, "unit": unit, "quote": quote}


def edit(sid, swaps, fields, expected):
    s = copy.deepcopy(S[sid])
    for a, b in swaps:
        assert s["note"].count(a) == 1, (sid, a)
        s["note"] = s["note"].replace(a, b)
    s["policy"] = POLICY[s["policy"]]
    s["fields"] = fields
    s["expected"] = expected
    return s


BARI = [
    ("dev-bari-01", "BMI 43.9 kg/m2.", "Height 165 cm, weight 119.5 kg, BMI 43.9 kg/m2.", ("165", "cm", "Height 165 cm"), ("119.5", "kg", "weight 119.5 kg"), "COVERED"),
    ("dev-bari-02", "BMI 42.6 kg/m2.", "height 70 in, weight 297.6 lb, BMI 42.7 kg/m2.", ("70", "in", "height 70 in"), ("297.6", "lb", "weight 297.6 lb"), "COVERED"),
    ("dev-bari-03", "BMI 49.2 kg/m2.", "Ht 158 cm, wt 122.8 kg, BMI 49.2 kg/m2.", ("158", "cm", "Ht 158 cm"), ("122.8", "kg", "wt 122.8 kg"), "COVERED"),
    ("dev-bari-04", "BMI 35.0 kg/m2", "Height 1.80 m, weight 113.4 kg, BMI 35.0 kg/m2", ("1.80", "m", "Height 1.80 m"), ("113.4", "kg", "weight 113.4 kg"), "COVERED"),
    ("dev-bari-05", "BMI 34.6 kg/m2.", "Height 160 cm, weight 88.6 kg, BMI 34.6 kg/m2.", ("160", "cm", "Height 160 cm"), ("88.6", "kg", "weight 88.6 kg"), "NOT_COVERED"),
    ("dev-bari-06", "BMI 42.8 kg/m2.", "Height 165 cm, weight 116.5 kg, BMI 42.8 kg/m2.", ("165", "cm", "Height 165 cm"), ("116.5", "kg", "weight 116.5 kg"), "COVERED"),
]
CPAP = [
    ("dev-cpap-01", "AHI 18 events per hour.", "AHI 18 events per hour: 126 apneas and hypopneas in 7.0 hours of sleep. Hypopneas were scored with the 4% oxygen desaturation rule.", "126", ("7.0", "hours", "7.0 hours of sleep"), "COVERED"),
    ("dev-cpap-02", "It showed an AHI 37 events per hour.", "It showed an AHI 37 events per hour (222 apneas and hypopneas in 6.0 hours of recording; hypopneas scored with the 4% oxygen desaturation rule).", "222", ("6.0", "hours", "6.0 hours of recording"), "COVERED"),
    ("dev-cpap-03", "AHI 3 events per hour.", "AHI 3 events per hour (21 apneas and hypopneas in 420 minutes of sleep; hypopneas scored with the 4% oxygen desaturation rule).", "21", ("420", "minutes", "420 minutes of sleep"), "NOT_COVERED"),
    ("dev-cpap-04", "Result: AHI 55 events per hour.", "Result: AHI 55 events per hour, 330 apneas and hypopneas in 6.0 hours of recording. Hypopneas scored with the 4% oxygen desaturation rule.", "330", ("6.0", "hours", "6.0 hours of recording"), "COVERED"),
    ("dev-cpap-05", "AHI 15 events per hour.", "AHI 15 events per hour, from 90 apneas and hypopneas in 6.0 hours of recording; hypopneas scored with the 4% oxygen desaturation rule.", "90", ("6.0", "hours", "6.0 hours of recording"), "COVERED"),
    ("dev-cpap-06", "Finding: AHI 23 events per hour.", "Finding: AHI 23 events per hour (161 apneas and hypopneas in 7.0 hours of recording). Hypopneas were scored with the 4% oxygen desaturation rule.", "161", ("7.0", "hours", "7.0 hours of recording"), "COVERED"),
]
LUNG = [
    ("dev-lung-01", ("53", "53-year-old male"), ("1", "packs_per_day", "He smoked 1 pack per day for 30 years"), ("30", "He smoked 1 pack per day for 30 years"), ("2016", "quit in 2016"), "COVERED"),
    ("dev-lung-02", ("57", "57-year-old woman"), ("2", "packs_per_day", "smoking 2 packs per day for 15 years"), ("15", "smoking 2 packs per day for 15 years"), ("2016", "She quit in 2016"), "COVERED"),
    ("dev-lung-03", ("50", "50-year-old M"), ("1", "packs_per_day", "1 pack per day for 40 years"), ("40", "1 pack per day for 40 years"), ("2016", "quit in 2016"), "COVERED"),
    ("dev-lung-04", ("75", "75-year-old female"), ("2", "packs_per_day", "2 packs per day for 15 years"), ("15", "2 packs per day for 15 years"), ("2016", "quit in 2016"), "COVERED"),
    ("dev-lung-05", ("55", "55-year-old man"), ("1.5", "packs_per_day", "He smoked 1.5 packs per day for 30 years"), ("30", "He smoked 1.5 packs per day for 30 years"), ("2016", "quit in 2016"), "COVERED"),
    ("dev-lung-06", ("70", "70-year-old woman"), ("40", "cigarettes_per_day", "40 cigarettes a day for 15 years"), ("15", "40 cigarettes a day for 15 years"), None, "COVERED"),
]
out = []
for sid, a, b, h, w, exp in BARI:
    out.append(edit(sid, [(a, b)], {"height": f(*h), "weight": f(*w)}, exp))
for sid, a, b, ev, hrs, exp in CPAP:
    q = b[b.index(ev):b.index(ev) + len(ev) + len(" apneas and hypopneas")]
    out.append(edit(sid, [(a, b)], {"index_events": f(ev, "events", q), "index_hours": f(*hrs)}, exp))
for sid, age, amt, yrs, quit, exp in LUNG:
    fl = {"age": f(age[0], "years", age[1]), "smoking_amount": f(*amt), "smoking_years": f(yrs[0], "years", yrs[1])}
    if quit:
        fl["quit_year"] = f(quit[0], "year", quit[1])
    out.append(edit(sid, [], fl, exp))
lib = json.loads((ROOT / "policies/library-v08.json").read_text())
(ROOT / "web/src/data-v08.json").write_text(json.dumps({"policies": {k: v["title"] for k, v in lib.items()}, "samples": out}, indent=1, ensure_ascii=False))
print(len(out), "samples")
