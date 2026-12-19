"""web/src/data-v081.json: the v0.8 samples with two expected verdicts corrected after the v0.8.0 live check
(pa-v08-live-1, 19 Dec 2026). dev-cpap-04 and dev-cpap-06 never state a clinical evaluation (history and examination),
which NCD 240.4 needs (criterion C2); the validators answered NOT_DOCUMENTED and the cases asked for an addendum. Our
label (COVERED) was wrong, not the answer. The notes are unchanged; they now show the addendum path on the try page."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "web/src/data-v08.json").read_text())
for s in d["samples"]:
    if s["id"] in ("dev-cpap-04", "dev-cpap-06"):
        s["expected"] = "MISSING_INFO"
        s["expected_reasons"] = ["C2"]
        s["title"] = s["title"] + " (no clinical evaluation written: addendum)"
(ROOT / "web/src/data-v081.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
