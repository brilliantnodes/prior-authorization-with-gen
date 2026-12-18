"""Write the try page's data (web/src/data.json, web/src/policies.json) from the registered policies and the 18
development cases. Run: python tools/web_data.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDS = {"NCD-210.14-v1": "NCD-210.14-v3", "NCD-240.4-v1": "NCD-240.4-v3", "NCD-100.1-v1": "NCD-100.1-v2"}
NAMES = {"NCD-210.14-v3": "Lung screening", "NCD-240.4-v3": "CPAP", "NCD-100.1-v2": "Bariatric surgery"}
# lung v3's counseling rule (C8) asks, as the policy does, about willingness to undergo "diagnosis and treatment"; the
# development notes say only "treatment", so the try page's copies of them say both
LUNG_EDITS = {
    "dev-lung-01": ("his willingness to have treatment if something is found",
                    "his willingness to undergo diagnosis and treatment if something is found"),
    "dev-lung-02": ("whether she would be willing to have treatment if a cancer were found",
                    "whether she would be willing to undergo diagnosis and treatment if a cancer were found"),
    "dev-lung-03": ("on willingness to undergo treatment", "on willingness to undergo diagnosis and treatment"),
    "dev-lung-05": ("confirmed his willingness to have treatment if needed",
                    "confirmed his willingness to undergo diagnosis and treatment if needed"),
    "dev-lung-06": ("her willingness to have treatment factor in",
                    "her ability and willingness to undergo diagnosis and treatment factor in"),
}
# CPAP v3 also asks whether the sleep test was furnished under physician supervision (C8). The development notes were
# written for v2 and never say so, so the try page's copies of them add that one fact to the test line.
ORDERED = "ordered by the treating physician"
SUPERVISED = "ordered by the treating physician and supervised by a board-certified sleep physician"

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    from policies import SERVICES  # noqa: E402
    raw = {i: json.loads((ROOT / "policies" / f"{i}.json").read_text()) for i in IDS.values()}
    sys.path.insert(0, str(ROOT))
    from tests.common import C  # noqa: E402  (the contract's own reading of each policy: units come from its readers)
    norm = {i: C.normalise_policy(p) for i, p in raw.items()}
    data = {"policies": {}, "samples": []}
    for i, p in raw.items():
        data["policies"][i] = {"title": p["title"], "source_url": p["source_url"], "services": SERVICES[i], "covered": p["services"],
                               "criteria": [{k: c[k] for k in ("id", "kind", "ask", "policy_quote", "reader", "op", "threshold", "unit") if k in c}
                                            for c in norm[i]["criteria"]]}
    for c in json.loads((ROOT / "eval" / "cases-dev.json").read_text()):
        pid = IDS[c["policy"]]
        n = c["id"].split("-")[-1]
        note = c["note"]
        if pid == "NCD-240.4-v3":
            assert note.count(ORDERED) == 1, c["id"]
            note = note.replace(ORDERED, SUPERVISED)
        if c["id"] in LUNG_EDITS:
            old, new = LUNG_EDITS[c["id"]]
            assert note.count(old) == 1, c["id"]
            note = note.replace(old, new)
        data["samples"].append({"id": c["id"], "title": f"{NAMES[pid]} · sample {n}", "policy": pid, "service": c["service"],
                                "visit_date": c["visit_date"], "note": note})
    (ROOT / "web" / "src" / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    (ROOT / "web" / "src" / "policies.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False) + "\n")
    print("wrote web/src/data.json and web/src/policies.json")
