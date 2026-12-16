"""Write the try page's data (web/src/data.json, web/src/policies.json) from the registered policies and the 18
development cases. Run: python tools/web_data.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDS = {"NCD-210.14-v1": "NCD-210.14-v2", "NCD-240.4-v1": "NCD-240.4-v2", "NCD-100.1-v1": "NCD-100.1-v2"}
NAMES = {"NCD-210.14-v2": "Lung screening", "NCD-240.4-v2": "CPAP", "NCD-100.1-v2": "Bariatric surgery"}

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    from policies import SERVICES  # noqa: E402
    raw = {i: json.loads((ROOT / "policies" / f"{i}.json").read_text()) for i in IDS.values()}
    data = {"policies": {}, "samples": []}
    for i, p in raw.items():
        data["policies"][i] = {"title": p["title"], "source_url": p["source_url"], "services": SERVICES[i], "covered": p["services"],
                               "criteria": [{k: c[k] for k in ("id", "kind", "ask", "policy_quote", "op", "threshold", "unit") if k in c}
                                            for c in p["criteria"]]}
    for c in json.loads((ROOT / "eval" / "cases-dev.json").read_text()):
        pid = IDS[c["policy"]]
        n = c["id"].split("-")[-1]
        data["samples"].append({"id": c["id"], "title": f"{NAMES[pid]} · sample {n}", "policy": pid, "service": c["service"],
                                "visit_date": c["visit_date"], "note": c["note"]})
    (ROOT / "web" / "src" / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    (ROOT / "web" / "src" / "policies.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False) + "\n")
    print("wrote web/src/data.json and web/src/policies.json")
