"""Run Prior Authorization with Gen on GenLayer Studio (studionet).

  python tools/live.py dev TAG       -> the 18 development cases (may be run again under a new TAG while the prompt is tuned)
  python tools/live.py heldout TAG   -> the 60 held-out cases, once (protocol in eval/PREREGISTRATION.md)

One lane per policy, each with its own freshly deployed contract and its own throwaway accounts (plan, provider,
human reviewer). In a lane: create the plan with a pool, register the policy and the provider, then for every case:
open it, send ONE review, send ONE baseline. A transaction is never sent again once it has a hash, whatever its result;
only a send that produced no hash may be repeated. After the review window, every case still OPEN is escalated.
Everything is logged to /mnt/project-files/pa/runs/<TAG>.json as it happens. Only test GEN moves.
"""
import hashlib
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import studio as S  # noqa: E402
from studio import log  # noqa: E402
from tests.common import C, policy_raw  # noqa: E402

RUNS = Path("/mnt/project-files/pa/runs")
CODE = (ROOT / "contracts" / "prior_authorization.py").read_text()
LOCK = threading.Lock()
SEND_TRIES = 3
G = 10**18
POOL, AMOUNT = 40 * G, G
LANES = {"lung": "NCD-210.14-v1", "cpap": "NCD-240.4-v1", "bari": "NCD-100.1-v1"}   # ids in the case files
POLICY_NOW = {"NCD-210.14-v1": "NCD-210.14-v2", "NCD-240.4-v1": "NCD-240.4-v2", "NCD-100.1-v1": "NCD-100.1-v2"}   # the v2 encoding (v0.3 and later)
ROTATIONS = 0


class State:
    def __init__(self, tag, split):
        self.path = RUNS / f"{tag}.json"
        if self.path.exists():
            raise SystemExit(f"{self.path} exists: a run is never resumed or repeated under the same tag")
        self.d = {"tag": tag, "split": split, "network": "studionet", "version": C.VERSION,
                  "code_sha256": hashlib.sha256(CODE.encode()).hexdigest(),
                  "cases_sha256": hashlib.sha256((ROOT / "eval" / f"cases-{split}.json").read_bytes()).hexdigest(),
                  "lanes": {}, "steps": [], "started": S.utc()}

    def save(self):
        with LOCK:
            RUNS.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)

    def step(self, rec):
        with LOCK:
            self.d["steps"].append(rec)
        self.save()


def once(role, addr, fn, args, what, value=0):
    """Send once. Repeat only when nothing was handed to the node (the failure came before the signed transaction was
    sent). Once it was handed over, its EVM hash is logged first and it is never sent again: its id is recovered
    from the receipt, or the step is recorded TAKEN_NO_ID with that hash. Then wait; never send again. Reviews and
    baselines allow ROTATIONS leader rotations (0: one leader's proposal, accepted or not).
    Returns (tx id or "TAKEN_NO_ID" or None, result or None, EVM hash or None)."""
    tx, evm = None, []
    rot = ROTATIONS if fn in ("review", "baseline_review") else None

    def on_raw(h):
        evm.append(h)
        log(f"{what}: signed EVM tx {h} handed to the node")

    for i in range(SEND_TRIES):
        try:
            tx = S.send_tx(role, addr, fn, args, value=value, rotations=rot, on_raw=on_raw)
            break
        except S.Taken as e:
            log(f"{what}: handed over with no id, never sent again ({str(e)[:160]})")
            return "TAKEN_NO_ID", None, e.evm
        except Exception as e:
            if evm:     # cannot happen (send_tx raises Taken once handed over), but never risk a second send
                log(f"{what}: error after the hand-over, never sent again ({str(e)[:160]})")
                return "TAKEN_NO_ID", None, evm[0]
            log(f"{what}: nothing handed to the node ({i + 1}/{SEND_TRIES}) {str(e)[:160]}")
            time.sleep(15 * (i + 1))
    if tx is None:
        return None, None, None
    for _ in range(3):
        try:
            return tx, S.wait_result(role, tx), (evm[0] if evm else None)
        except Exception as e:
            log(f"{what}: still waiting on {tx} ({str(e)[:80]})")
    return tx, None, (evm[0] if evm else None)


def ok(r):
    return r is not None and r["execution"] == "SUCCESS" and r["status"] in ("ACCEPTED", "FINALIZED")


def rec(st, lane, what, case, tx, r, t0, evm=None):
    x = {"lane": lane, "what": what, "case": case, "tx": tx, "evm_tx": evm,
         "status": r["status"] if r else ("TAKEN_NO_ID" if tx == "TAKEN_NO_ID" else "NO_RESULT" if tx else "NOT_SENT"),
         "execution": r["execution"] if r else "", "votes": r["votes"] if r else {}, "result": r["result"] if r else None,
         "rounds": r.get("rounds", {}) if r else {},
         "seconds": round(time.time() - t0), "at": S.utc()}
    st.step(x)
    return x


def run_lane(st, lane, case_policy, cases):
    policy_id = POLICY_NOW[case_policy]
    roles = [f"{lane}-plan", f"{lane}-doc", f"{lane}-rev"]
    S.make_accounts(st.d["tag"], roles, fund=100)
    plan, doc, rev = roles
    tx, addr, res = S.deploy(plan, CODE, [])
    st.d["lanes"][lane] = {"contract": addr, "deploy_tx": tx, "policy": policy_id,
                           "accounts": {r: S.ACCTS[r][1].address for r in roles}, "case_ids": {}}
    st.save()
    log(f"{lane}: deployed {addr} ({res['status']})")
    setup = [("create_plan", ["demo-plan", "Demo Health Plan (synthetic)", S.ACCTS[rev][1].address], POOL),
             ("add_policy", ["demo-plan", json.dumps(policy_raw(policy_id))], 0),
             ("add_provider", ["demo-plan", S.ACCTS[doc][1].address], 0)]
    for fn, args, value in setup:
        t0 = time.time()
        tx, r, evm = once(plan, addr, fn, args, f"{lane} {fn}", value=value)
        rec(st, lane, fn, "", tx, r, t0, evm)
        if not ok(r):
            raise RuntimeError(f"{lane} {fn} failed: {tx} {r and r['status']} {r and str(r['result'])[:200]}")
    for c in cases:
        raw = {"service": c["service"], "visit_date": c["visit_date"], "note": c["note"], "ref": c["id"]}
        t0 = time.time()
        tx, r, evm = once(doc, addr, "open_case", ["demo-plan", policy_id, str(AMOUNT), json.dumps(raw)], f"{c['id']} open")
        rec(st, lane, "open_case", c["id"], tx, r, t0, evm)
        if not ok(r):
            log(f"{c['id']}: open failed ({r and r['status']} {r and str(r['result'])[:160]})")
            continue
        cid = r["result"]["case_id"]
        st.d["lanes"][lane]["case_ids"][c["id"]] = cid
        t0 = time.time()
        tx, r, evm = once(doc, addr, "review", [cid], f"{c['id']} review")
        x = rec(st, lane, "review", c["id"], tx, r, t0, evm)
        got = (r["result"] or {}).get("verdict") if ok(r) and isinstance(r["result"], dict) else f"not accepted ({x['status']})"
        log(f"{c['id']} {cid}: {got} {(r['result'] or {}).get('reasons') if ok(r) and isinstance(r['result'], dict) else ''} "
            f"(expected {c['expected']['verdict']} {c['expected']['reasons']}) {x['seconds']} s")
        t0 = time.time()
        tx, r, evm = once(plan, addr, "baseline_review", [cid], f"{c['id']} baseline")
        rec(st, lane, "baseline", c["id"], tx, r, t0, evm)
    # the review window: anything still OPEN goes to the human reviewer
    time.sleep(5)
    opened = []
    for cid in st.d["lanes"][lane]["case_ids"].values():
        case = S.view(addr, "get_case", [cid])
        if case["state"] == "OPEN":
            opened.append((cid, case))
    if opened:
        last = max(int(c["window_from"]) for _cid, c in opened)
        log(f"{lane}: {len(opened)} case(s) still OPEN; waiting for the review window")
        S.until(last * 60 + (C.REVIEW_WINDOW_MINUTES + 1) * 60)
        for cid, _c in opened:
            t0 = time.time()
            tx, r, evm = once(plan, addr, "escalate", [cid], f"{cid} escalate")
            rec(st, lane, "escalate", cid, tx, r, t0, evm)


def main():
    split, tag = sys.argv[1], sys.argv[2]
    cases = json.loads((ROOT / "eval" / f"cases-{split}.json").read_text())
    st = State(tag, split)
    ts = []
    for lane, pid in LANES.items():
        mine = [c for c in cases if c["policy"] == pid]
        t = threading.Thread(target=run_lane, args=(st, lane, pid, mine))
        t.start()
        ts.append(t)
        time.sleep(8)
    for t in ts:
        t.join()
    # read everything back from the chain
    st.d["chain"] = {}
    for lane, L in st.d["lanes"].items():
        for ref, cid in L["case_ids"].items():
            st.d["chain"][ref] = S.view(L["contract"], "get_case", [cid])
        L["stats"] = S.view(L["contract"], "get_stats", [])
        L["totals"] = S.view(L["contract"], "totals", [])
    st.d["finished"] = S.utc()
    st.save()
    log("done")


if __name__ == "__main__":
    main()
