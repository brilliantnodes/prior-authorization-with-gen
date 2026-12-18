"""Deploy the public try contract on Studio (visitors create their own plans on it). Prints the address.

Since v0.7 every registration is checked by the validators' models. The deployer first registers the try page's three
policies on its own plan ("library"), each sent once with no leader rotations; a visitor's plan that later registers
the same policy, word for word, reuses that accepted check instead of asking the models again. Every step is logged to
/mnt/project-files/pa/runs/<tag>.json; nothing is resent.

  python tools/deploy_try.py TAG
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402

RUNS = Path("/mnt/project-files/pa/runs")

if __name__ == "__main__":
    tag = sys.argv[1]
    path = RUNS / f"{tag}.json"
    if path.exists():
        raise SystemExit(f"{path} exists")
    pols = json.loads((ROOT / "web" / "src" / "policies.json").read_text())
    S.make_accounts(tag, ["deployer"], fund=10)
    tx, addr, res = S.deploy("deployer", (ROOT / "contracts" / "prior_authorization.py").read_text(), [])
    d = {"tag": tag, "contract": addr, "deploy_tx": tx, "deploy_status": res["status"], "steps": [], "started": S.utc()}
    path.write_text(json.dumps(d, indent=1))
    print(tx, addr, res["status"])
    me = S.ACCTS["deployer"][1].address
    tx = S.send_tx("deployer", addr, "create_plan", ["library", "Registered policies for the try page", me], value=S.G)
    r = S.wait_result("deployer", tx)
    d["steps"].append({"step": "create_plan library", "tx": tx, "status": r["status"], "execution": r["execution"]})
    for pid, raw in pols.items():
        tx = S.send_tx("deployer", addr, "add_policy", ["library", json.dumps(raw)], rotations=0)
        r = S.wait_result("deployer", tx)
        d["steps"].append({"step": "add_policy " + pid, "tx": tx, "status": r["status"], "execution": r["execution"],
                           "result": r["result"], "votes": r["votes"]})
        path.write_text(json.dumps(d, indent=1))
        print(pid, r["status"], r["execution"], str(r["result"])[:200])
    d["finished"] = S.utc()
    path.write_text(json.dumps(d, indent=1))
