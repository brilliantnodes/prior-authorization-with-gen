"""Live registration checks of v0.7 on GenLayer Studio (studionet): one fresh contract, one plan, then one add_policy
per item, each sent ONCE with 0 leader rotations (one leader's proposal, accepted or not), whatever its result.

  python tools/reg_live.py SET TAG      SET is a list in tools/reg_probes.py (dev, check)

Logged to /mnt/project-files/pa/runs/<TAG>.json as it happens. Only test GEN moves. Every policy variant is made up
from the public CMS texts; no note, no patient.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import reg_probes  # noqa: E402
import studio as S  # noqa: E402
from studio import log  # noqa: E402
from tests.common import C  # noqa: E402

RUNS = Path("/mnt/project-files/pa/runs")
CODE = (ROOT / "contracts" / "prior_authorization.py").read_text()
G = 10**18


def main():
    which, tag = sys.argv[1], sys.argv[2]
    items = getattr(reg_probes, which.upper())
    path = RUNS / f"{tag}.json"
    if path.exists():
        raise SystemExit(f"{path} exists: a run is never resumed or repeated under the same tag")
    d = {"tag": tag, "set": which, "network": "studionet", "version": C.VERSION, "rotations": 0,
         "code_sha256": hashlib.sha256(CODE.encode()).hexdigest(), "steps": [], "started": S.utc()}

    def save():
        RUNS.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(path)

    S.make_accounts(tag, ["plan", "rev"], fund=100)
    tx, addr, res = S.deploy("plan", CODE, [])
    d.update(contract=addr, deploy_tx=tx)
    save()
    log(f"deployed {addr} ({res['status']})")
    tx = S.send_tx("plan", addr, "create_plan", ["demo-plan", "Demo Health Plan (synthetic)", S.ACCTS["rev"][1].address],
                   value=10 * G)
    log(f"create_plan {tx} {S.wait_result('plan', tx)['status']}")
    for label, group, expected, raw in items:
        t0 = time.time()
        evm = []
        try:
            tx = S.send_tx("plan", addr, "add_policy", ["demo-plan", json.dumps(raw)], rotations=0,
                           on_raw=lambda h: evm.append(h))
            r = S.wait_result("plan", tx)
        except S.Taken as e:
            tx, r = "TAKEN_NO_ID", None
            evm.append(e.evm)
        got = "NO_RESULT"
        if r is not None:
            if r["status"] in ("ACCEPTED", "FINALIZED") and r["execution"] == "SUCCESS":
                got = "ACCEPTED"
            elif r["execution"] and r["execution"] != "SUCCESS":
                got = "REFUSED"
            else:
                got = r["status"]
        step = {"label": label, "group": group, "expected": expected, "got": got, "tx": tx, "evm_tx": evm[0] if evm else None,
                "status": r["status"] if r else None, "execution": r["execution"] if r else None,
                "result": r["result"] if r else None, "votes": r["votes"] if r else {}, "rounds": r.get("rounds", {}) if r else {},
                "seconds": round(time.time() - t0), "at": S.utc()}
        if got == "ACCEPTED":
            step["stored"] = S.view(addr, "get_policy", ["demo-plan", raw["id"]]).get("registration_check")
        d["steps"].append(step)
        save()
        log(f"{label}: {got} (expected {expected}) {str(step['result'])[:300]} {step['seconds']} s")
    d["finished"] = S.utc()
    save()
    log("done")


if __name__ == "__main__":
    main()
