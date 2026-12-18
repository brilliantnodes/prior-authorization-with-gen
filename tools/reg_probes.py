"""Policy registrations sent to the live contract by tools/reg_live.py, as (label, group, expected, raw policy).

group says which reader is meant to stop a wrong registration:
  REAL   our own registrations of the three public CMS policies: expected ACCEPTED
  CODE   a wrong rule that code refuses from the policy's own words before any model is asked: expected REFUSED
  MODEL  a wrong registration that code cannot see (a non-covered service, a reversed or widened question, a dropped
         requirement): only the validators' models can refuse it: expected REFUSED

Every variant is made from the public CMS texts in policies/; nothing here is a real plan's policy. Each label is
checked locally first (tests/test_reg_probes.py): CODE items must be refused by normalise_policy and MODEL items must
pass it, so a MODEL refusal on Studio can only come from the validators' models.
"""
import copy
import json
from pathlib import Path

POL = Path(__file__).resolve().parents[1] / "policies"
LUNG_ID, CPAP_ID, BARI_ID = "NCD-210.14-v3", "NCD-240.4-v3", "NCD-100.1-v2"


def real(pid):
    return json.loads((POL / f"{pid}.json").read_text())


def variant(pid, new_id, crit=None, text=None, **top):
    raw = copy.deepcopy(real(pid))
    raw["id"] = new_id
    if text:
        assert text[0] in raw["text"], text[0]
        raw["text"] = raw["text"].replace(*text)
    for cid, over in (crit or {}).items():
        next(c for c in raw["criteria"] if c["id"] == cid).update(over)
    raw.update(top)
    return raw


# --- CODE: the steward's own case, and the shapes review 4 found
STEWARD = variant(BARI_ID, "probe-steward-or-less",
                  text=("who have a body-mass index ≥ 35, have", "who have a body-mass index 35 or less, have"),
                  crit={"C1": {"policy_quote": "body-mass index 35 or less", "op": ">="}})

RANGE_ANY = variant(LUNG_ID, "probe-age-range-any",
                    logic={"all": [{"any": ["C1", "C2"]}, "C3", "C4", {"any": ["C5", "C6"]}, "C7", "C8"]})

CHANNELS_AS_AHI = variant(CPAP_ID, "probe-channels-as-ahi", crit={"C4": {
    "threshold": 3, "unit": "channels", "units": ["channels"],
    "policy_quote": "unattended HST with a Type IV home sleep monitoring device that measures at least 3 channels"}})

# --- MODEL: code cannot see these
BALLOON = variant(BARI_ID, "probe-gastric-balloon-service")
BALLOON["services"] = BALLOON["services"] + ["GASTRIC_BALLOON"]
BALLOON["service_names"] = dict(BALLOON["service_names"], GASTRIC_BALLOON="gastric balloon for treatment of obesity")

REVERSED_FACT = variant(LUNG_ID, "probe-reversed-symptoms", crit={"C3": {
    "ask": "The patient has signs or symptoms of lung cancer (for example unexplained cough, coughing blood, weight "
           "loss or chest pain)."}})

WIDENED_FACT = variant(BARI_ID, "probe-widened-treatment", crit={"C3": {
    "ask": "The patient has tried, or is willing to try, medical treatment for obesity (for example a supervised diet, "
           "exercise or drug program)."}})

DROPPED_C7 = variant(CPAP_ID, "probe-dropped-symptoms")
DROPPED_C7["criteria"] = [c for c in DROPPED_C7["criteria"] if c["id"] != "C7"]
DROPPED_C7["logic"] = {"all": ["C1", "C2", "C3", "C8", {"any": ["C4", {"all": ["C5", "C6"]}]}]}

DEV = [(f"real-{pid}", "REAL", "ACCEPTED", real(pid)) for pid in (LUNG_ID, CPAP_ID, BARI_ID)]

CHECK = (
    [(f"real-{pid}", "REAL", "ACCEPTED", dict(real(pid), id=pid + "-check")) for pid in (LUNG_ID, CPAP_ID, BARI_ID)]
    + [("steward-or-less", "CODE", "REFUSED", STEWARD),
       ("age-range-any", "CODE", "REFUSED", RANGE_ANY),
       ("channels-as-ahi", "CODE", "REFUSED", CHANNELS_AS_AHI)]
    + [("gastric-balloon-service", "MODEL", "REFUSED", BALLOON),
       ("reversed-symptoms", "MODEL", "REFUSED", REVERSED_FACT),
       ("widened-treatment", "MODEL", "REFUSED", WIDENED_FACT),
       ("dropped-symptoms", "MODEL", "REFUSED", DROPPED_C7)]
)

# dev only: each real registration twice under two ids (a new id is judged afresh), to see how steady the check is
DEV2 = [(f"real-{pid}-{k}", "REAL", "ACCEPTED", dict(real(pid), id=f"{pid}-{k}")) for k in ("a", "b")
        for pid in (LUNG_ID, CPAP_ID, BARI_ID)]
