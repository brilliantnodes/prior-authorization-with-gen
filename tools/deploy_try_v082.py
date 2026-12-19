"""Deploy the v0.8.2 try contract on Studio (visitors create their own plans and adopt policies from the fixed library
inside the contract, so nothing needs registering after the deploy). Logged to /mnt/project-files/pa/runs/<tag>.json.

  python tools/deploy_try_v082.py TAG
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402

RUNS = Path("/mnt/project-files/pa/runs")
CODE_PATH = ROOT / "contracts" / "prior_authorization_v082.py"

if __name__ == "__main__":
    tag = sys.argv[1]
    path = RUNS / f"{tag}.json"
    if path.exists():
        raise SystemExit(f"{path} exists")
    code = CODE_PATH.read_text()
    S.make_accounts(tag, ["deployer"], fund=10)
    tx, addr, res = S.deploy("deployer", code, [])
    d = {"tag": tag, "contract": addr, "deploy_tx": tx, "deploy_status": res["status"],
         "code_sha256": hashlib.sha256(code.encode()).hexdigest(), "started": S.utc()}
    lib = S.view(addr, "get_library", [])
    d["library"] = {k: v.get("text_sha256") for k, v in lib.items()}
    d["finished"] = S.utc()
    RUNS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, indent=1))
    print(json.dumps(d, indent=1))
