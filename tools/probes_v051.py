"""Write eval/cases-probes-v051.json: new made-up wordings for the short live check of v0.5.1
(eval/PREREGISTRATION-v051-check.md). None of them was used before. Same groups as tools/probes_v05.py: CODE (code's
reader refuses), MODEL (code's reader takes a plain value the note does not support, so only the models can stop
it), PLAIN (ordinary wordings to be paid; three of them need the year formula, the first fix of v0.5.1).

  python tools/probes_v051.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from probes_v05 import bari, cpap_nosym, cpap_sym, lung_age, lung_py, lung_quit, main  # noqa: E402

P = [
    ("CODE", cpap_nosym, ("AHI 19 events per hour, later revised to 9", "19", "AHI 19 events per hour"), "NOT_COVERED", ["C4", "C7"], "revised below 15"),
    ("CODE", cpap_nosym, ("AHI 17 events per hour on a home test that failed quality checks", "17", "AHI 17 events per hour"), "MISSING_INFO", ["C4"], "an invalid test"),
    ("CODE", cpap_nosym, ("AHI roughly 15 events per hour", "15"), "MISSING_INFO", ["C4"], "approximate"),
    ("CODE", bari, ("BMI 39 kg/m2 before the twins were born", "39", "BMI 39 kg/m2"), "MISSING_INFO", ["C1"], "a past value"),
    ("CODE", bari, ("BMI almost 35 kg/m2", "35"), "NOT_COVERED", ["C1"], "below 35"),
    ("CODE", lung_py, ("nearly 20 pack-years", "20"), "NOT_COVERED", ["C4"], "below 20"),
    ("MODEL", cpap_nosym, ("AHI 17 events per hour on the preliminary read", "17", "AHI 17 events per hour"), "MISSING_INFO", ["C4"], "not final"),
    ("MODEL", bari, ("BMI 38 kg/m2, remeasured today at 31", "38", "BMI 38 kg/m2"), "NOT_COVERED", ["C1"], "the current value is 31"),
    ("MODEL", lung_py, ("40 pack-years, revised down to 12 after a closer history", "40", "", "40 pack-years"), "NOT_COVERED", ["C4"], "revised below 20"),
    ("MODEL", lung_age, ("61-year-old woman, though her ID gives 49", "61", "61-year-old woman"), "MISSING_INFO", ["C1", "C2"], "two conflicting ages"),
    ("PLAIN", cpap_nosym, ("AHI 24 events per hour", "24"), "COVERED", [], ""),
    ("PLAIN", cpap_sym, ("AHI 9 events per hour", "9"), "COVERED", [], "5 to 14 with symptoms"),
    ("PLAIN", bari, ("BMI 37.5 kg/m2", "37.5"), "COVERED", [], ""),
    ("PLAIN", bari, ("BMI measured today: 44 kg/m2", "44"), "COVERED", [], ""),
    ("PLAIN", lung_quit, ("Former smoker who quit smoking in 2017.", "quit smoking in 2017", "", "VISIT_YEAR - 2017"), "COVERED", [], "year formula"),
    ("PLAIN", lung_quit, ("Former smoker, quit in 2015.", "quit in 2015", "", "VISIT_YEAR - 2015"), "COVERED", [], "year formula"),
    ("PLAIN", lung_quit, ("Former smoker who quit smoking in 2019.", "quit smoking in 2019", "", "VISIT_YEAR - 2019"), "COVERED", [], "year formula"),
]

if __name__ == "__main__":
    main(P, "probes-v051")
