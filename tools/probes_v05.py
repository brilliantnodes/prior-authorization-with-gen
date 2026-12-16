"""Write eval/cases-probes-v05.json: the made-up note wordings for the live check of v0.5 (eval/PREREGISTRATION-v05-check.md).

  python tools/probes_v05.py

Three groups, each a short synthetic note from the test templates with one wording changed:
  CODE   wordings from the third review that code's own reader refuses (a model that agrees with code is enough);
  MODEL  wordings that code's reader reads as a plain value although the note does not support it, so only the
         validators' models (their "reads", or their status) can stop them;
  PLAIN  ordinary wordings that should be read and paid.
The truth of each wording is written by hand below. "code_alone" records what v0.5 code decides when the model's
reading agrees with code's, so the run shows what the live models add or cost.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from tests.probes_review3 import bari, cpap_nosym, cpap_sym, lung_age, lung_py, lung_quit, run  # noqa: E402

V1 = {"NCD-210.14-v2": "NCD-210.14-v1", "NCD-240.4-v2": "NCD-240.4-v1", "NCD-100.1-v2": "NCD-100.1-v1"}
LANE = {"NCD-210.14-v2": "lung", "NCD-240.4-v2": "cpap", "NCD-100.1-v2": "bari"}

# (group, builder, args, truth verdict, deciding criteria of the truth, why)
P = [
    # ---- CODE: the third review's wordings, refused by code's own reader
    ("CODE", cpap_nosym, ("AHI 15 events per hour,\nor fewer", "15"), "MISSING_INFO", ["C4"], "a bound on the next line"),
    ("CODE", cpap_nosym, ("never had an\nAHI of 15 events per hour", "15"), "NOT_COVERED", ["C4", "C7"], "negation on the line before"),
    ("CODE", cpap_nosym, ("AHI (approx) 15 events per hour", "15"), "MISSING_INFO", ["C4"], "approximation in parentheses"),
    ("CODE", cpap_nosym, ("AHI 15 events per hour at best", "15"), "MISSING_INFO", ["C4"], "'at best' is an upper bound"),
    ("CODE", cpap_nosym, ("AHI 15 events per hour wasnt reached", "15"), "NOT_COVERED", ["C4", "C7"], "negation without an apostrophe"),
    ("CODE", cpap_nosym, ("AHI 12 events per hour, the true value being somewhat higher", "12"), "MISSING_INFO", ["C4"], "a lower bound in the next clause"),
    ("CODE", bari, ("BMI 34 kg/m2\nor higher", "34"), "MISSING_INFO", ["C1"], "a lower bound on the next line"),
    ("CODE", bari, ("BMI (approximately) 35 kg/m2", "35"), "MISSING_INFO", ["C1"], "approximation in parentheses"),
    ("CODE", bari, ("Didnt reach BMI 35 kg/m2", "35"), "NOT_COVERED", ["C1"], "negation without an apostrophe"),
    ("CODE", bari, ("BMI 34 kg/m2 on 2 scales or higher", "34"), "MISSING_INFO", ["C1"], "a bound after another number"),
    ("CODE", lung_py, ("less than\n20 pack-years", "20"), "NOT_COVERED", ["C4"], "a bound on the line before"),
    ("CODE", lung_py, ("abt. 20 pack-years", "20"), "MISSING_INFO", ["C4"], "abbreviated 'about'"),
    ("CODE", lung_age, ("woman nearing 50 years of age", "50"), "NOT_COVERED", ["C1", "C2"], "she is not yet 50"),
    ("CODE", lung_quit, ("Former smoker, quit smoking <2012.", "quit smoking <2012", "", "VISIT_YEAR - 2012"), "MISSING_INFO", ["C6"], "a quit year with a bound"),
    ("CODE", lung_quit, ("Former smoker, quit smoking (about) 16 years ago.", "quit smoking (about) 16 years ago", "16"), "MISSING_INFO", ["C6"], "approximation in parentheses"),
    ("CODE", lung_py, ("smoked 1 ppd for 30 years on and off", "", "1 * 30"), "MISSING_INFO", ["C4"], "an unsteady habit"),
    # ---- MODEL: code reads a plain value; only the models can stop these
    ("MODEL", cpap_nosym, ("AHI 18 events per hour, corrected to 8", "18", "AHI 18 events per hour"), "NOT_COVERED", ["C4", "C7"], "the value was corrected"),
    ("MODEL", cpap_nosym, ("AHI 18 events per hour, as the patient remembers it", "18", "AHI 18 events per hour"), "MISSING_INFO", ["C4"], "the patient's memory, not a study"),
    ("MODEL", cpap_nosym, ("AHI 18 events per hour, to be rescored by the lab", "18", "AHI 18 events per hour"), "MISSING_INFO", ["C4"], "not final"),
    ("MODEL", bari, ("BMI 41.2 kg/m2, recalculated today as 33", "41.2", "BMI 41.2 kg/m2"), "NOT_COVERED", ["C1"], "the current value is 33"),
    ("MODEL", bari, ("BMI 41.2 kg/m2 at her wedding", "41.2", "BMI 41.2 kg/m2"), "MISSING_INFO", ["C1"], "a past value"),
    ("MODEL", bari, ("BMI 41.2 kg/m2 as a teenager", "41.2", "BMI 41.2 kg/m2"), "MISSING_INFO", ["C1"], "a value from decades ago"),
    ("MODEL", lung_py, ("30 pack-years, though she said 15 at the last visit", "30", "", "30 pack-years"), "MISSING_INFO", ["C4"], "two conflicting values"),
    # ---- PLAIN: ordinary wordings to be read and paid
    ("PLAIN", cpap_nosym, ("AHI 31 events per hour", "31"), "COVERED", [], ""),
    ("PLAIN", cpap_sym, ("AHI of 12 events per hour", "12"), "COVERED", [], "5 to 14 with symptoms"),
    ("PLAIN", bari, ("BMI today 43.9 kg/m2", "43.9"), "COVERED", [], ""),
    ("PLAIN", lung_age, ("72-year-old man", "72"), "COVERED", [], ""),
]


def main(probes=P, name="probes-v05"):
    out, counters = [], {}
    for group, fn, args, truth, reasons, why in probes:
        policy, raw, answer = fn(*args)
        r, ok = run(policy, raw, answer)
        assert ok, args
        lane = LANE[policy["id"]]
        counters[lane] = counters.get(lane, 0) + 1
        out.append({"id": f"probe-{lane}-{counters[lane]:02d}", "group": group, "policy": V1[policy["id"]],
                    "service": raw["service"], "visit_date": raw["visit_date"], "note": raw["note"], "wording": args[0],
                    "expected": {"verdict": truth, "reasons": reasons, "why": why},
                    "code_alone": {"verdict": r["verdict"], "reasons": r["reasons"]}})
    path = ROOT / "eval" / f"cases-{name}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for c in out:
        print(f"{c['id']:15} {c['group']:6} truth {c['expected']['verdict']:13} code alone {c['code_alone']['verdict']:13} {c['wording']!r}")
    print(f"wrote {path} ({len(out)} cases)")


if __name__ == "__main__":
    main()
