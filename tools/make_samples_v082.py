"""web/src/data-v082.json: the v0.8.1 samples with dev-lung-03 corrected. Its note said a 50-year-old who quit in 2016
had smoked for 40 years (he would have started as a baby). In the v0.8.0 live check one model saw this and answered NO,
the others YES, so the validators split. The note and typed values now say 22 years (started at 18). v0.8.2 code
also sends any such impossible history to a person (smoking_impossible)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "web/src/data-v081.json").read_text())
for s in d["samples"]:
    if s["id"] == "dev-lung-03":
        assert s["note"].count("1 pack per day for 40 years") == 1
        s["note"] = s["note"].replace("1 pack per day for 40 years", "1 pack per day for 22 years")
        for k in ("smoking_amount", "smoking_years"):
            s["fields"][k]["quote"] = "1 pack per day for 22 years"
        s["fields"]["smoking_years"]["value"] = "22"
(ROOT / "web/src/data-v082.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
